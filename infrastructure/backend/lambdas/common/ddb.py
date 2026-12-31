"""
DynamoDB helpers: value conversion and paginated scans.

Both case-file tables use the string partition key ``casefile_id``. Items whose
id starts with ``_meta#`` (run status, vectorization schema) are bookkeeping,
not case files, and every scan here skips them.

to_ddb() makes a value storable:
- floats become Decimal; NaN and infinity become None
- numbers too small for DynamoDB (below 1e-130) become 0
- tuples, sets and numpy arrays become lists
- pandas Series and other mappings become maps with string keys
  (the vectorization pipeline leaves Series inside some cells)
- numpy scalars become Python scalars; dates become ISO strings
from_ddb() turns Decimals back into int or float.
"""
from datetime import date, datetime
from decimal import Decimal
import math
from typing import Any, Dict, Iterable, Iterator, List, Mapping, Optional, Set

import numpy as np
import pandas as pd

KEY = "casefile_id"
META_PREFIX = "_meta#"
LAST_RUN_ID = f"{META_PREFIX}last_run"
SCHEMA_ID = f"{META_PREFIX}schema"

# DynamoDB numbers: magnitude 1e-130 to just under 1e126, up to 38 digits
_DDB_MIN_MAGNITUDE = 1e-130
_DDB_MAX_MAGNITUDE = 1e126
# DynamoDB rejects empty attribute names, which includes map keys
EMPTY_KEY = "(empty)"


def is_meta(item_id: Any) -> bool:
    return isinstance(item_id, str) and item_id.startswith(META_PREFIX)


# ----------------------------------------------------------------------------
# value conversion
# ----------------------------------------------------------------------------

def _float_to_ddb(value: float) -> Optional[Decimal]:
    if not math.isfinite(value):
        return None
    magnitude = abs(value)
    if magnitude >= _DDB_MAX_MAGNITUDE:
        return None
    if magnitude < _DDB_MIN_MAGNITUDE:
        return Decimal(0)
    # repr() is the shortest string that round-trips to the same float
    return Decimal(repr(float(value)))


def _decimal_to_ddb(value: Decimal) -> Optional[Decimal]:
    if not value.is_finite():
        return None
    if value.is_zero():
        return Decimal(0)
    in_range = _DDB_MIN_MAGNITUDE <= abs(value) < _DDB_MAX_MAGNITUDE
    if in_range and len(value.as_tuple().digits) <= 38:
        return value
    return _float_to_ddb(float(value))


def _key(key: Any) -> str:
    text = str(key)
    return text if text else EMPTY_KEY


def to_ddb(value: Any) -> Any:
    """Convert a value (recursively) to types boto3 can write to DynamoDB."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return _float_to_ddb(float(value))
    if isinstance(value, Decimal):
        return _decimal_to_ddb(value)
    if isinstance(value, str):
        return value
    if isinstance(value, (pd.Series, Mapping)):
        return {_key(k): to_ddb(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset, np.ndarray)):
        items = sorted(value, key=str) if isinstance(value, (set, frozenset)) else value
        return [to_ddb(v) for v in items]
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return to_ddb(value.item())
    return str(value)


def from_ddb(value: Any) -> Any:
    """Convert a value read from DynamoDB (recursively): Decimal -> int or float."""
    if isinstance(value, Decimal):
        if value == value.to_integral_value():
            return int(value)
        return float(value)
    if isinstance(value, Mapping):
        return {k: from_ddb(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [from_ddb(v) for v in value]
    if isinstance(value, (set, frozenset)):
        return sorted((from_ddb(v) for v in value), key=str)
    return value


def json_safe(value: Any) -> Any:
    """Convert a value (recursively) to plain JSON types; NaN and infinity become None."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating, Decimal)):
        number = float(value)
        if not math.isfinite(number):
            return None
        if isinstance(value, Decimal) and value == value.to_integral_value():
            return int(value)
        return number
    if isinstance(value, str):
        return value
    if isinstance(value, (pd.Series, Mapping)):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset, np.ndarray)):
        items = sorted(value, key=str) if isinstance(value, (set, frozenset)) else value
        return [json_safe(v) for v in items]
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return json_safe(value.item())
    return str(value)


# ----------------------------------------------------------------------------
# scans
# ----------------------------------------------------------------------------

def _scan_pages(table: Any, **kwargs: Any) -> Iterator[Dict[str, Any]]:
    while True:
        page = table.scan(**kwargs)
        yield page
        last_key = page.get("LastEvaluatedKey")
        if not last_key:
            return
        kwargs["ExclusiveStartKey"] = last_key


def scan_all(table: Any, attributes: Optional[Iterable[str]] = None) -> Iterator[Dict[str, Any]]:
    """
    Every case-file item in the table (all pages), skipping ``_meta#*`` items.

    Args:
        attributes: if given, read only these attributes (the key is always included)
    """
    kwargs: Dict[str, Any] = {}
    if attributes is not None:
        names = [KEY] + [a for a in attributes if a != KEY]
        placeholders = {f"#a{i}": name for i, name in enumerate(names)}
        kwargs["ProjectionExpression"] = ", ".join(placeholders)
        kwargs["ExpressionAttributeNames"] = placeholders
    for page in _scan_pages(table, **kwargs):
        for item in page.get("Items", []):
            if not is_meta(item.get(KEY)):
                yield item


def all_ids(table: Any) -> Set[str]:
    """The casefile_id of every case-file item in the table."""
    return {item[KEY] for item in scan_all(table, attributes=[KEY])}


def count_items(table: Any) -> int:
    """Number of case-file items in the table (``_meta#*`` items not counted)."""
    total = 0
    for page in _scan_pages(
        table,
        Select="COUNT",
        FilterExpression="NOT begins_with(#k, :meta)",
        ExpressionAttributeNames={"#k": KEY},
        ExpressionAttributeValues={":meta": META_PREFIX},
    ):
        total += page.get("Count", 0)
    return total


def get_item(table: Any, item_id: str) -> Optional[Dict[str, Any]]:
    return table.get_item(Key={KEY: item_id}, ConsistentRead=True).get("Item")


def delete_ids(table: Any, ids: Iterable[str]) -> int:
    """Delete these case-file items; returns how many were deleted."""
    count = 0
    with table.batch_writer() as batch:
        for item_id in ids:
            batch.delete_item(Key={KEY: item_id})
            count += 1
    return count


def truncate(values: List[Any], limit: int = 50) -> List[Any]:
    """The first ``limit`` values, for summaries that must stay small."""
    return list(values[:limit])
