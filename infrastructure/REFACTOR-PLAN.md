# Serverless Pipeline Refactor Plan

This plan covers turning `infrastructure/` into a serverless pipeline that parses and vectorizes case files and serves charts of the results. Everything in the directory except the frontend and the two notebooks was copied from another project (SandoMatch), and this refactor replaces it. Those leftover files (`aws-policies/`, `config/*.ts`, `s3-configs/`, the SandoMatch `deploy.ps1`, `destroy.ps1` and both READMEs) have been deleted.

## Current state

As of 2026-12-30, everything is built and tested locally, but **nothing has been deployed yet**. The first deploy is waiting on an AWS sign-in: the `irudnick` profile's session has expired.

| Part | State | Where |
|---|---|---|
| CloudFormation template | ✅ Done. 31 resources, 31.6 KB, cfn-lint 1.64.0 clean | `cloudformation/complete-stack.yaml` |
| Library changes (fastembed, no scikit-learn, lazy imports, chart payload) | ✅ Done | `src/casefile_parser/` |
| Lambda handlers (parse, vectorize, visualize) and shared `common/` | ✅ Done. 64 moto tests, isolated smoke test, zips 217 / 192 / 87 MB unzipped (limit 250) | `backend/lambdas/` |
| Lambda packaging | ✅ Done. Reproducible zips named by SHA-256 | `scripts/package_lambdas.py` |
| Frontend (React 19, Tailwind 4, Vite 8) | ✅ Done. 38 Vitest tests, ESLint clean, checked in headless Chrome | `frontend/` (see its README) |
| Deploy and destroy scripts | ✅ Written and checked offline. ⏳ Not yet run against AWS | `scripts/deploy.ps1`, `destroy.ps1`, `common.ps1`, `stage_embedding_model.py` |
| First deploy to `dev` and end-to-end run | ⏳ Waiting on `aws login` | see [Deploying](#deploying) |
| Docs (`cloudformation/README.md`, `scripts/README.md`, TODO.md, `docs/Pipeline-Architecture.md`) | ⏳ Phase 6 | |
| SandoMatch leftovers | ✅ Deleted | |

**Tests:** the Python suite has 441 passed, 15 skipped and 1 failure that was already there ([known problem 9](#known-problems-to-fix)). The frontend has 38 passed (`npm test` in `frontend/`).

**Not yet tried against AWS:** the CLI calls in `deploy.ps1` and `destroy.ps1`, the stack itself, Bedrock access from the parse role, and the website upload. Expect the first deploy to turn up issues that local tests can't.

## Deploying

### Prerequisites

- **Tools:**
  - Windows PowerShell 5.1 or PowerShell 7.
  - AWS CLI v2.
  - Python 3.12 with this repo installed (`pip install -e ".[dev]"`). The scripts use pip to build the Lambda zips and fastembed to download the embedding model.
  - Node 22.22.2+ or 24.15+ for the frontend build. With fnm: `fnm install 24`. The script finds it through `.node-version`, so the system Node can stay older. Not needed with `-SkipFrontend`.
- **`.env` at the repo root:** `CASEFILE_BUCKET=arn:aws:s3:::<bucket>`. Raw case files go under `unparsed/` as `.txt` files. The script reads only this key from `.env`.
- **AWS account:**
  - Credentials for the account that owns the case-file bucket. Deploy to the bucket's region; the script checks this. `dxhub-sample-case-files-2024` is the bucket in `.env`, and the `irudnick` profile defaults to us-east-2.
  - Permission to create CloudFormation stacks, IAM roles, Lambda functions, DynamoDB tables, an API Gateway HTTP API, S3 buckets and bucket policies, and CloudWatch log groups, and to read `s3control:GetPublicAccessBlock`.
  - Account-level S3 Block Public Access must allow public bucket policies (`BlockPublicPolicy` and `RestrictPublicBuckets` off), because the website bucket is public. The script stops if it doesn't.
  - Bedrock access to the model behind `BedrockModelId` (default `global.anthropic.claude-sonnet-5-6`) in that region.

### First deploy

```powershell
aws login --profile irudnick
cd infrastructure\scripts
# If scripts are blocked: Set-ExecutionPolicy -Scope Process Bypass

.\deploy.ps1 -Profile irudnick -Region us-east-2 -WhatIf   # read-only checks, lists what it would change
.\deploy.ps1 -Profile irudnick -Region us-east-2
```

What to expect on the first run:

1. The checks on the case-file bucket and the account run.
2. The artifacts bucket `case-file-analyzer-artifacts-<account>-us-east-2` is created.
3. The embedding model (about 90 MB) is downloaded and uploaded.
4. The three Lambda zips are built (pip downloads Linux wheels; allow a few minutes) and uploaded (about 170 MB).
5. The stack `case-file-analyzer` is created.
6. The frontend is built and uploaded.

At the end, the script prints the website URL, the API endpoint, the table names, some `curl` commands and the destroy command. Deploying calls no Bedrock models.

### Check it end to end

1. Open the printed website URL (an `http://…s3-website…` address).
2. On the Pipeline page, click **Parse**. Each run parses up to `ParseBatchSize` (10) new files, **one Bedrock call per file**. Run it again until "Waiting to be parsed" shows 0.
3. Click **Vectorize**.
4. On the Analytics page, click **Visualize**.
5. Watch the logs. Each run writes a one-line JSON summary (`parse_run`, `vectorize_run`):
   ```powershell
   aws logs tail /aws/lambda/case-file-analyzer-parse --follow --profile irudnick --region us-east-2
   aws logs tail /aws/lambda/case-file-analyzer-vectorize --follow --profile irudnick --region us-east-2
   ```
6. The same through the API: `curl.exe -s <ApiEndpoint>/parse` (status), and `curl.exe -s -X POST <ApiEndpoint>/parse` (starts a run).

### Updating

Run `deploy.ps1` again after any change. Unchanged parts are skipped: a Lambda is updated only when its zip's hash changes, the model upload is skipped once it's in S3, and an unchanged template means "no changes".

`-SkipFrontend` and `-SkipModelUpload` skip those steps. Parameters a later run doesn't pass keep their stack values, except `-ExtraAllowedOrigin`, which is always sent so it can be cleared.

| `deploy.ps1` parameter | Default | Purpose |
|---|---|---|
| `-Profile` (alias of `-AwsProfile`) | CLI default credentials | AWS CLI profile |
| `-Region` | `AWS_REGION`, `AWS_DEFAULT_REGION`, then the profile's region | Must match the case-file bucket's region |
| `-StackName` | `case-file-analyzer` | Also prefixes the function and log group names |
| `-Environment` | `dev` | `dev`, `staging` or `prod`; a stack parameter and tag |
| `-BedrockModelId` | template default | Bedrock inference profile for parsing |
| `-ParseBatchSize` | template default (10) | Case files per parse run (1–100) |
| `-ExtraAllowedOrigin` | none | Extra CORS origin. Not needed for local work (see below) |
| `-SkipFrontend`, `-SkipModelUpload` | off | Skip those steps |
| `-WhatIf` | off | Run the checks and list the changes without making them |

### Frontend development against the deployed API

```powershell
cd infrastructure\frontend
fnm use
npm ci
$env:API_PROXY_TARGET = "<ApiEndpoint>"
npm run dev   # http://127.0.0.1:5173, /api is proxied to the stack (same origin, no CORS setup)
```

Without `API_PROXY_TARGET`, `npm run dev` uses the built-in mock API. No AWS is needed.

### Removing

```powershell
.\destroy.ps1 -Profile irudnick -Region us-east-2              # asks you to type the stack name
.\destroy.ps1 -Profile irudnick -Region us-east-2 -WhatIf      # just list what it would delete
.\destroy.ps1 -Profile irudnick -Region us-east-2 -DeleteParsedData -DeleteArtifacts   # everything
```

- **Deleted with the stack:** the Lambdas, API, roles, log groups, website bucket (emptied first) and vectorized table.
- **Kept unless you ask:** the parsed table, because each item cost a Bedrock call (`-DeleteParsedData`), and the artifacts bucket (`-DeleteArtifacts`).
- **Never touched:** the case-file bucket.

### Troubleshooting

| Symptom | Fix |
|---|---|
| "AWS credentials don't work … session has expired" | `aws login --profile irudnick`, then run the script again |
| "The case-file bucket … is in X, but the stack is going to Y" | Run it again with `-Region X` |
| "The account's S3 Block Public Access settings … would block the public website bucket" | Turn off `BlockPublicPolicy` and `RestrictPublicBuckets` at the account level, or host the site elsewhere (see [Risks](#risks-and-open-items)) |
| "The stack's first create failed and it can't be updated" (`ROLLBACK_COMPLETE`) | The failed events are printed above the message. Fix the cause, run `destroy.ps1`, then deploy again |
| A stack update fails | `deploy.ps1` prints the failed events (`describe-events --filters FailedEvents=true`). CloudFormation has already rolled the stack back |
| Parse failures mention `AccessDenied` from Bedrock | Request model access in the Bedrock console, or pass another `-BedrockModelId` (and check `BedrockFoundationModelPattern`) |
| Parse failures mention `ReadTimeoutError` | [Known problem 4](#known-problems-to-fix): the 30 s Bedrock read timeout |
| "Building the frontend needs Node …" | `fnm install 24`, or deploy with `-SkipFrontend` |
| The site loads but says the API endpoint isn't configured | `config.json` is missing from the website bucket: run `deploy.ps1` without `-SkipFrontend` |
| The pipeline page shows "Timed out" | The background run died (crash, out of memory, or the 15-minute limit). Check the function's log group |

## Decisions

| Topic | Decision |
|---|---|
| Embeddings | Replace `sentence_transformers` (torch) with **fastembed**, which runs the same `all-MiniLM-L6-v2` model under ONNX. This lets the Lambdas deploy as S3 zips. |
| scikit-learn | Replaced by numpy versions of `StandardScaler` and `PCA` (`vectorization/NumpyTransforms.py`). With scikit-learn and scipy the vectorize zip was 373 MB; without them it is 192 MB. Tests check the results match scikit-learn exactly. |
| Visualizations | The visualize Lambda returns **chart data as JSON**. The frontend draws the charts itself. |
| Case-file bucket | `CASEFILE_BUCKET` in `.env` is in the **same account and region** as the stack. Raw files are under `unparsed/`. |
| LLM provider | The Lambdas call **Bedrock only**. No third-party API keys are deployed. |
| Notebooks | `examples/json_parser/*.ipynb` stay as the local versions of the pipeline. Each opens with its setup and its Lambda equivalent; the vectorize notebook's location chart now reads the columns the pipeline emits, and a last section shows the `/visualize` payload. The copies in `infrastructure/backend/lambdas/` became the handlers and were removed. |
| Deployment | The deploy script uploads Lambda zips to their own artifacts bucket. The frontend is hosted as a static S3 website. |
| Frontend stack | **React 19, Tailwind CSS 4 and Vite 8**, tested locally with Vite's dev server and Vitest. Two pages (no client-side router), so S3 website hosting needs no rewrite rules. Plotly is bundled from npm. |

## Architecture

```
index.html ──[Parse]──────► POST /parse ──────┐
           ──[Vectorize]──► POST /vectorize ──┤   202 + run_id, then the page polls GET /parse | GET /vectorize
analytics.html ─[Visualize]► GET /visualize ──┤   200 + chart JSON
                                              ▼
                                   API Gateway HTTP API
                                              │
     ┌────────────────────────────────────────┼─────────────────────────────────────┐
     ▼                                        ▼                                     ▼
ParseFunction                         VectorizeFunction                     VisualizeFunction
 S3 unparsed/*.txt ─► JSONParser       ParsedTable (scan) ─►                 VectorizedTable (scan) ─►
 (Bedrock)  ─► ParsedTable             VectorizationPipeline ─►               PCA + aggregates ─► JSON
                                       VectorizedTable
```

### Why parse and vectorize run in the background

An API Gateway HTTP API waits at most 30 seconds for a response. One Bedrock parse takes about 30–60 seconds per file, and vectorizing refits on the whole dataset. So both endpoints work in two steps:

1. **`POST`** checks whether a run is already going. It does this with a conditional write to the table's `_meta#last_run` item, and returns **409** if one is. Otherwise it creates a new `run_id`, marks the run `queued`, invokes its own function in the background (`InvocationType=Event`, with payload `{"action": "run", "run_id": ...}`), and returns **202** right away.
2. **The background run** sets the status to `running`, does the work, then writes `succeeded` or `failed` with a summary. It also logs that summary as one JSON line, which gives TODO.md its "summary stats via logger in JSON".
3. **`GET`** returns the status item. A `running` status older than the function timeout (900 s) is reported as `timed_out`. This covers crashes and out-of-memory kills, which the handler can't record itself.

The handler tells API Gateway calls apart from its own background calls by checking for `requestContext` in the event. Background invocations never retry (`MaximumRetryAttempts: 0`), so a failed parse doesn't silently spend more on Bedrock.

## Data model

**ParsedCasefilesTable**, partition key `casefile_id` (string):

| Item | Attributes |
|---|---|
| a case file (`crime-report-100`) | `casefile`: the CaseFileParsed `model_dump(exclude_unset, exclude_defaults, exclude_none)` as a map; `source_key`, `parsed_at`, `model_id`, `run_id` |
| `_meta#last_run` | `run_id`, `status` (`queued`/`running`/`succeeded`/`failed`), `queued_at`, `started_at`, `finished_at` (ISO 8601 UTC), `queued_epoch`, `started_epoch` (for the conditions), `summary` {`found`, `skipped_existing`, `pending_before`, `attempted`, `parsed`, `failed`, `pending_after`, `success_rate`, `stopped_early`, `failures`: [{`casefile_id`, `error`}], `duration_seconds`}, `error` (at most 1,000 characters) |

**VectorizedCasefilesTable**, partition key `casefile_id` (string):

| Item | Attributes |
|---|---|
| a case file | `features`: the flattened, imputed and normalized row as a map. Floats are stored as `Decimal`, NaN as null, tuples as lists. Also `run_id`, `vectorized_at`. |
| `_meta#schema` | `run_id`, `feature_names` (in order), `binary_columns`, `pipeline_summary` (with numpy values converted to plain JSON) |
| `_meta#last_run` | same shape as in the parsed table; the summary holds `parsed_items`, `invalid` (+ the first 50 `invalid_items`), `n_casefiles`, `n_features`, `missing_values`, `dtype_counts`, `object_columns` (+ the first 50 names), `pipeline`, `written`, `deleted_stale`, `duration_seconds` |

Rules:

- Scans skip every `_meta#*` item.
- DynamoDB items can't exceed 400 KB, which is far more than a parsed or vectorized case file needs. The raw text is not stored, since it stays in S3.
- A vectorize run refits the scaler and imputer on the whole dataset. It writes every row with the new `run_id`, then deletes rows whose ids are no longer in the parsed table.
- The vectorized row keeps the `*_components` columns that the temporal charts need. The notebook dropped them after plotting.
- Some cells hold nested objects: `victim_persons`/`suspect_persons` are lists of dicts of **pandas Series**, and `suspect_motives`/`escape_method_object` are dicts of Series. `to_ddb` must convert Series to dicts recursively.

## CloudFormation stack (done)

The stack is in `cloudformation/complete-stack.yaml`: 31 resources, 31.6 KB (under the 51,200-byte inline limit, though `deploy.ps1` passes it through S3 anyway). cfn-lint 1.64.0 reports no errors or warnings for us-east-2.

| Resource group | Notes |
|---|---|
| `ParsedCasefilesTable` | On-demand billing, point-in-time recovery, encryption. **`DeletionPolicy: Retain`** because each item cost a Bedrock call. No fixed table name, so a table left behind after a delete never blocks a redeploy. |
| `VectorizedCasefilesTable` | Same settings, but `Delete`: it can always be rebuilt from the parsed table. |
| `Parse`/`Vectorize`/`VisualizeFunction` | Named `<stack>-parse`, `<stack>-vectorize` and `<stack>-visualize`, with log groups `/aws/lambda/<function name>`. python3.12 on x86_64, handler `handler.lambda_handler`, code from `LambdaCodeBucket` + `*CodeKey`, JSON logs written to log groups the stack owns (30-day retention by default). Parse and vectorize: 900 s timeout, 2 GB memory, 1 GB of `/tmp`. Visualize: 29 s timeout, 1 GB memory. |
| One IAM role per function | **Parse**: list and read `unparsed/*` in the case-file bucket, call Bedrock on the inference profile and its foundation models, read and write the parsed table, read the model files. **Vectorize**: read the parsed table, read and write the vectorized table, read the model files. **Visualize**: read the vectorized table. Permission to invoke itself is a separate `AWS::IAM::RolePolicy`, because putting it inside the role would create a circular reference. |
| `*AsyncConfig` | No retries, events kept up to 1 hour. |
| `WebsiteBucket` + policy | S3 website hosting with public read on objects. ACLs are blocked and only the bucket policy grants access. Encrypted with SSE-S3. |
| `HttpApi` + stage | CORS allows the website URL plus an optional `ExtraAllowedOrigin` for local development. Throttled to a burst of 10 and 5 requests/s. Access logs in JSON. |
| Routes | `POST /parse`, `GET /parse`, `POST /vectorize`, `GET /vectorize`, `GET /visualize`. One integration and one invoke permission per function, each limited to its own path. |

**Parameters supplied by `deploy.ps1`:**

- `CasefileBucketArn`, read from `.env`.
- `LambdaCodeBucket`, the artifacts bucket.
- `ParseCodeKey`, `VectorizeCodeKey`, `VisualizeCodeKey`. These are named by content hash, so CloudFormation sees when code changes. The old script reused the same S3 keys, so CloudFormation never updated the code.

**Parameters with defaults:**

- `UnparsedPrefix=unparsed/`, `UnparsedFileExtension=txt`
- `BedrockModelId=global.anthropic.claude-sonnet-5-6`, matching `provider_config.json`, and `BedrockFoundationModelPattern=anthropic.claude-*`
- `EmbeddingModelPrefix=models/all-MiniLM-L6-v2/`, `EmbeddingModelName=sentence-transformers/all-MiniLM-L6-v2`. The Lambdas get `EMBEDDING_MODEL_PATH=/tmp/embedding_model` and `HF_HUB_OFFLINE=1`.
- `ParseBatchSize=10`, `ExtraAllowedOrigin=''`, `LogRetentionDays=30`, `Environment=dev`

**Outputs:** `ApiEndpoint`, `WebsiteURL`, `WebsiteBucketName`, `ParsedTableName`, `VectorizedTableName`, the three function names, `LambdaCodeBucketName`, `CasefileBucketName`. Nothing is exported, because no other stack uses these values.

## Layout

```
infrastructure/
  REFACTOR-PLAN.md                 # this file
  cloudformation/
    complete-stack.yaml            # done
    README.md                      # to write (phase 6)
  backend/
    lambdas/
      common/                      # done; copied into every zip as the package `common`
        __init__.py
        api.py                     # is_api_event, method, json_response (CORS is set on the API, not here)
        jobs.py                    # claim_run / mark_running / finish_run / read_status (+ timed_out), start_async, dispatch
        ddb.py                     # to_ddb / from_ddb / json_safe, scan_all (paginated, skips _meta#*), all_ids, count_items
        embedding_model.py         # ensure_model(): copy EMBEDDING_MODEL_PREFIX from S3 into EMBEDDING_MODEL_PATH once per container
        log.py                     # log_summary(event_name, summary): one JSON log record (named log.py, not logging.py, to avoid shadowing the stdlib)
      parse/
        handler.py                 # done, from parse_json.ipynb
        requirements.txt           # done (pinned)
      vectorize/
        handler.py                 # done, from vectorize_json.ipynb: load, vectorize, cleanliness check
        requirements.txt           # done (pinned)
      visualize/
        handler.py                 # done, from vectorize_json.ipynb: EDA, summary visuals, PCA
        requirements.txt           # done (pinned)
  frontend/                        # done (phase 4): React + Tailwind + Vite
    README.md                      # local development, commands, runtime config
    package.json, .node-version    # Node 22.22.2+ / 24.15+ (fnm: 24)
    index.html, analytics.html     # Vite entries (one React root each)
    vite.config.js                 # two-page build; dev/preview serve config.json and the mock API
    mock/mockApi.js                # mock of the pipeline API for npm run dev / preview and the tests
    config.example.json            # shape of config.json, which deploy.ps1 writes into dist/
    src/lib/                       # config, API client + pollStatus, formatting, run summaries
    src/charts/                    # pure Plotly figure builders (see "Frontend")
    src/components/, pipeline/, analytics/   # React components and the two pages
  scripts/
    package_lambdas.py             # done: builds the three zips (called by deploy.ps1)
    common.ps1                     # done: AWS CLI wrapper, .env reader, stack helpers (dot-sourced)
    stage_embedding_model.py       # done: fastembed download -> flat model folder, checked by loading it
    deploy.ps1                     # done (phase 5), see "How deploy.ps1 works"
    destroy.ps1                    # done (phase 5), see "How destroy.ps1 works"
    README.md                      # to write (phase 6)
```

**Deleted:**

- `aws-policies/`: replaced by the roles in the template.
- `config/*.ts`: generated TypeScript config for a project that has no TypeScript.
- `s3-configs/`: the website settings now live in the template.
- `scripts/deploy.ps1`, `scripts/destroy.ps1`, `scripts/README.md`, `cloudformation/README.md`: the SandoMatch versions. Phase 5 wrote new scripts; phase 6 writes new READMEs.
- `backend/lambdas/*.ipynb`: removed in phase 3.

## Library changes (`src/casefile_parser`) (done)

These changes get the packages under Lambda's 250 MB unzipped limit, and they make imports cheaper in general.

1. **Embedding adapter.** `utils/EmbeddingModel.py` is a lazy wrapper around `fastembed.TextEmbedding`:
   - It keeps the interface the code already used, `encode(text_or_list, show_progress_bar=False) -> np.ndarray`: a 1-D array for a single string, 2-D for a list. `CategoricalSerializer`, `MultiCategoricalSerializer` and `EventMapper` call it unchanged.
   - Neither fastembed nor the model loads until the first `encode()`.
   - The model location comes from `EMBEDDING_MODEL_PATH` (a flat folder of model files; nothing is downloaded) or `FASTEMBED_CACHE_PATH`, or else fastembed's default cache.
   - `config/constants.py` now sets `DEFAULT_EMBEDDING_MODEL = EmbeddingModel(EMBEDDING_MODEL_NAME)`. The name stays the same, so existing imports still work.
2. **Lazy taxonomy embedding.** `CategoricalSerializer` embeds its taxonomy on the first `__call__`, in a single batch, and caches the normalized matrix. Importing a schema no longer loads the model.
3. **No scikit-learn anywhere in the library.**
   - The serializers use a numpy dot product of normalized vectors instead of `cosine_similarity`.
   - `VectorizationPipeline` and `VisualizationData` use `vectorization/NumpyTransforms.py`. Its `StandardScaler` and `PCA` have the same attributes and results as scikit-learn's, including PCA signs.
4. **Lazy package imports.**
   - `casefile_parser/__init__.py` and `vectorization/__init__.py` import their public names on first use, via `__getattr__`.
   - `TextPreprocessor` no longer imports `spacy` or `matplotlib`, neither of which it used.
5. **Dependencies in `pyproject.toml`.**
   - `sentence_transformers` and `scikit-learn` are replaced by `fastembed`.
   - `webcolors` (imported by `ObjectMapper`) and `python-dateutil` were imported but never declared; both are declared now.
   - New extras: `[triplet]` (glirel, spacy, langchain_community, langchain_experimental, networkx), `[viz]` (matplotlib, seaborn) and `[dev]` (pytest, scikit-learn for the comparison tests). Notebooks install `.[triplet,viz]`. Lambdas install only their own `requirements.txt`.
6. **Bedrock only** (done in phase 3, in the handler). The parse handler gives `JSONParser` an `LLMProviderManager(model_id=BEDROCK_MODEL_ID)` whose provider registry holds only Bedrock. The zip contains no other provider SDK and the function has no API keys either, so no library change was needed.
7. **Chart data function.** `vectorization/VisualizationData.py`, `build_visualization_payload(df, feature_names=None, top_n=10) -> dict`, returns the notebook's charts as plain JSON.
   - It uses numpy and pandas only.
   - It checks every value instead of relying on dtypes, so a DataFrame rebuilt from DynamoDB (Decimals, lists, no dtypes) gives the same payload as the pipeline's output.

## Phase 1 results

**Equivalence:**

- fastembed's MiniLM vectors match sentence-transformers to within 2e-7.
- The vectorization output for the 5 files in `samples/parsed` is identical to the old sentence-transformers + scikit-learn pipeline: same 5 × 763 shape, same column order, every value equal, including the serializer-derived one-hot columns.
- Tests: 373 passed and 15 skipped, which is the previous 320 plus 53 new. The 1 failure was already there: `test_langchain_demo_integration` imports `examples/json_parser/json_parser_demo.py`, which is deleted in the working tree.

**New tests:**

- `tests/test_embedding_model.py`: the adapter, plus lazy-import checks run in a fresh interpreter.
- `tests/test_categorical_serializer.py`
- `tests/vectorization/test_numpy_transforms.py`: against scikit-learn
- `tests/vectorization/test_visualization_data.py`: including PCA against scikit-learn and a DynamoDB round trip

**Import cost:**

- `import casefile_parser.vectorization.VisualizationData` loads none of fastembed, onnxruntime, torch, scikit-learn, scipy, langchain or matplotlib.
- On a dev machine with `transformers` installed, langchain_core still imports it, and through it torch, for token counting. The Lambda zips don't contain `transformers`, so this doesn't happen there.

**Zip sizes** (from `infrastructure/scripts/package_lambdas.py --allow-missing-handler`, before the handlers exist):

| Lambda | Unzipped | Zipped | Headroom | Largest parts |
|---|---|---|---|---|
| parse | 217.1 MB | 79.0 MB | 33 MB | onnxruntime 44, numpy + OpenBLAS 55, pandas 29, botocore 21, Pillow 19 |
| vectorize | 191.5 MB | 61.0 MB | 58 MB | onnxruntime 44, numpy + OpenBLAS 55, pandas 29, Pillow 19 |
| visualize | 86.4 MB | 26.1 MB | 164 MB | numpy + OpenBLAS 55, pandas 29 |

**What `package_lambdas.py` does:**

- **Wheels:** installs manylinux wheels for glibc ≤ 2.34 (the python3.12 runtime runs Amazon Linux 2023). onnxruntime 1.23.2 has no `manylinux2014` wheel, so `manylinux2014` alone isn't enough.
- **Removes about 73 MB of things nothing imports at runtime:**
  - sympy and mpmath: onnxruntime declares them but only its offline tooling imports them.
  - zstandard: langsmith imports it only inside a `try`.
  - onnxruntime's `transformers`/`tools`/`quantization`/`datasets`, bundled `tests/` folders, `bin/`, bytecode and `*.dist-info/RECORD`.
- **Keeps:**
  - Pillow: `import fastembed` loads it unconditionally.
  - botocore in parse: `langchain-aws` needs boto3 ≥ 1.39.7, and the runtime's copy may be older.
- **Reproducible zips:** entries are sorted and timestamps fixed, so rebuilding gives the same SHA-256. Deleting RECORD was needed for this: it lists hashes of pip-generated launchers, which change on every install.

**Isolated smoke test:** each Lambda's pinned requirements were installed for the host and pruned the same way, then run under `python -I -S`, with no site-packages on the path:

- parse loaded the schemas, `JSONParser` and `langchain_aws`, and mapped a sentence to an offense label through the real fastembed model loaded from a flat folder.
- vectorize ran `VectorizationPipeline` on `samples/parsed` and got 5 × 763.
- visualize built a payload.

None of them loaded scikit-learn, scipy, torch, sentence-transformers, sympy or zstandard. This test is what found the undeclared `webcolors`.

**Embedding model in S3:** upload the model as a **flat folder**: `config.json`, `model.onnx` (90 MB), `special_tokens_map.json`, `tokenizer.json`, `tokenizer_config.json`. Load it with `TextEmbedding(name, specific_model_path=...)`, which `EmbeddingModel` does when `EMBEDDING_MODEL_PATH` is set. Don't upload fastembed's Hugging Face cache layout: it uses symlinks, which `s3 sync` copies as duplicate files, and on Windows creating them needs extra privileges.

## Phase 3 results

**Handlers:** `parse`, `vectorize` and `visualize` each have a `handler.py` with `lambda_handler(event, context)`. Parse and vectorize hand everything except their `run()` and `counts()` functions to `common.jobs.dispatch`, which routes POST, GET and the async `{"action": "run"}` event. Clients and the parser are created on first use and reused for the life of the container.

**Run tracking (`common/jobs.py`):**

- A POST claims `_meta#last_run` with a conditional `put_item` that succeeds only if there is no run, the last run finished, or the last run is stale: `running` past `RUN_TIMEOUT_SECONDS`, or `queued` past `RUN_QUEUE_TIMEOUT_SECONDS + RUN_TIMEOUT_SECONDS`. The template sets both to the function timeout and the async event age (900 and 3600).
- Every later write is conditional on the `run_id`. A duplicate delivery of the async event finds the run already `running` and is skipped. A run that was replaced can't overwrite its successor's status.
- If the self-invoke fails, the POST returns 500 and the run is marked `failed`, so it doesn't block the next POST.

**Library change:** `S3StorageBackend.list_files` now pages through `list_objects_v2` (it used to stop at 1,000 keys).

**Tests:** `tests/lambdas/`, 64 tests (moto 5.2.7, in the `dev` extra).

- `test_common_ddb.py`: Decimal conversion and the DynamoDB number range, NaN/inf, nested Series with non-string keys, empty map keys, pagination, `_meta#*` skipping.
- `test_common_jobs.py`: claiming, 409, stale-run replacement, duplicate delivery, `timed_out`, failed self-invoke, summaries in the JSON log record.
- `test_common_embedding_model.py`: the S3 → `/tmp` copy, warm containers, incomplete uploads, interrupted copies.
- `test_parse_handler.py`: pagination, batching, skipping parsed ids, failures, all-failed runs, the time reserve, and the real JSONParser built Bedrock-only.
- `test_vectorize_handler.py`: rows, schema, invalid items, stale deletes, visualize 200/404/405/500. A slow test runs the real pipeline on `samples/parsed` through the vectorize and visualize handlers and checks that the rows and the payload match the direct notebook path. It skips when the samples are absent, since `samples/` is not in git.

Full suite: 437 passed, 15 skipped, plus the 1 failure that was already there (`test_langchain_demo_integration`).

**Isolated handler smoke test:** the three handlers ran under `python -I -S` with only their pruned Lambda dependencies and boto3, chained parse → vectorize → visualize on the 5 samples.

- In-memory fakes stood in for DynamoDB and S3. Every item went through boto3's own `TypeSerializer` and was checked against the 400 KB item limit.
- Parse built the real Bedrock-only `JSONParser` (`ChatBedrock`, providers `["bedrock"]`) and copied the model into a temporary `EMBEDDING_MODEL_PATH`. It wrote 5 case files.
- Vectorize wrote 5 rows of 763 features and the schema item. Visualize returned 200 with 5 PCA points, about 3 KB of JSON.
- None of them loaded scikit-learn, scipy, torch, sympy, transformers, moto or a third-party LLM SDK.

**Zips with handlers:** parse 217.1 MB, vectorize 191.5 MB, visualize 86.5 MB unzipped (79.0 / 61.0 / 26.1 MB zipped). Two builds gave the same SHA-256 for each.

**Findings:** problems 1–4 in [Known problems to fix](#known-problems-to-fix) were found during this phase.

## Lambda handlers

### parse (`backend/lambdas/parse/handler.py`), from `parse_json.ipynb`

| Notebook cell | Handler equivalent |
|---|---|
| `load_dotenv`, `SAMPLE_SIZE` | Environment variables: `PARSE_BATCH_SIZE`, `CASEFILE_BUCKET_NAME`, `UNPARSED_PREFIX`, `UNPARSED_FILE_EXT`, `BEDROCK_MODEL_ID` |
| `CaseFileManager(dataset_path="../../../samples/", ...)` + `load_casefiles` | `S3StorageBackend.list_files` (now paginated) lists the prefix. Each key maps to `casefile_id` = the key without the prefix and extension (`unparsed/crime-report-100.txt` → `crime-report-100`). Ids already in the parsed table are skipped, the rest are taken in id order up to `PARSE_BATCH_SIZE`, and each is read with `S3StorageBackend.read_file`. |
| `JSONParser()` | Built once per container on first use, with an `LLMProviderManager(model_id=BEDROCK_MODEL_ID)` whose provider registry is cut down to Bedrock |
| parse loop + `model_dump(...)` | Same loop. Each success is written to DynamoDB right away with `put_item`, so a timeout keeps the work already done. Failures go into `summary.failures` and are retried by the next run. The loop stops starting files when less than `PARSE_TIME_RESERVE_SECONDS` (default 150) of the timeout is left. A run in which every attempted file fails is recorded as `failed`. |
| printed "Parsing Summary" | `log_summary("parse_run", summary)` + `finish_run` |
| `manager.store_casefiles` | Removed: DynamoDB replaces local storage |

**Routes:**

- `POST /parse` returns 202 `{run_id, status}`, or 409 `{status, run_id}` if a run is already going.
- `GET /parse` returns `{run_id, status, queued_at, started_at, finished_at, summary, error, counts: {parsed_total, unparsed_total, pending}}`. Before the first run, `status` is `never_run`. If counting fails, `counts` is `null` and the status is still returned.

### vectorize (`backend/lambdas/vectorize/handler.py`), from `vectorize_json.ipynb` (Import/Config, Load, Vectorize, cleanliness check)

| Notebook cell | Handler equivalent |
|---|---|
| `manager.load_casefiles(fmt=CaseFileParsed)` | `scan_all(parsed_table)` → `CaseFileParsed(**from_ddb(item["casefile"]))`, the same validation `CaseFileManager` applies to JSON files. Items that fail validation are counted in the summary and skipped. |
| `VectorizationPipeline(normalize=True, pca_components=None)` + `fit_transform` | Same call. The pipeline output becomes a DataFrame indexed by `casefile_id`. |
| `get_pipeline_summary()` + data-quality cell | Make the summary JSON-safe (numpy → plain Python), add the shape, the missing-value count, `dtypes.value_counts()` and the leftover object columns (the notebook's "remaining dirty cols") → `log_summary("vectorize_run", ...)` and `finish_run` |
| (new) | Write each row with `to_ddb` in a `batch_writer`, write `_meta#schema`, delete rows for ids that no longer exist |
| matplotlib setup, `Visualizer.*` calls | Removed (now in the visualize Lambda and the frontend) |

The routes follow the same pattern as parse: `POST /vectorize` returns 202 or 409, and `GET /vectorize` returns the status plus `{counts: {parsed_total, vectorized_total}}`.

### visualize (`backend/lambdas/visualize/handler.py`), from `vectorize_json.ipynb` (EDA, Summary visuals, PCA)

`GET /visualize` scans the vectorized table, rebuilds the DataFrame using `_meta#schema.feature_names`, calls `build_visualization_payload`, and returns 200 with the result. It returns 404 `{message: "no vectorized case files yet: run vectorize first"}` if the table is empty, and 405 for any other method. Payload contract:

```jsonc
{
  "run_id": "…", "vectorized_at": "…", "n_casefiles": 5, "n_features": 412,
  "feature_groups":      {"Offense": 37, "Dates": 12, "…": 0, "Other": 9},   // PrefixTreeSeqClassifier (feature-type bar + pie)
  "column_types":        {"numeric": 740, "text": 3, "nested": 12, "empty": 8}, // by value, since dtypes don't survive DynamoDB
  "crime_against":       {"Property": 3, "Person": 2},
  "offense_types":       {"Burglary": 3, "…": 1},                           // top 10 offense_* sums
  "locations": {                                                            // the pipeline emits these, not location_city_*
    "city": {"Seattle": 4},                                                 // location_city values
    "landmark": {"Residence/Home": 2},                                      // location_landmark_* sums > 0 (minus "None")
    "environment": {"residence": 2}                                         // location_environment_* sums > 0
  },
  "evidence_collected":  {"Fingerprints": 2, "Statement Victim": 1},        // evidence_collected_* sums, all columns
  "suspect_force":       {"Handgun": 1, "…": 1},                            // suspect_force_* sums > 0
  "agent_counts":        {"victim_person_count": [1, 2], "…": []},          // histogram inputs
  "temporal": {
    "date_components": {"month": [], "day": [], "year": []},              // TemporalProcessor.extract_date_components_viz
    "time_components": {"hour": [], "minute": []},
    "spirals": {
      "dates": {"linear_t": [], "start": {"x": [], "y": []}, "end": {"x": [], "y": []}},
      "times": {"linear_t": [], "start": {"x": [], "y": []}, "end": {"x": [], "y": []}}
    }
  },
  "pca": {
    "explained_variance_ratio": [0.31, 0.18], "n_features_used": 120,       // every all-numeric column, standardized
    "points": [{"casefile_id": "crime-report-100", "pc1": 1.2, "pc2": -0.4, "crime_against": "Property"}]
    // with < 2 case files or no varying numeric column: "points": [] and a "note"
  }
}
```

The handler adds `run_id` and `vectorized_at` from `_meta#schema`. The notebook cells that only printed "nested data not yet flattened" notes (demographics, objects, motives) aren't carried over. That data will show up on its own once TODO.md item 1 (the flattener fixes) adds those columns.

## Frontend

✅ Done in phase 4, then rebuilt with **React 19, Tailwind CSS 4 and Vite 8** (`infrastructure/frontend/`, details in its README). `npm run build` produces static files in `dist/`: two HTML pages, a shared React chunk, the CSS, and Plotly 4.4.0 (`plotly.js-dist-min` from npm, no CDN) as a separate ~4.5 MB chunk that is loaded only when the analytics page draws its first chart.

- **Pipeline page (`index.html`):** a **Parse** card and a **Vectorize** card (`RunPanel`, state in the `useRun` hook). On load each card GETs its route and, if a run is active, follows it. Clicking POSTs; a 202 or a 409 (a run already active) both lead to following the run: the button is disabled and `pollStatus` checks the GET every 3 seconds (backing off to 30 s on network errors) until `succeeded`, `failed` or `timed_out`. The card shows a status badge (icon + label, never color alone), the run times, the error, the summary fields, a collapsible list of failed case files, and the table counts. Panels are `aria-live`.
- **Analytics page (`analytics.html`):** a **Visualize** button that fetches `/visualize` (it also runs on load with `?run`). The previous charts stay visible, dimmed, while it loads. A 404 shows a note linking to the pipeline page. Sections, drawn by the cards in `src/analytics/cards.jsx` from the pure figure builders in `src/charts/`:
  - **Overview** (`overview.js`): stat tiles (case files, features, numeric share, features used in the PCA) and a thin segmented bar of column types with a counted legend.
  - **Features:** one ranked bar of columns per field group, "Other" last. The notebook's pie of the same numbers was dropped: 14 slices can't be compared by eye, and each group's share is in the tooltip and table.
  - **Offenses, Locations, Evidence and force** (`categoricalBars.js`): ranked horizontal bars, one color, value at the tip, long labels truncated on the axis (full text in the tooltip and table).
  - **People and organizations** (`histograms.js`): small multiples of the four agent counts.
  - **When** (`histograms.js`, `spiral.js`): date and time component histograms, a month timeline, and angular plots of the yearly and daily cycles with the unit circle drawn, start as filled dots and end as open diamonds.
  - **Similarity** (`pca.js`): 2-D PCA scatter by `crime_against`, hover shows `casefile_id`, axis titles show explained variance. Only the first three categorical colors stay distinguishable in every pair, so at most three named categories are shown, plus "Other" and "Not recorded", each with its own marker shape.
- **Chart rules:** the categorical palette was checked with the dataviz validator in both themes. Light mode passes with a contrast warning for orange and aqua, which is why every chart has a "Table" view. Bars are at most 24 px thick with 4 px rounded ends; histogram bars use a width in data units so one or two bins don't stretch across the plot; tick labels are thinned rather than rotated. React renders case-file text as text, and labels are escaped before they reach Plotly.
- **Theme:** the light/dark color roles are CSS variables in `src/styles.css`, mapped to Tailwind utilities (`bg-surface`, `text-muted`, `bg-series-1`, …) with `@theme`. The charts read the same variables, so page and charts always agree. Dark mode follows `prefers-color-scheme` (or `data-theme` on `<html>`), and the charts redraw when it changes.
- **Runtime config:** the pages fetch `config.json` from their own folder at startup (`{"apiEndpoint": …}`), so the API endpoint isn't compiled into the build and one build works for any stack. Without it, both pages show a banner and disable their buttons.
- **Local development:** `npm run dev` (Vite, http://127.0.0.1:5173) serves `config.json` itself and answers `/api` with `mock/mockApi.js`: runs go queued → running → succeeded over about 7 s, a second POST gets 409, and `/api/visualize` returns the sample payload in `src/test/fixtures/`. `MOCK_FAIL`, `MOCK_NO_DATA` and `MOCK_PAYLOAD` select the other states. `API_PROXY_TARGET=<ApiEndpoint>` proxies `/api` to a deployed stack instead, which keeps it same-origin, so `ExtraAllowedOrigin` is no longer needed for local work. No Python or AWS is needed. `npm run preview` serves the production build the same way.
- **Node:** Vite 8, Vitest 5 and jsdom need Node 22.22.2+ or 24.15+. The system Node here is 22.11, so Node 24 was installed with fnm (per user, the system Node is untouched), and `.node-version` pins 24 for `fnm use`. `deploy.ps1` uses the same Node through `fnm exec` when the one on `PATH` is too old.
- **Tests:** `npm test` (Vitest, jsdom, 38 tests) covers the chart and format helpers, config loading, polling, the mock API, and both pages end to end against the mock API on a controlled clock: start → queued → running → succeeded, a failed run, a run already in progress on load, a 409 on click, missing config, network errors, all analytics sections and their tables, `?run`, 404, and an API error that keeps the previous charts. Plotly is stubbed in jsdom. `npm run lint` (ESLint with the React hooks and React Compiler rules) is clean. The pages were also checked in headless Chrome with both `npm run dev` and `npm run preview`: light and dark mode, and the running, failed, no-data and missing-config states.

## How deploy.ps1 works

`scripts/deploy.ps1` runs under Windows PowerShell 5.1 and PowerShell 7, and dot-sources `scripts/common.ps1` (the AWS CLI wrapper, the `.env` reader and the stack helpers). Parameters and usage are under [Deploying](#deploying). It has no personal defaults and finds the AWS CLI on `PATH`.

1. **Case-file bucket.**
   - Reads only `CASEFILE_BUCKET` from `.env`; no other value is read or printed.
   - Checks it's an S3 bucket ARN, then runs `s3api head-bucket` and `get-bucket-location`, and fails if the bucket's region differs from the deploy region.
   - Counts the `.txt` files under `unparsed/` and warns if there are none.
2. **Account settings.** Stops if account-level S3 Block Public Access has `BlockPublicPolicy` or `RestrictPublicBuckets` on. Either the stack would fail on `WebsiteBucketPolicy`, or the site would return 403.
3. **Artifacts bucket** `case-file-analyzer-artifacts-<account>-<region>`, shared by every stack of this project in that account and region:
   - Created if missing. Fails if the name belongs to someone else.
   - Its settings are applied on every run, so a bucket made by hand converges too: all public access blocked, BucketOwnerEnforced, SSE-S3, versioning, an HTTPS-only policy, a lifecycle rule (old versions expire after 30 days, incomplete uploads are aborted after 7), and a `Project` tag.
4. **Embedding model.**
   - Skipped when `model.onnx`, `tokenizer.json` and `config.json` are already under `models/all-MiniLM-L6-v2/`.
   - Otherwise `stage_embedding_model.py` downloads it with fastembed into a temporary cache, copies the five model files into one flat folder with symlinks resolved, and loads that folder once (384-dimensional vectors) before `s3 sync` uploads it. See [Phase 1 results](#phase-1-results) for why the folder is flat.
5. **Lambda zips.** `package_lambdas.py --out-dir <tmp> --report <tmp>/report.json` builds the three zips, failing at 250 MB unzipped. Each `<fn>/<sha256>.zip` is uploaded only if that key isn't in S3 yet, and the keys go to the stack.
6. **Stack.**
   - Stops early with a clear message if the stack is in `ROLLBACK_COMPLETE` (run `destroy.ps1` first) or another operation is in progress.
   - Otherwise runs `aws cloudformation deploy` with `CAPABILITY_IAM` and `--no-fail-on-empty-changeset`. The template goes through `--s3-bucket` (prefix `cloudformation/`), and the stack is tagged `Project` and `Environment`.
   - On failure it prints the failed events from `describe-events --filters FailedEvents=true`.
7. **Frontend**, unless `-SkipFrontend`.
   - Uses `node` on `PATH` if it meets `package.json`'s `engines`, otherwise `fnm exec --using=<.node-version>`.
   - Runs `npm ci` and `npm run build`, then writes `dist/config.json` from the `ApiEndpoint` output.
   - Uploads in an order that never leaves the live site pointing at missing files: hashed `assets/` first (`Cache-Control: public, max-age=31536000, immutable`), then the HTML and `config.json` (`no-cache`), then `--delete` removes files the new build no longer has.
   - Content types are set explicitly, because browsers refuse module scripts with the wrong type, and the CLI guesses types from the Windows registry.
8. **Summary:** the website URL, the API endpoint, the table names, `curl` commands and the destroy command.

`-WhatIf` runs every read-only check (1, 2 and the stack status) and lists steps 3–7 instead of doing them.

Windows PowerShell 5.1 needs some workarounds:

- Native commands run with `$ErrorActionPreference = 'Continue'` around them, because Windows PowerShell turns native stderr into terminating errors under `Stop`, and blank stderr lines into the text `System.Management.Automation.RemoteException`.
- Policy and lifecycle JSON go through `file://` temp files, because 5.1 mangles embedded quotes in native arguments. Files are written as UTF-8 without a BOM.

## How destroy.ps1 works

1. **Plan and confirm.** Prints what it will delete, keep and never touch, then asks you to type the stack name. `-Force` skips the prompt; `-WhatIf` skips it too and prints a "What if" line for each step instead of doing it.
2. **Guard.** Every bucket it would empty or delete is first compared with the case-file bucket (from `.env`, or the stack's `CasefileBucketName` output), and it refuses on a match.
3. **Website bucket.** Emptied, because CloudFormation can't delete a bucket with objects in it.
4. **Stack.** `delete-stack`, then a wait for completion. If the delete fails, it prints the failed events.
5. **Parsed table.** Kept and its name printed, unless `-DeleteParsedData`. Then it asks you to type the table name (or `-Force`), deletes the table and waits. If the stack is already gone, it finds retained tables named `<stack>-ParsedCasefilesTable-*`.
6. **Artifacts bucket.** With `-DeleteArtifacts`, deletes every object version and delete marker (1,000 per call), then the bucket. Other stacks of this project in the same account and region lose their zips too: their functions keep running, but they can't be updated until the next deploy recreates the bucket.
7. **Local build.** Removes `frontend/dist/`, which holds that stack's `config.json`.

## Testing and validation

- **Template:** `cfn-lint` passes (1.64.0, us-east-2; rerun after any template change). Optionally run `cfn-guard` with the AWS Guard rules registry, expecting known exceptions for the public website bucket and missing DLQs. Then run `aws cloudformation validate-template`. Before applying an update, review the change set.
- **Library:** ✅ done; see [Phase 1 results](#phase-1-results). Rerun the isolated smoke test whenever a Lambda's requirements change, because a pruned or undeclared dependency only shows up there.
- **Handlers:** ✅ done; see [Phase 3 results](#phase-3-results). `tests/lambdas/` uses moto for S3 and DynamoDB, with `JSONParser` and (in the unit tests) `VectorizationPipeline` stubbed.
- **Frontend:** ✅ done; see [Frontend](#frontend).
- **Scripts:** checked offline. Both parse cleanly in PowerShell 5.1; the Node-version and `.env` helpers were exercised; both stop with a clear message when the AWS session has expired; `stage_embedding_model.py` ran for real (five files, loads, 384 dims), and `tests/test_stage_embedding_model.py` covers its copy logic. The AWS calls run for the first time in the first deploy.
- **End to end:** ⏳ the steps under [Check it end to end](#check-it-end-to-end), on the first `dev` deploy.

## Phases

1. **Library slimming:** ✅ done. Library changes 1–5 and 7, 53 new tests, `package_lambdas.py`, pinned requirements, zip sizes recorded above.
2. **CloudFormation template:** ✅ done, cfn-lint clean.
3. **`lambdas/common` and the three handlers:** ✅ done. 64 moto tests, isolated handler smoke test, notebook copies in `backend/lambdas/` removed, `examples/json_parser` notebooks updated.
4. **Frontend:** ✅ done. Rebuilt with React, Tailwind and Vite: both pages, chart cards with table views, light/dark themes, an in-Vite mock API, 38 Vitest tests, ESLint; `node_modules/`, `dist/` and `config.json` are in `.gitignore`.
5. **`deploy.ps1` and `destroy.ps1`**, then a full deploy to `dev`. The scripts are ✅ done and checked offline. ⏳ The deploy and the end-to-end run are waiting on `aws login`.
6. **Documentation and cleanup:** write new `cloudformation/README.md` and `scripts/README.md` (the SandoMatch files are already deleted); update TODO.md items 3–4 and `docs/Pipeline-Architecture.md`.

## Known problems to fix

Found while building phases 1–5 and left for later, because each is outside the phase that found it or needs a decision first. Numbered for reference; the order is roughly by impact.

| # | Problem | Impact | Proposed fix | Where |
|---|---|---|---|---|
| 1 | **Taxonomy validators never run.** Each `TAXONOMIC_SERIALIZERS` validator fires only when the validated data contains a `raw` field, and no schema defines one. | Labels such as `offense_types`, `race`, `build` and `gender` stay as the LLM's free text ("witness tampering, arson") instead of taxonomy classes, so the one-hot columns and the charts group by inconsistent strings. Affects the notebooks as well as the Lambdas. | Work out what `raw` was meant to hold (probably the field's raw string before validation), then make the validators map every present value to its class. Add tests on a sample report. This changes the vectorization regression baseline from phase 1. | `parsing_schemas/json_parser/CaseFileParsed.py`, `AgentsParsed.py`, `DrugParsed.py` |
| 2 | **`JSONParser` skips validation.** `_extract_case_file` builds the result with `CaseFileParsed.model_construct(**data)`. | Malformed LLM output is stored as-is and only rejected later, when vectorize validates it (it is then counted as `invalid`). The validators from problem 1 can't run at parse time either. | Validate with `CaseFileParsed.model_validate`, recording validation errors as parse failures; or keep `model_construct` deliberately and document that vectorize is the validation point. Decide together with problem 1. | `parsers/json_parser/JSONParser.py` |
| 3 | **The parse zip may carry fastembed for nothing.** Because of problems 1 and 2, parsing never embeds text. The handler still copies the model from S3 (a few seconds per cold start) in case that changes. | fastembed, onnxruntime (44 MB), Pillow (19 MB) and tokenizers (9 MB) take up about 72 MB of the parse zip, which has 33 MB of headroom under the 250 MB limit. | Once problems 1 and 2 are settled: if parse validates (and therefore embeds), keep everything as is. If not, drop fastembed from `parse/requirements.txt`, remove the `ensure_model()` call and the parse role's model-bucket permissions, and rerun the isolated smoke test. | `backend/lambdas/parse/`, `complete-stack.yaml` (`ParseFunctionRole`) |
| 4 | **Bedrock read timeout is 30 s, with no retry.** `fallback_strategy.timeout_seconds` is also the botocore read timeout, and with Bedrock as the only provider a timed-out call has no provider to fall back to. | A non-streaming Sonnet response for a long report can take longer than 30 s, so those files fail every run. | Watch the first dev runs for `ReadTimeoutError`. If it appears, raise `timeout_seconds` (for example to 120, keeping `PARSE_TIME_RESERVE_SECONDS` above three timeouts), or let `JSONParser` retry the same provider when there is no other. | `config/provider_config.json`, `LLMProviderManager.py`, `JSONParser.py` |
| 5 | **`DataImputer` relies on chained in-place `fillna`.** `cleaned_df[col].fillna(..., inplace=True)` (lines 124, 160, 185) works in pandas 2 but warns; under pandas 3's copy-on-write it silently does nothing. | Upgrading pandas past the pinned 2.2.3 would leave missing values unimputed without any error. | Replace with `cleaned_df[col] = cleaned_df[col].fillna(...)` and rerun the phase 1 regression comparison. | `vectorization/DataImputer.py` |
| 6 | **Status polling does real work.** Each `GET /parse` lists the unparsed prefix and scans the parsed table's keys; each `GET /vectorize` counts both tables. The page polls every 3 seconds during a run. | Fine for hundreds of case files; slow and costly for hundreds of thousands. | Compute the counts in the background run and store them in `_meta#last_run`, so GET reads one item. | `backend/lambdas/parse/handler.py`, `vectorize/handler.py` |
| 7 | **Visualize reads the whole vectorized table** inside its 29-second limit. | Works for thousands of case files (about 30 KB each); past that, requests time out. | Have the vectorize run precompute the payload and store it in S3 (DynamoDB's 400 KB item limit is too small for many PCA points); visualize then returns or redirects to it. | `backend/lambdas/vectorize/handler.py`, `visualize/handler.py` |
| 8 | **Most vectorized columns are still `object` dtype** (711 of 763 on the samples). TODO.md item 1 (flattener dtypes and aggregates). | The pipeline's scaler skips those columns, and the PCA chart leaves out nested data (persons, motives). | TODO.md item 1. | `vectorization/NestedStructureFlattener.py` |
| 9 | **One test has been failing since the demo scripts were deleted.** `test_examples_parser.py::TestExamplesParserIntegration::test_langchain_demo_integration` imports `examples/json_parser/json_parser_demo.py`. | The suite always shows one failure, which hides new ones. | Delete the test or point it at `parse_json.ipynb` (for example with nbclient and a stubbed parser). | `tests/test_examples_parser.py` |

The security and hosting items (no API authentication, HTTP-only website, account-level Block Public Access, Bedrock model access, SSE-KMS on the case-file bucket) are under [Risks and open items](#risks-and-open-items).

## Risks and open items

- **The API has no authentication.** Throttling limits cost, but anyone with the URL can start Bedrock runs. Add an authorizer (Cognito or an IAM-signed proxy) before real case data goes into the bucket.
- **The website is HTTP only.** S3 website endpoints don't support HTTPS. For production, consider CloudFront with origin access control.
- **Account-level S3 Block Public Access** makes the website bucket policy fail to deploy. `deploy.ps1` checks for it in step 2.
- **Bedrock model access:** the account has to have access to the model behind `BedrockModelId`, and the global inference profile has to exist in the deploy region. If `BedrockFoundationModelPattern` is too narrow, `AccessDenied` from Bedrock is the symptom.
- **Case-file bucket encryption:** if the bucket uses SSE-KMS with a customer-managed key, the parse role also needs `kms:Decrypt` on that key. That would be a new template parameter.
- **Run time:** parsing at about 30–60 s per file means `ParseBatchSize=10` fits comfortably in 15 minutes. For larger datasets, move to an SQS queue with one parse per message.
- **Pruned and pinned dependencies:** `package_lambdas.py` removes sympy, mpmath and zstandard on the grounds that nothing imports them. A new onnxruntime, fastembed or langsmith release could change that. The requirements are pinned for this reason; rerun the smoke test before raising any pin.
- **Parse headroom is 33 MB.** The handler and `common/` add very little (about 0.1 MB). A heavier dependency (e.g. a second LLM SDK) would have to come out of that budget.
