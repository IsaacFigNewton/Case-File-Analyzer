"""
Visualize Lambda: vectorized-casefiles table -> chart data JSON for analytics.html.

Refactored from the EDA, "Summary visuals" and PCA sections of
examples/json_parser/vectorize_json.ipynb. The notebook drew the charts with
matplotlib; here build_visualization_payload() computes the same data and
the browser draws it (see the payload contract in infrastructure/REFACTOR-PLAN.md).

Route: GET /visualize -> 200 with the payload, or 404 before the first vectorize run.
"""
from functools import lru_cache
import os
from typing import Any, Dict

import boto3

from common import api
from common.ddb import KEY, SCHEMA_ID, from_ddb, get_item, scan_all
from common.log import get_logger

logger = get_logger(__name__)


@lru_cache(maxsize=None)
def _table() -> Any:
    name = os.environ.get("VECTORIZED_TABLE_NAME")
    if not name:
        raise RuntimeError("environment variable VECTORIZED_TABLE_NAME is not set")
    return boto3.resource("dynamodb").Table(name)


def load_vectorized() -> Any:
    """The vectorized rows as a DataFrame (index = casefile_id), in id order."""
    import pandas as pd

    rows = {item[KEY]: from_ddb(item.get("features") or {}) for item in scan_all(_table())}
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame.from_dict(rows, orient="index").astype(object)
    return df.sort_index()


def build_payload() -> Dict[str, Any]:
    from casefile_parser.vectorization.VisualizationData import build_visualization_payload

    df = load_vectorized()
    if df.empty:
        return {}
    schema = from_ddb(get_item(_table(), SCHEMA_ID) or {})
    payload = build_visualization_payload(df, feature_names=schema.get("feature_names"))
    return {"run_id": schema.get("run_id"), "vectorized_at": schema.get("vectorized_at"), **payload}


def lambda_handler(event: Any, context: Any) -> Dict[str, Any]:
    if api.method(event) != "GET":
        return api.method_not_allowed(event)
    try:
        payload = build_payload()
    except Exception:
        logger.exception("could not build the visualization payload")
        return api.json_response(500, {"message": "internal error; see the function's logs"})
    if not payload:
        return api.json_response(404, {"message": "no vectorized case files yet: run vectorize first"})
    return api.json_response(200, payload)
