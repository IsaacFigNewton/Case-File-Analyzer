"""
VisualizationData: turns vectorized case files into chart data for the
frontend's analytics page.

build_visualization_payload() computes the data behind the charts in
examples/json_parser/vectorize_json.ipynb and returns it as plain JSON types
(dict / list / str / int / float / None). The browser draws the charts, so
this module needs only numpy and pandas: no matplotlib, and PCA uses
NumpyTransforms instead of scikit-learn.

The input DataFrame has one row per case file (index = casefile_id) and the
columns VectorizationPipeline produces. It may come straight from the
pipeline or be rebuilt from DynamoDB, where numbers are Decimal, tuples are
lists and dtypes are lost, so every value is checked rather than relying on
column dtypes.
"""
from decimal import Decimal
import math
import numbers
from typing import Any, Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

from ..config.vectorization_config import DATE_ENCODING, TIME_ENCODING
from ..storage.sequence_storage.PrefixTreeSeqClassifier import PrefixTreeSeqClassifier
from .NumpyTransforms import PCA, StandardScaler

AGENT_COUNT_COLUMNS = [
    "victim_person_count",
    "suspect_person_count",
    "victim_organization_count",
    "suspect_organization_count",
]

# one-hot labels that mean "no value" rather than a category
_EMPTY_LABELS = {"None", "nan", ""}


# ----------------------------------------------------------------------------
# value helpers
# ----------------------------------------------------------------------------

def _is_missing(value: Any) -> bool:
    if value is None or value is pd.NA or value is pd.NaT:
        return True
    if isinstance(value, (float, np.floating)):
        return math.isnan(value)
    if isinstance(value, Decimal):
        return value.is_nan()
    return False


def _is_number(value: Any) -> bool:
    """True for ints, floats, Decimals and booleans (not for strings, lists or dicts)."""
    return isinstance(value, (bool, np.bool_, numbers.Number)) and not isinstance(value, complex)


def _to_float(value: Any) -> float:
    if _is_missing(value) or not _is_number(value):
        return math.nan
    return float(value)


def _numeric(series: pd.Series) -> pd.Series:
    """The column as floats; anything that is not a number becomes NaN."""
    return series.map(_to_float).astype(float)


def _is_numeric_column(series: pd.Series) -> bool:
    """True if every present value is a number or boolean and at least one is present."""
    present = [v for v in series if not _is_missing(v)]
    return bool(present) and all(_is_number(v) for v in present)


def _plain_number(value: float) -> Any:
    """int for whole numbers, float otherwise, None for NaN/inf."""
    if value is None or not math.isfinite(value):
        return None
    return int(value) if float(value).is_integer() else float(value)


def _json_safe(obj: Any) -> Any:
    """Recursively convert numpy/Decimal values to JSON types; NaN and inf become None."""
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, np.ndarray)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating, Decimal)):
        return _plain_number(float(obj))
    return obj


def _pretty(label: str) -> str:
    return label.replace("_", " ").title()


# ----------------------------------------------------------------------------
# chart sections
# ----------------------------------------------------------------------------

def feature_groups(columns: Iterable[str]) -> Dict[str, int]:
    """
    Number of feature columns in each top-level PrefixTreeSeqClassifier
    category ("Offense", "Dates", "Victim", ...) plus "Other" for columns that
    match no prefix. Same counting as the notebook's feature-type charts.
    """
    classifier = PrefixTreeSeqClassifier()
    for column in dict.fromkeys(columns):  # add each name once
        classifier.add_string(column)

    groups: Dict[str, int] = {}
    accounted = set()
    for key, child in classifier.seq_class_tree.children.items():
        groups[key.capitalize()] = len(child.items)
        accounted.update(f"{key}_{item}" for item in child.items)
    groups["Other"] = len(set(classifier.seq_class_tree.items) - accounted)
    return groups


