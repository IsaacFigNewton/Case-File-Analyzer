"""
Vectorized schemas for people and groups, the numeric counterparts of
PersonParsed and GroupOfPeopleParsed.

PersonVectorized holds gender, build and race as encoded Series, the age
range, height in feet as a single number, ethnicity, and vectorized clothing.
GroupOfPeopleVectorized holds the group type and its members.
Organizations are represented by EntityVectorized.
"""
from typing import Optional, List
from pydantic import BaseModel, ConfigDict
import pandas as pd

from .EntityVectorized import EntityVectorized
from .ObjectVectorized import ObjectVectorized


class PersonVectorized(BaseModel):
    # Set the configuration to allow arbitrary types
    model_config = ConfigDict(arbitrary_types_allowed=True)

    gender: Optional[pd.Series] = None
    age_years_lower_bound: Optional[int] = None
    age_years_upper_bound: Optional[int] = None
    height_feet_inches: Optional[float] = None
    build: Optional[pd.Series] = None
    race: Optional[pd.Series] = None
    is_hispanic: Optional[bool] = None
    clothing_overwear: Optional[ObjectVectorized] = None
    clothing_shirt: Optional[ObjectVectorized] = None
    clothing_pants: Optional[ObjectVectorized] = None
    clothing_shoes: Optional[ObjectVectorized] = None
    clothing_accessories: Optional[List[ObjectVectorized]] = None


class GroupOfPeopleVectorized(EntityVectorized):
    group_members: Optional[List[PersonVectorized]] = None