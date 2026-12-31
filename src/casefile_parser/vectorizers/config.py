"""
Prebuilt taxonomy vectorizers used by the vectorization schemas.

TAXONOMIC_VECTORIZERS maps a taxonomy name to a ready-made vectorizer: a
CategoricalVectorizer for each taxonomy in taxonomy_config, plus
MultiCategoricalVectorizers over the OBJECT taxonomy for all objects
("OBJECT"), clothing ("CLOTHING") and weapons and tools ("WEAPON_TOOL").
has_data() is a helper for pydantic validators.
"""
from typing import Dict
from pydantic import ValidationInfo
from ..config.taxonomy_config import (
    TAXONOMIES,
    taxonomy_class_cols,
    clothing_branch_filter,
    weapon_branch_filter
)

from .CategoricalVectorizer import CategoricalVectorizer
from .MultiCategoricalVectorizer import MultiCategoricalVectorizer

def has_data(info: ValidationInfo) -> bool:
    """Check if validation info has raw data available."""
    return hasattr(info, 'data') and 'raw' in info.data

# create categorical vectorizers for the taxonomies
vectorizer_type = Dict[str, CategoricalVectorizer|MultiCategoricalVectorizer]
TAXONOMIC_VECTORIZERS: vectorizer_type = {
    filename: CategoricalVectorizer(
        taxonomy_df=TAXONOMIES[filename],
        class_col=class_col,
    )
    for filename, class_col in taxonomy_class_cols.items()
}
TAXONOMIC_VECTORIZERS["OBJECT"] = MultiCategoricalVectorizer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    alt_class_lst_col="Path"
)
TAXONOMIC_VECTORIZERS["CLOTHING"] = MultiCategoricalVectorizer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    filter=clothing_branch_filter,
    alt_class_lst_col="Path",
)
TAXONOMIC_VECTORIZERS["WEAPON_TOOL"] = MultiCategoricalVectorizer(
    taxonomy_df=TAXONOMIES["OBJECT"],
    class_col="Leaf",
    filter=weapon_branch_filter,
    alt_class_lst_col="Path",
)