def column_types(df: pd.DataFrame) -> Dict[str, int]:
    """Count columns by what their values are: numeric, text, nested (lists/dicts) or empty."""
    counts = {"numeric": 0, "text": 0, "nested": 0, "empty": 0}
    for column in df.columns:
        present = [v for v in df[column] if not _is_missing(v)]
        if not present:
            counts["empty"] += 1
        elif all(_is_number(v) for v in present):
            counts["numeric"] += 1
        elif any(isinstance(v, (list, tuple, dict, np.ndarray, pd.Series)) for v in present):
            counts["nested"] += 1
        else:
            counts["text"] += 1
    return counts


def value_counts(df: pd.DataFrame, column: str) -> Dict[str, int]:
    """Counts of the text values in one categorical column (missing values skipped)."""
    if column not in df.columns:
        return {}
    values = [str(v) for v in df[column] if not _is_missing(v) and not _is_number(v)
              and not isinstance(v, (list, tuple, dict))]
    return {k: int(v) for k, v in pd.Series(values, dtype=object).value_counts().items()}


def prefix_sums(df: pd.DataFrame,
        prefix: str,
        top_n: Optional[int] = None,
        positive_only: bool = True,
        pretty_labels: bool = False
    ) -> Dict[str, Any]:
    """
    Sum each one-hot column whose name starts with prefix, keyed by the rest
    of the name, largest first. Labels meaning "no value" (None, nan) are
    left out.
    """
    sums = []
    for column in df.columns:
        if not column.startswith(prefix):
            continue
        label = column[len(prefix):]
        if label in _EMPTY_LABELS:
            continue
        total = float(np.nansum(_numeric(df[column]).to_numpy()))
        if positive_only and total <= 0:
            continue
        sums.append((_pretty(label) if pretty_labels else label, total))
    sums.sort(key=lambda item: item[1], reverse=True)  # stable: ties keep column order
    if top_n is not None:
        sums = sums[:top_n]
    return {label: _plain_number(total) for label, total in sums}


def agent_counts(df: pd.DataFrame) -> Dict[str, List[Any]]:
    """Per-column lists of the agent count values, for histograms."""
    return {
        column: [_plain_number(v) for v in _numeric(df[column]).dropna()]
        for column in AGENT_COUNT_COLUMNS
        if column in df.columns
    }


def _components(df: pd.DataFrame, columns: List[str], names: List[str]) -> Dict[str, List[Any]]:
    """Split [month, day, year]-style component lists from several columns into one list per name."""
    out: Dict[str, List[Any]] = {name: [] for name in names}
    for column in columns:
        if column not in df.columns:
            continue
        for value in df[column]:
            if not isinstance(value, (list, tuple, np.ndarray)) or len(value) < len(names):
                continue
            numbers_ = [_to_float(v) for v in value[:len(names)]]
            if any(math.isnan(n) for n in numbers_):
                continue
            for name, number in zip(names, numbers_):
                out[name].append(_plain_number(number))
    return out


def _spiral(df: pd.DataFrame, prefix: str) -> Dict[str, Any]:
    """Linear and angular spiral coordinates for one temporal prefix ("dates" or "times")."""
    out: Dict[str, Any] = {"linear_t": []}
    for part in ("start", "end"):
        linear = f"{prefix}_{part}_linear_t"
        if linear in df.columns:
            out["linear_t"].extend(_plain_number(v) for v in _numeric(df[linear]).dropna())
        xs: List[Any] = []
        ys: List[Any] = []
        x_col, y_col = f"{prefix}_{part}_angular_x", f"{prefix}_{part}_angular_y"
        if x_col in df.columns and y_col in df.columns:
            for x, y in zip(_numeric(df[x_col]), _numeric(df[y_col])):
                if math.isfinite(x) and math.isfinite(y):
                    xs.append(float(x))
                    ys.append(float(y))
        out[part] = {"x": xs, "y": ys}
    return out


