"""
DrugParsed: schema for a substance involved in an incident, with its type
and quantity.

When raw input is available, missing values are filled by matching it
against the DRUG and MEASUREMENT taxonomies.
"""
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd
from pathlib import Path

from .types import Stringlike
from .EntityParsed import EntityParsed

from ..serializers.config import TAXONOMIC_SERIALIZERS

def has_data(info: ValidationInfo) -> bool:
    """Check if validation info has raw data available."""
    return hasattr(info, 'data') and 'raw' in info.data


class DrugParsed(EntityParsed):
    """Represents a substance involved in an event."""

    """Type (e.g. 'hash', 'cocaine', etc.)."""
    drug_type: Stringlike
    @field_validator('drug_type', mode='after')
    def serialize_drug_type(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["DRUG"](info.data['raw'])
        return v

    """Color (e.g. '5g', '40ml', '20kg')."""
    quantity: Optional[Stringlike] = None
    @field_validator('quantity', mode='after')
    def serialize_quantity(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["MEASUREMENT"](info.data['raw'])
        return v