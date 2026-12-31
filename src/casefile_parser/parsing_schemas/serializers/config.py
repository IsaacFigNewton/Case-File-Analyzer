"""
Lookup tables and prebuilt serializers used by the parsing schemas.

  - VAGUE_TIMES: approximate (hour, minute) for words like "morning" or
    "midnight", longest word first (from config/parsing_config.json).
  - STREET_SUFFIXES: street suffixes recognized when parsing addresses
    (from config/parsing_config.json).
  - TAXONOMIC_SERIALIZERS: a CategoricalSerializer for each taxonomy, plus
    OBJECT, CLOTHING and WEAPON_TOOL serializers over the OBJECT taxonomy.
    These are built at import time; each embeds its taxonomy classes on
    first use.
  - has_data(): a helper for pydantic validators.
"""
from pydantic import ValidationInfo
from ...config.constants import DEFAULT_EMBEDDING_MODEL
from ...config.taxonomy_config import (
    TAXONOMIES,
    taxonomy_class_cols,
    clothing_branch_filter,
    weapon_branch_filter
)

from ...parsing_schemas.serializers.CategoricalSerializer import CategoricalSerializer

# VAGUE_TIMES and STREET_SUFFIXES come from config/parsing_config.json
from ...config.parsing_config import VAGUE_TIMES, STREET_SUFFIXES

def has_data(info: ValidationInfo) -> bool:
    """Check if validation info has raw data available."""
    return hasattr(info, 'data') and 'raw' in info.data

# create categorical serializers for the taxonomies
TAXONOMIC_SERIALIZERS = {
    filename: CategoricalSerializer(
        taxonomy_df=TAXONOMIES[filename],
        class_col=class_col,
        embedding_model=DEFAULT_EMBEDDING_MODEL,
    )
    for filename, class_col in taxonomy_class_cols.items()
}
TAXONOMIC_SERIALIZERS["OBJECT"] = CategoricalSerializer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    embedding_model=DEFAULT_EMBEDDING_MODEL,
)
TAXONOMIC_SERIALIZERS["CLOTHING"] = CategoricalSerializer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    embedding_model=DEFAULT_EMBEDDING_MODEL,
    filter=clothing_branch_filter
)
TAXONOMIC_SERIALIZERS["WEAPON_TOOL"] = CategoricalSerializer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    embedding_model=DEFAULT_EMBEDDING_MODEL,
    filter=weapon_branch_filter
)