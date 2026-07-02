from typing import Optional
from pydantic import BaseModel, field_validator, ValidationInfo
import pandas as pd
from pathlib import Path

from .types import Stringlike
from ..serializers.config import TAXONOMIC_SERIALIZERS, has_data


class MotiveParsed(BaseModel):
    hate_crime: Optional[bool] = None
    hate_crime_motive: Optional[Stringlike] = None
    @field_validator('hate_crime_motive', mode='after')
    def serialize_hate_crime_motive(cls, v, info: ValidationInfo):
        if has_data(info):
            return TAXONOMIC_SERIALIZERS["MOTIVE"](info.data['raw'])
        return v
    
    organized_crime: Optional[bool] = None
    instrumental_crime: Optional[bool] = None
    crime_of_passion: Optional[bool] = None
    crime_of_necessity: Optional[bool] = None