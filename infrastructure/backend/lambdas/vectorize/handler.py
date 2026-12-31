"""
Vectorize Lambda: parsed-casefiles table -> VectorizationPipeline -> vectorized-casefiles table.

Refactored from the "Load parsed files", "Vectorize" and "Data cleanliness
eval" sections of examples/json_parser/vectorize_json.ipynb:

- The notebook loaded parsed JSON files through CaseFileManager, which
  validates each one as CaseFileParsed. Here every item in the parsed table is
  validated the same way; items that fail are counted and skipped.
- ``VectorizationPipeline(normalize=True, pca_components=None)`` is refit on
  the whole dataset on every run, as in the notebook. Each output row is
  written to the vectorized table under the same casefile_id, rows for ids no
  longer in the parsed table are deleted, and ``_meta#schema`` records the
  column order so the visualize Lambda can rebuild the DataFrame.
- The notebook's pipeline summary and data-quality printout (shape, missing
  values, dtype counts, the columns still of object dtype) become the run
  summary, stored in ``_meta#last_run`` and logged as JSON.
- Charts moved to the visualize Lambda and the browser, so the
  ``*_components`` columns the temporal charts need are kept, not dropped.

Routes: POST /vectorize (202, or 409 while a run is going), GET /vectorize (status).
"""
from datetime import datetime, timezone
from functools import lru_cache
import os
from typing import Any, Dict, List, Tuple

import boto3

from common import jobs
from common.ddb import KEY, SCHEMA_ID, all_ids, count_items, delete_ids, from_ddb, scan_all, to_ddb, truncate
from common.embedding_model import ensure_model
from common.log import get_logger

logger = get_logger(__name__)


def _env(name: str) -> str:
    value = os.environ.get(name)
    if value is None:
        raise RuntimeError(f"environment variable {name} is not set")
    return value


@lru_cache(maxsize=None)
def _parsed_table() -> Any:
    return boto3.resource("dynamodb").Table(_env("PARSED_TABLE_NAME"))


@lru_cache(maxsize=None)
def _vectorized_table() -> Any:
    return boto3.resource("dynamodb").Table(_env("VECTORIZED_TABLE_NAME"))


def load_parsed() -> Tuple[List[str], List[Any], List[Dict[str, str]]]:
    """(ids, CaseFileParsed instances, invalid items) from the parsed table, in id order."""
    from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed

    ids, instances, invalid = [], [], []
    items = sorted(scan_all(_parsed_table(), attributes=["casefile"]), key=lambda item: item[KEY])
    for item in items:
        try:
            instances.append(CaseFileParsed(**from_ddb(item.get("casefile") or {})))
            ids.append(item[KEY])
        except Exception as error:
            invalid.append({KEY: item[KEY], "error": f"{type(error).__name__}: {error}"[:500]})
    return ids, instances, invalid


def quality_summary(df: Any) -> Dict[str, Any]:
    """The notebook's data-quality check as data."""
    object_columns = [col for col, dtype in df.dtypes.items() if str(dtype) in ("object", "str", "string")]
    return {
        "n_casefiles": int(df.shape[0]),
        "n_features": int(df.shape[1]),
        "missing_values": int(df.isnull().sum().sum()),
        "dtype_counts": {str(dtype): int(n) for dtype, n in df.dtypes.astype(str).value_counts().items()},
        "object_columns": len(object_columns),
        "object_column_names": truncate(object_columns),
    }


def _pipeline_summary(pipeline: Any) -> Dict[str, Any]:
    summary = dict(pipeline.get_pipeline_summary())
    # one mean per normalized column: too long for a summary, and the scaler isn't reused
    scaler_mean = summary.pop("scaler_mean", None)
    if scaler_mean is not None:
        summary["num_normalized_features"] = len(scaler_mean)
    return summary


def run(run_id: str, context: Any) -> Dict[str, Any]:
    from casefile_parser.vectorization.VectorizationPipeline import VectorizationPipeline

    ids, instances, invalid = load_parsed()
    summary: Dict[str, Any] = {
        "parsed_items": len(ids) + len(invalid),
        "invalid": len(invalid),
        "invalid_items": truncate(invalid),
    }
    if not instances:
        raise jobs.RunFailed("no valid parsed case files; run parse first", summary)

    ensure_model()  # EventMapper embeds event frames
    pipeline = VectorizationPipeline(normalize=True, pca_components=None, verbose=False)
    df = pipeline.fit_transform(instances)
    df.index = ids
    summary.update(quality_summary(df))
    pipeline_summary = _pipeline_summary(pipeline)
    summary["pipeline"] = pipeline_summary

    vectorized_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    table = _vectorized_table()
    previous_ids = all_ids(table)
    with table.batch_writer(overwrite_by_pkeys=[KEY]) as batch:
        for casefile_id, row in df.to_dict(orient="index").items():
            batch.put_item(Item={
                KEY: casefile_id,
                "features": to_ddb(row),
                "run_id": run_id,
                "vectorized_at": vectorized_at,
            })
    summary["written"] = len(df)
    summary["deleted_stale"] = delete_ids(table, sorted(previous_ids - set(ids)))

    table.put_item(Item={
        KEY: SCHEMA_ID,
        "run_id": run_id,
        "vectorized_at": vectorized_at,
        "feature_names": [str(col) for col in df.columns],
        "binary_columns": [str(col) for col in (pipeline.binary_columns or [])],
        "n_casefiles": len(df),
        "pipeline_summary": to_ddb(pipeline_summary),
    })
    return summary


def counts() -> Dict[str, Any]:
    return {
        "parsed_total": count_items(_parsed_table()),
        "vectorized_total": count_items(_vectorized_table()),
    }


def lambda_handler(event: Any, context: Any) -> Dict[str, Any]:
    return jobs.dispatch(event, context, name="vectorize", table=_vectorized_table(), run=run, counts=counts)
