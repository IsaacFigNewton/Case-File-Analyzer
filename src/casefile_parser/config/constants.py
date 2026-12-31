"""
Package-wide constants shared across parsing and analysis.

  - DEFAULT_EMBEDDING_MODEL: an EmbeddingModel (fastembed/ONNX) for the
    model named by parsing_config.json's "embedding_model" (default
    'all-MiniLM-L6-v2'), used to embed free text, e.g. to match strings
    against taxonomy entries. Nothing is loaded until its first encode().
  - DEFAULT_PREFIXES: the PrefixTree of feature-column prefixes (offense,
    dates_start, victim_person, ...) from vectorization_config.json that
    PrefixTreeSeqClassifier uses by default to group vectorized columns into
    categories.
"""
from ..utils.EmbeddingModel import EmbeddingModel
from ..utils.PrefixTree import PrefixTree
from .parsing_config import EMBEDDING_MODEL_NAME
from .vectorization_config import FEATURE_PREFIXES, FEATURE_PREFIX_DELIM

DEFAULT_EMBEDDING_MODEL = EmbeddingModel(EMBEDDING_MODEL_NAME)

DEFAULT_PREFIXES = PrefixTree(prefixes=FEATURE_PREFIXES, delim=FEATURE_PREFIX_DELIM)
