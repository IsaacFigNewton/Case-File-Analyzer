"""
Lookup tables and prebuilt serializers used by the parsing schemas.

  - VAGUE_TIMES: approximate (hour, minute) for words like "morning" or
    "midnight".
  - STREET_SUFFIXES: street suffixes recognized when parsing addresses.
  - TAXONOMIC_SERIALIZERS: a CategoricalSerializer for each taxonomy, plus
    OBJECT, CLOTHING and WEAPON_TOOL serializers over the OBJECT taxonomy.
    These are built (and the taxonomy classes embedded) at import time.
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

# Mapping of vague times to approximate hours
VAGUE_TIMES = {
    "morning": (9, 0),
    "afternoon": (15, 0),
    "evening": (19, 0),
    "night": (21, 0),
    "noon": (12, 0),
    "midnight": (0, 0),
}

# Mapping of common street suffixes to their normalized form
STREET_SUFFIXES = {
    'ave',
    'avenue',
    'blvd',
    'boulevard',
    'cir',
    'circle',
    'court',
    'ct',
    'dr',
    'drive',
    'lane',
    'ln',
    'pl',
    'place',
    'rd',
    'road',
    'st',
    'street',
    'way'
  }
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