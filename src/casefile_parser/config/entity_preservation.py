"""
Loads entity_preservation.json, the word lists EntityPreserver uses.

  - PRESERVE_COMPOUNDS: terms always kept whole (all categories combined).
  - SAFE_DECOMPOSITION_PATTERNS: regexes for multi-word terms that may be
    split up.
  - IGNORED_LEADING_WORDS: lowercase words that don't count as proper nouns
    when they start a term capitalized.
"""
from ._loader import load_json

ENTITY_PRESERVATION_CONFIG = load_json("entity_preservation.json")

PRESERVE_COMPOUNDS = frozenset(
    term
    for terms in ENTITY_PRESERVATION_CONFIG["preserve_compounds"].values()
    if isinstance(terms, list)
    for term in terms
)
SAFE_DECOMPOSITION_PATTERNS = list(ENTITY_PRESERVATION_CONFIG["safe_decomposition_patterns"])
IGNORED_LEADING_WORDS = frozenset(w.lower() for w in ENTITY_PRESERVATION_CONFIG["ignored_leading_words"])
