"""
Schemas for physical objects involved in an incident.

IObjectParsed (type, color, style) and IObjectInfoParsed (manufacturer,
model, serial number) are the shared building blocks. The concrete schemas
are ObjectParsed (generic objects), WeaponToolParsed, ClothingParsed,
DamagedObjectParsed (damage type, level and value) and StolenObjectParsed
(value). When raw input is available, an object's type is normalized against
the matching taxonomy (OBJECT, WEAPON_TOOL, CLOTHING or DAMAGE).
"""
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd
import ast
from pathlib import Path

from .types import Stringlike
from .EntityParsed import EntityParsed

from ..serializers.config import TAXONOMIC_SERIALIZERS, has_data


class IObjectParsed(EntityParsed):
    """Represents an object involved in an event."""

    """Type (e.g. 'hoodie', 'revolver', 'ball-peen', 'sedan')."""
    obj_subtype: Optional[Stringlike]

    """Color (e.g. 'blue', null, null, 'silver')."""
    color: Optional[Stringlike] = None

    """Color (e.g. 'camo', null, null, null)."""
    style: Optional[Stringlike] = None


class IObjectInfoParsed(EntityParsed):
    """Represents details/properties of an object involved in an event."""

    """Manufacturer (e.g. 'Patagonia', 'Smith & Wesson', 'Kennedy', 'Honda')."""
    manufacturer: Optional[Stringlike] = None

    """Model name or number (e.g. 'Blue Forest', '56', None, 'Accord')."""
    model: Optional[Stringlike] = None

    """Type (e.g. null, null, null, '4JFR6NQ')."""
    serial_number: Optional[Stringlike] = None


class ObjectParsed(IObjectParsed, IObjectInfoParsed):
    """Represents a generic object involved in an event."""
    """Type (e.g. 'overwear', 'gun', 'hammer', 'car')."""
    obj_type: Stringlike
    @field_validator('obj_type', mode='after')
    def serialize_obj_type(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["OBJECT"](info.data['raw'])
        return v


class WeaponToolParsed(IObjectParsed, IObjectInfoParsed):
    """Represents a weapon or tool involved in an event."""
    """Type (e.g. 'gun', 'hammer', 'car')."""
    weapon_tool_type: Stringlike
    @field_validator('weapon_tool_type', mode='after')
    def serialize_weapon_tool_type(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["WEAPON_TOOL"](info.data['raw'])
        return v

    """Manufacturer (e.g. 'Patagonia', 'Smith & Wesson', 'Kennedy', 'Honda')."""
    manufacturer: Optional[Stringlike] = None

    """Model name or number (e.g. 'Blue Forest', '56', None, 'Accord')."""
    model: Optional[Stringlike] = None

    """Type (e.g. null, null, null, '4JFR6NQ')."""
    serial_number: Optional[Stringlike] = None


class ClothingParsed(IObjectParsed):
    """Represents an article of clothing involved in an event."""
    """Type (e.g. 'overwear', 'formal dress shirt', etc)."""
    clothing_type: Stringlike
    @field_validator('clothing_type', mode='after')
    def serialize_clothing_type(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["CLOTHING"](info.data['raw'])
        return v


class DamagedObjectParsed(ObjectParsed):
    """Represents an object involved in an event."""
    """Integer indicating type of damage to the object. (e.g. 'burnt', 'smashed', etc.)"""
    damage_type: Optional[Stringlike] = None
    @field_validator('obj_type', mode='after')
    def serialize_damage_type(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["DAMAGE"](info.data['raw'])
        return v

    """Integer indicating severity of damage to the object. (e.g. 'low'=>1, 'medium'=>2, 'high'=>3)"""
    damage_level: Optional[int] = None

    """Floating point number indicating value of damaged/stolen objects in local currency (e.g. 85.50)."""
    value: Optional[float] = None


class StolenObjectParsed(ObjectParsed):
    """Represents an object involved in an event."""
    """Floating point number indicating value of damaged/stolen objects in local currency (e.g. 85.50)."""
    value: Optional[float] = None
