"""
DrugVectorized: the numeric form of a substance: its encoded drug type and
its quantity in grams.

from_series() rebuilds an instance from a row of the flattened DataFrame by
collecting the columns that share a drug prefix.
"""
from typing import Optional
from pydantic import BaseModel
import pandas as pd

from .EntityVectorized import EntityVectorized


class DrugVectorized(EntityVectorized):
    quantity_in_grams: Optional[float] = None

    @classmethod
    def from_series(cls, row: pd.Series, prefix: str = 'drug', quantity_field: Optional[str] = None) -> Optional['DrugVectorized']:
        """
        Create DrugVectorized instance from a vectorized DataFrame row.

        Args:
            row: A pandas Series from a vectorized DataFrame
            prefix: Prefix for drug_type columns (default: 'drug')
            quantity_field: Name of the quantity field (e.g., 'total_drug_quantity')

        Returns:
            DrugVectorized instance or None if no drug_type columns found
        """
        # Extract drug_type columns (multi-hot encoded)
        drug_type_cols = [col for col in row.index if col.startswith(f'{prefix}_')]

        if not drug_type_cols:
            return None

        entity_type_series = row[drug_type_cols]

        # Extract quantity if field name provided
        quantity = row.get(quantity_field) if quantity_field else None

        return cls(
            entity_type=entity_type_series,
            quantity_in_grams=quantity
        )