def temporal(df: pd.DataFrame) -> Dict[str, Any]:
    return {
        "date_components": _components(
            df, ["dates_start_components", "dates_end_components"], list(DATE_ENCODING["components"])
        ),
        "time_components": _components(
            df, ["times_start_components", "times_end_components"], list(TIME_ENCODING["components"])
        ),
        "spirals": {
            "dates": _spiral(df, "dates"),
            "times": _spiral(df, "times"),
        },
    }


def pca_projection(df: pd.DataFrame, label_column: str = "crime_against") -> Dict[str, Any]:
    """
    2-D PCA of the case files.

    Uses every column whose values are all numbers or booleans (so one-hot
    columns stored as object dtype count too). Missing values are filled with
    the column mean, constant columns are dropped, and the rest are
    standardized (mean 0, std 1) before the SVD, matching
    VectorizationPipeline(normalize=True, pca_components=2). Component signs
    are fixed so that each component's largest loading is positive, making
    the output deterministic.
    """
    result: Dict[str, Any] = {"explained_variance_ratio": [], "n_features_used": 0, "points": []}
    numeric_columns = [c for c in df.columns if _is_numeric_column(df[c])]
    if len(df) < 2 or not numeric_columns:
        result["note"] = "PCA needs at least 2 case files and 1 numeric feature"
        return result

    X = np.column_stack([_numeric(df[c]).to_numpy(dtype=float) for c in numeric_columns])
    means = np.nanmean(X, axis=0)
    X = np.where(np.isnan(X), means, X)
    keep = X.std(axis=0) > 0
    if not keep.any():
        result["note"] = "every numeric feature is constant across the case files"
        return result

    k = min(2, len(df), int(keep.sum()))
    pca = PCA(n_components=k)
    scores = pca.fit_transform(StandardScaler().fit_transform(X[:, keep]))
    ratios = pca.explained_variance_ratio_

    labels = df[label_column] if label_column in df.columns else pd.Series([None] * len(df), index=df.index)
    points = []
    for i, (casefile_id, label) in enumerate(zip(df.index, labels)):
        points.append({
            "casefile_id": str(casefile_id),
            "pc1": float(scores[i, 0]),
            "pc2": float(scores[i, 1]) if k > 1 else 0.0,
            label_column: None if _is_missing(label) else str(label),
        })

    result["explained_variance_ratio"] = [float(r) for r in ratios[:k]]
    result["n_features_used"] = int(keep.sum())
    result["points"] = points
    return result


# ----------------------------------------------------------------------------
# entry point
# ----------------------------------------------------------------------------

def build_visualization_payload(
        df: pd.DataFrame,
        feature_names: Optional[List[str]] = None,
        top_n: int = 10
    ) -> Dict[str, Any]:
    """
    Build the analytics-page chart data from vectorized case files.

    Args:
        df: one row per case file, index = casefile_id, columns as produced by
            VectorizationPipeline (values may be Decimal / list after a
            DynamoDB round trip).
        feature_names: column order to use (e.g. from the vectorized table's
            schema item); columns not in df are ignored. Defaults to df's columns.
        top_n: number of offense types to keep.

    Returns:
        JSON-ready dict; see infrastructure/REFACTOR-PLAN.md for the contract.
    """
    if feature_names is not None:
        df = df[[c for c in feature_names if c in df.columns]]

    payload = {
        "n_casefiles": int(len(df)),
        "n_features": int(len(df.columns)),
        "feature_groups": feature_groups(df.columns),
        "column_types": column_types(df),
        "crime_against": value_counts(df, "crime_against"),
        "offense_types": prefix_sums(df, "offense_types_", top_n=top_n),
        "locations": {
            "city": value_counts(df, "location_city"),
            "landmark": prefix_sums(df, "location_landmark_"),
            "environment": prefix_sums(df, "location_environment_"),
        },
        "evidence_collected": prefix_sums(df, "evidence_collected_", positive_only=False, pretty_labels=True),
        "suspect_force": prefix_sums(df, "suspect_force_"),
        "agent_counts": agent_counts(df),
        "temporal": temporal(df),
        "pca": pca_projection(df),
    }
    return _json_safe(payload)
