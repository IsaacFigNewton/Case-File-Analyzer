"""
Vectorized schemas for physical objects.

ObjectVectorized holds the encoded object type and its color as RGB.
ValuedObjectVectorized adds a monetary value (used for stolen objects), and
DamagedObjectVectorized adds the encoded damage type and damage level.
"""
from typing import Optional
from pydantic import BaseModel
import pandas as pd

from .EntityVectorized import EntityVectorized

class ObjectVectorized(EntityVectorized):
    # obj_subtype: Optional[str]
    color: Optional[pd.Series] = None
    # style: Optional[str] = None

class ValuedObjectVectorized(ObjectVectorized):
    value: Optional[float] = None

class DamagedObjectVectorized(ValuedObjectVectorized):
    damage_type: Optional[pd.Series] = None
    damage_level: Optional[int] = None