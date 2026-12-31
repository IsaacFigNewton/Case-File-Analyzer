"""
Parse Lambda: raw case files in S3 -> JSONParser on Bedrock -> parsed-casefiles table.

Refactored from examples/json_parser/parse_json.ipynb:

- The notebook's CaseFileManager listing becomes a paginated listing of
  UNPARSED_PREFIX in the case-file bucket, minus ids already in the table.
- Each run parses at most PARSE_BATCH_SIZE files (oldest-first by id) and stops
  starting new ones when less than PARSE_TIME_RESERVE_SECONDS of the function
  timeout is left, so a run never dies halfway through a file.
- Each parsed case file is written to DynamoDB as soon as it is parsed
  (``model_dump(exclude_unset, exclude_defaults, exclude_none)``, as in the
  notebook), so a crash keeps the work already done. The next run picks up
  whatever is still pending.
- The notebook's printed "Parsing Summary" becomes the run summary, stored in
  ``_meta#last_run`` and logged as JSON.

Routes: POST /parse (202, or 409 while a run is going), GET /parse (status).
"""
from datetime import datetime, timezone
from functools import lru_cache
import os
from typing import Any, Dict, List, Tuple

import boto3

from common import jobs
from common.ddb import KEY, all_ids, count_items, to_ddb
from common.embedding_model import ensure_model
from common.log import get_logger

logger = get_logger(__name__)


# ----------------------------------------------------------------------------
# configuration and clients (created once per container)
# ----------------------------------------------------------------------------

def _env(name: str, default: str = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"environment variable {name} is not set")
    return value


def batch_size() -> int:
    return int(_env("PARSE_BATCH_SIZE", "10"))


def time_reserve_ms() -> int:
    """Time to keep in hand when starting a file: one Bedrock call with retries, plus the write."""
    return int(float(_env("PARSE_TIME_RESERVE_SECONDS", "150")) * 1000)


@lru_cache(maxsize=None)
def _table() -> Any:
    return boto3.resource("dynamodb").Table(_env("PARSED_TABLE_NAME"))


@lru_cache(maxsize=None)
def _storage() -> Any:
    from casefile_parser.storage.backends.S3StorageBackend import S3StorageBackend
    return S3StorageBackend(boto3.client("s3"), _env("CASEFILE_BUCKET_NAME"))


@lru_cache(maxsize=None)
def _parser() -> Any:
    """JSONParser with Bedrock as its only provider, on BEDROCK_MODEL_ID."""
    from casefile_parser.LLMProviderManager import LLMProviderManager
    from casefile_parser.parsers.json_parser.JSONParser import JSONParser

    manager = LLMProviderManager(model_id=_env("BEDROCK_MODEL_ID"))
    # The zip has no other provider SDKs and the function no API keys, but say so
    # explicitly: never fall back to a third-party API from here.
    manager.providers = {"bedrock": manager.providers["bedrock"]}
    return JSONParser(llm_provider_manager=manager)


# ----------------------------------------------------------------------------
# work
# ----------------------------------------------------------------------------

def list_unparsed() -> Dict[str, str]:
    """casefile_id -> S3 key for every raw case file under UNPARSED_PREFIX."""
    prefix = _env("UNPARSED_PREFIX", "unparsed/")
    extension = _env("UNPARSED_FILE_EXT", "txt").lstrip(".")
    suffix = f".{extension}"
    keys = _storage().list_files(prefix, extension)
    # The id is the key without the prefix and extension: unparsed/crime-report-100.txt
    # -> crime-report-100, the same name the notebook gives the parsed JSON file.
    return {key[len(prefix):-len(suffix)]: key for key in keys if key.startswith(prefix)}


def parse_document(text: str) -> Dict[str, Any]:
    """Parse one raw case file into the dict the notebook stored as JSON."""
    result = _parser().parse(text)
    case_file = result.get("case_file") if result else None
    if case_file is None:
        raise ValueError("the parser returned no case file (see the function's logs)")
    if hasattr(case_file, "model_dump"):
        return case_file.model_dump(exclude_unset=True, exclude_defaults=True, exclude_none=True)
    return dict(case_file)


def _pending() -> Tuple[Dict[str, str], List[str], int]:
    """(unparsed id -> key, ids not yet in the table in id order, ids already there)."""
    unparsed = list_unparsed()
    existing = all_ids(_table())
    pending = sorted(set(unparsed) - existing)
    return unparsed, pending, len(set(unparsed) & existing)


def run(run_id: str, context: Any) -> Dict[str, Any]:
    unparsed, pending, skipped_existing = _pending()
    batch = pending[:batch_size()]
    summary: Dict[str, Any] = {
        "found": len(unparsed),
        "skipped_existing": skipped_existing,
        "pending_before": len(pending),
        "attempted": 0,
        "parsed": 0,
        "failed": 0,
        "stopped_early": False,
        "failures": [],
    }
    if batch:
        # JSONParser builds case files with model_construct(), which skips the schema's
        # validators, so today parsing never embeds text. The validators embed taxonomy
        # labels when they do run, so fetch the model anyway (a few seconds per cold
        # start) rather than fail mid-run if a parse path ever validates.
        ensure_model()

    model_id = _env("BEDROCK_MODEL_ID")
    table = _table()
    for casefile_id in batch:
        remaining = context.get_remaining_time_in_millis() if context is not None else None
        if remaining is not None and remaining < time_reserve_ms():
            summary["stopped_early"] = True
            logger.warning("stopping with %d ms left; %s and later files wait for the next run",
                           remaining, casefile_id)
            break

        key = unparsed[casefile_id]
        summary["attempted"] += 1
        logger.info("[%d/%d] parsing %s", summary["attempted"], len(batch), key)
        try:
            parsed = parse_document(_storage().read_file(key))
            table.put_item(Item={
                KEY: casefile_id,
                "casefile": to_ddb(parsed),
                "source_key": key,
                "parsed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "model_id": model_id,
                "run_id": run_id,
            })
            summary["parsed"] += 1
            logger.info("parsed %s (%d top-level fields)", casefile_id, len(parsed))
        except Exception as error:
            logger.exception("failed to parse %s", casefile_id)
            summary["failed"] += 1
            summary["failures"].append({KEY: casefile_id, "error": f"{type(error).__name__}: {error}"[:500]})

    summary["pending_after"] = summary["pending_before"] - summary["parsed"]
    attempted = summary["attempted"]
    summary["success_rate"] = round(summary["parsed"] / attempted, 3) if attempted else None
    if attempted and not summary["parsed"]:
        raise jobs.RunFailed(f"all {attempted} attempted case files failed to parse", summary)
    return summary


def counts() -> Dict[str, Any]:
    unparsed, pending, _ = _pending()
    return {
        "parsed_total": count_items(_table()),
        "unparsed_total": len(unparsed),
        "pending": len(pending),
    }


def lambda_handler(event: Any, context: Any) -> Dict[str, Any]:
    return jobs.dispatch(event, context, name="parse", table=_table(), run=run, counts=counts)
