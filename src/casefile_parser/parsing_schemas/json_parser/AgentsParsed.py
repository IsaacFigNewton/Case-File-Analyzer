"""
Schemas for the people and organizations involved in an incident.

  - PersonParsed: name, gender, estimated age range, height, build, race,
    ethnicity and clothing. Gender is reduced to "F", "M" or "X", and build
    and race are normalized against their taxonomies, when raw input is
    available.
  - GroupOfPeopleParsed: an unnamed group (e.g. 'residents') and any named
    members.
  - OrganizationParsed: a named organization and its type, normalized
    against the GANG taxonomy.
  - Agent: a union of the three, used for victims.
"""
from typing import Optional, Union

from .types import Stringlike, Listlike
from .EntityParsed import EntityParsed
from .ObjectParsed import ClothingParsed
import re
from dateutil import parser
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd

from ..serializers.config import TAXONOMIC_SERIALIZERS


class PersonParsed(EntityParsed):
    """Represents a person involved in an event."""

    """Name of person or null."""
    name: Optional[Stringlike] = None
    """'male','female','non-binary', or null."""
    gender: Optional[Stringlike] = None
    @field_validator('gender', mode='after')
    def serialize_gender(cls, v, info: ValidationInfo):
        if hasattr(info, 'data') and 'raw' in info.data:
            gender = info.data['raw'].lower().strip(" ")
            if "F" in gender:
                return "F"
            elif "M" in gender:
                return "M"
            else:
                return "X"
        return v

    """Minimum estimated age."""
    age_years_lower_bound: Optional[int] = None
    """Maximum estimated age."""
    age_years_upper_bound: Optional[int] = None
    """Height as [feet, inches] list, e.g. [5, 11], or null."""
    height_feet_inches: Optional[Listlike[int]] = None
    """Body build (e.g. 'slim','muscular'), or null."""
    build:  Optional[Stringlike] = None
    @field_validator('build', mode='after')
    def serialize_build(cls, v, info: ValidationInfo):
        if v is None and hasattr(info, 'data') and 'raw' in info.data:
            return TAXONOMIC_SERIALIZERS["BUILD"](info.data['raw'])
        return v
    
    race: Optional[Stringlike] = None
    """'caucasian', 'african-american', 'phillippino', etc. or null."""
    @field_validator('race', mode='after')
    def serialize_race(cls, v, info: ValidationInfo):
        if v is None and hasattr(info, 'data') and 'raw' in info.data:
            return TAXONOMIC_SERIALIZERS["RACE"](info.data['raw'])
        return v
    
    is_hispanic: Optional[bool] = None
    """Same as 'Ethnicity' NIBRS data entity."""
    age_years_lower_bound: Optional[int] = None
    """Minimum estimated age."""
    age_years_upper_bound: Optional[int] = None
    """Maximum estimated age."""
    clothing_overwear: Optional[ClothingParsed] = None
    """Hoodie, vest, dress, etc. description or null."""
    clothing_shirt: Optional[ClothingParsed] = None
    """Shirt description or null."""
    clothing_pants: Optional[ClothingParsed] = None
    """Pants description or null."""
    clothing_shoes: Optional[ClothingParsed] = None
    """Shoes description or null."""
    clothing_accessories: Optional[Listlike[ClothingParsed]] = None
    """List of accessories (e.g. ['mask','sunglasses'])."""


class GroupOfPeopleParsed(EntityParsed):
    group_type: Optional[Stringlike] = None
    """Group type (e.g. 'activists', 'residents') excluding named organizations."""
    group_members: Optional[Listlike[PersonParsed]] = None
    """Any named members of the group"""


# WARNING: will want to expand to other activities, since it's used to cluster criminal and noncriminal organization types
class OrganizationParsed(EntityParsed):
    """Org type (e.g. 'store', 'business')."""
    org_type: Optional[Stringlike] = None
    @field_validator('org_type', mode='after')
    def serialize_org_type(cls, v, info: ValidationInfo):
        if v is None and hasattr(info, 'data') and 'raw' in info.data:
            return TAXONOMIC_SERIALIZERS["GANG"](info.data['raw'])
        return v

    
Agent = Union[PersonParsed, GroupOfPeopleParsed, OrganizationParsed]