"""
DrugMapper: converts a DrugParsed into a DrugVectorized by encoding the drug
type with the DRUG taxonomy vectorizer. Quantity is not converted yet.
"""
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd

from .helpers.IMapper import IMapper
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from ..parsing_schemas.json_parser.DrugParsed import DrugParsed
from ..vectorization_schemas.DrugVectorized import DrugVectorized


class DrugMapper(IMapper):
    """Represents a substance involved in an event."""
    @staticmethod
    def __call__(parsed_obj: DrugParsed) -> DrugVectorized:
        return DrugVectorized(
            entity_type=TAXONOMIC_VECTORIZERS["DRUG"](parsed_obj.drug_type),
            quantity_in_grams=None
        )