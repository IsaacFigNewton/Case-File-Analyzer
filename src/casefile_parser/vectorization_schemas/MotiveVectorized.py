"""
MotiveVectorized: the numeric form of a suspect's motives.

entity_type holds the motive flags (hate crime, organized, instrumental,
passion, necessity) and hate_crime_motive holds the encoded MOTIVE taxonomy
class.
"""
from typing import Optional
from pydantic import BaseModel, ConfigDict
import pandas as pd

from .EntityVectorized import EntityVectorized

class MotiveVectorized(EntityVectorized):
    # Set the configuration to allow arbitrary types
    model_config = ConfigDict(arbitrary_types_allowed=True)
    hate_crime_motive: Optional[pd.Series] = None