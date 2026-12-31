"""
Loads vectorization_config.json, the settings for encoding dates and times.

  - FEATURE_PREFIXES / FEATURE_PREFIX_DELIM: column-name prefixes used to
    group vectorized columns into categories, and the word separator.
  - TEMPORAL_FIELD_PAIRS: (start, end) field pairs filled from each other
    when one of the two is missing.
  - DATE_ENCODING / TIME_ENCODING: for each, the strptime formats accepted,
    the datetime attributes to extract (components, in order), the weight of
    each component, and the cycle length (one full turn of the spiral), all
    in the same unit: days for dates, minutes for times.
"""
import json
from pathlib import Path

_CONFIG_PATH = Path(__file__).parent / "vectorization_config.json"

with open(_CONFIG_PATH, encoding="utf-8") as f:
    VECTORIZATION_CONFIG = json.load(f)

FEATURE_PREFIXES = list(VECTORIZATION_CONFIG["feature_prefixes"]["prefixes"])
FEATURE_PREFIX_DELIM: str = VECTORIZATION_CONFIG["feature_prefixes"]["delim"]
TEMPORAL_FIELD_PAIRS = [tuple(pair) for pair in VECTORIZATION_CONFIG["temporal_field_pairs"]]
DATE_ENCODING = VECTORIZATION_CONFIG["spiral_encodings"]["date"]
TIME_ENCODING = VECTORIZATION_CONFIG["spiral_encodings"]["time"]

for _name, _enc in VECTORIZATION_CONFIG["spiral_encodings"].items():
    if len(_enc["components"]) != len(_enc["weights"]):
        raise ValueError(
            f"{_CONFIG_PATH.name}: '{_name}' has {len(_enc['components'])} components "
            f"but {len(_enc['weights'])} weights"
        )
