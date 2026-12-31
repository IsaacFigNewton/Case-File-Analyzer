"""
MotiveMapper: converts a MotiveParsed into a MotiveVectorized.

The motive flags become a Series and the hate-crime motive is encoded with
the MOTIVE taxonomy vectorizer. A missing input maps to an empty instance.
"""
from typing import Optional
from pydantic import BaseModel, field_validator, ValidationInfo
import pandas as pd

from .helpers.IMapper import IMapper
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from ..parsing_schemas.json_parser.MotiveParsed import MotiveParsed
from ..vectorization_schemas.MotiveVectorized import MotiveVectorized

class MotiveMapper(IMapper):
    """ Schema mapping for suspect motive information in criminal case files to vectorized format. """

    
    @staticmethod
    def __call__(parsed_obj: Optional[MotiveParsed]):
        if parsed_obj is None:
            return MotiveVectorized(
                entity_type=pd.Series(),
                hate_crime_motive=None
            )
        
        return MotiveVectorized(
            entity_type=pd.Series({
                "hate_crime": parsed_obj.hate_crime,
                "organized_crime": parsed_obj.organized_crime,
                "instrumental_crime": parsed_obj.instrumental_crime,
                "crime_of_passion": parsed_obj.crime_of_passion,
                "crime_of_necessity": parsed_obj.crime_of_necessity
            }),
            hate_crime_motive=TAXONOMIC_VECTORIZERS["MOTIVE"](str(parsed_obj.hate_crime_motive))
        )