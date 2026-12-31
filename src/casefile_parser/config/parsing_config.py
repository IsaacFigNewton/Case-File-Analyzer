"""
Loads parsing_config.json, the lookup tables used when parsing case files.

  - EMBEDDING_MODEL_NAME: the SentenceTransformer model used to embed text.
  - VAGUE_TIMES: (hour, minute) for time words such as "morning", ordered
    longest word first so that "midnight" is matched before "night".
  - STREET_SUFFIXES: lowercase street suffixes ("st", "avenue", ...), used
    to parse street names and to recognize street addresses.
"""
from ._loader import load_json

PARSING_CONFIG = load_json("parsing_config.json")

EMBEDDING_MODEL_NAME: str = PARSING_CONFIG["embedding_model"]

VAGUE_TIMES = {
    word: tuple(time)
    for word, time in sorted(PARSING_CONFIG["vague_times"].items(), key=lambda item: -len(item[0]))
    if isinstance(time, list)
}

STREET_SUFFIXES = frozenset(suffix.lower() for suffix in PARSING_CONFIG["street_suffixes"])
