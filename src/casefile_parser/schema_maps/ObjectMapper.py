"""
Mappers that convert parsed objects into vectorized objects.

IObjectMapper provides shared encoders: color names to RGB (via CSS3 color
names) and style to a one-hot vector over STYLE_CATEGORIES. ObjectMapper,
WeaponToolMapper, ClothingMapper, DamagedObjectMapper and StolenObjectMapper
each encode the object's type with the matching taxonomy vectorizer, along
with its color and, where relevant, its damage and value. A missing input maps
to an empty vectorized instance.
"""
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd
import numpy as np
import webcolors

from ..parsing_schemas.json_parser.types.Stringlike import Stringlike
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from ..parsing_schemas.json_parser.ObjectParsed import (
    ObjectParsed, WeaponToolParsed, ClothingParsed,
    DamagedObjectParsed, StolenObjectParsed
)

from ..vectorization_schemas.ObjectVectorized import (
    ObjectVectorized, ValuedObjectVectorized, DamagedObjectVectorized
)


# Basic color name to RGB mapping
# This is a simple implementation - could be expanded with webcolors library
COLOR_MAP = {
    'red': (255, 0, 0),
    'blue': (0, 0, 255),
    'green': (0, 255, 0),
    'black': (0, 0, 0),
    'white': (255, 255, 255),
    'silver': (192, 192, 192),
    'gray': (128, 128, 128),
    'grey': (128, 128, 128),
    'yellow': (255, 255, 0),
    'orange': (255, 165, 0),
    'brown': (139, 69, 19),
    'purple': (128, 0, 128),
    'pink': (255, 192, 203),
    'gold': (255, 215, 0),
    'tan': (210, 180, 140),
    'beige': (245, 245, 220),
    'navy': (0, 0, 128),
    'maroon': (128, 0, 0),
    'olive': (128, 128, 0),
    'teal': (0, 128, 128),
}
# Common style categories for one-hot encoding
STYLE_CATEGORIES = ['camo', 'plaid', 'solid', 'striped', 'patterned', 'plain']


class IObjectMapper:
    """Represents an object involved in an event."""

    @staticmethod
    def encode_color(color: Optional[Stringlike]) -> Optional[pd.Series]:
        """Encode color name to RGB values.
        Args:
            color: Color name string (e.g., 'red', 'blue', 'black')
        Returns:
            pd.Series with RGB values (0-255 range) or None if color is None/empty
            Series has index ['color_r', 'color_g', 'color_b']
        """
        try:
            rgb = webcolors.name_to_rgb(
                name=str(color).lower(),
                spec="css3"
            )
            rgb = (rgb.red, rgb.green, rgb.blue)
        except Exception as e:
            rgb = (None, None, None)
        return pd.Series({
            "color.red": rgb[0],
            "color.green": rgb[1],
            "color.blue": rgb[2]
        })

    @staticmethod
    def encode_style(style: Optional[str]) -> Optional[pd.Series]:
        """Encode style using one-hot encoding.
        Args:
            style: Style description (e.g., 'camo', 'plaid', 'solid')
        Returns:
            pd.Series with one-hot encoded values or None if style is None/empty
        """
        if not style or (isinstance(style, str) and not style.strip()):
            return None
        style_lower = style.lower().strip()
        # Create one-hot encoding
        values = [1.0 if cat == style_lower else 0.0 for cat in STYLE_CATEGORIES]
        return pd.Series(values, index=[f'style_{cat}' for cat in STYLE_CATEGORIES], dtype=np.float64)


class ObjectMapper(IObjectMapper):
    """Represents a generic object involved in an event."""

    @staticmethod
    def __call__(obj_parsed: Optional[ObjectParsed]) -> ObjectVectorized:
        """Map ObjectParsed instance to ObjectVectorized instance.
        Args:
            obj_parsed: ObjectParsed instance with parsed object data
        Returns:
            ObjectVectorized instance with vectorized object data
        """
        if obj_parsed is None:
            return ObjectVectorized(entity_type=pd.Series())
        # Return ObjectVectorized instance
        return ObjectVectorized(
            # Vectorize obj_type using TAXONOMIC_VECTORIZERS["OBJECT"]
            entity_type=TAXONOMIC_VECTORIZERS["OBJECT"](obj_parsed.obj_type),
            # Encode color using IObjectMapper.encode_color()
            color=IObjectMapper.encode_color(obj_parsed.color)
        )


class WeaponToolMapper(IObjectMapper):
    """Represents a weapon or tool involved in an event."""

    @staticmethod
    def __call__(obj_parsed: Optional[WeaponToolParsed]) -> ObjectVectorized:
        """Map ObjectParsed instance to ObjectVectorized instance.
        Args:
            obj_parsed: ObjectParsed instance with parsed object data
        Returns:
            ObjectVectorized instance with vectorized object data
        """
        if obj_parsed is None:
            return ObjectVectorized(entity_type=pd.Series())
        # Return ObjectVectorized instance
        return ObjectVectorized(
            # Vectorize obj_type using TAXONOMIC_VECTORIZERS["OBJECT"]
            entity_type=TAXONOMIC_VECTORIZERS["WEAPON_TOOL"](obj_parsed.weapon_tool_type),
            # Encode color using IObjectMapper.encode_color()
            color=IObjectMapper.encode_color(obj_parsed.color)
        )


class ClothingMapper(IObjectMapper):
    """Represents an article of clothing involved in an event."""

    @staticmethod
    def __call__(obj_parsed: Optional[ClothingParsed]) -> ObjectVectorized:
        """Map ObjectParsed instance to ObjectVectorized instance.
        Args:
            obj_parsed: ObjectParsed instance with parsed object data
        Returns:
            ObjectVectorized instance with vectorized object data
        """
        if obj_parsed is None:
            return ObjectVectorized(entity_type=pd.Series())
        # Return ObjectVectorized instance
        return ObjectVectorized(
            # Vectorize obj_type using TAXONOMIC_VECTORIZERS["OBJECT"]
            entity_type=TAXONOMIC_VECTORIZERS["CLOTHING"](obj_parsed.clothing_type),
            # Encode color using IObjectMapper.encode_color()
            color=IObjectMapper.encode_color(obj_parsed.color)
        )


class DamagedObjectMapper(IObjectMapper):
    """Represents a damaged object involved in an event."""

    @staticmethod
    def __call__(obj_parsed: Optional[DamagedObjectParsed]) -> DamagedObjectVectorized:
        """Map DamagedObjectParsed instance to DamagedObjectVectorized instance.
        Args:
            obj_parsed: DamagedObjectParsed instance with parsed object data
        Returns:
            DamagedObjectVectorized instance with vectorized object data
        """
        if obj_parsed is None:
            return DamagedObjectVectorized(entity_type=pd.Series())
        # Return ObjectVectorized instance
        return DamagedObjectVectorized(
            # Vectorize obj_type using TAXONOMIC_VECTORIZERS["OBJECT"]
            entity_type=TAXONOMIC_VECTORIZERS["OBJECT"](obj_parsed.obj_type),
            # Encode color using IObjectMapper.encode_color()
            color=IObjectMapper.encode_color(obj_parsed.color),
            # Add damage_type vectorization using encode_damage_type()
            damage_type = TAXONOMIC_VECTORIZERS["DAMAGE"](str(obj_parsed.damage_type)),
            # Add damage_level vectorization using encode_damage_level()
            # DamagedObjectVectorized expects Optional[int] for damage_level
            damage_level = obj_parsed.damage_level,
            # Add value vectorization using encode_value()
            # DamagedObjectVectorized expects Optional[float] for value
            value = obj_parsed.value
        )


class StolenObjectMapper(IObjectMapper):
    """Represents a stolen object involved in an event."""

    @staticmethod
    def __call__(obj_parsed: Optional[StolenObjectParsed]) -> ValuedObjectVectorized:
        """Map StolenObjectParsed instance to ValuedObjectVectorized instance.
        Args:
            obj_parsed: StolenObjectParsed instance with parsed stolen object data
        Returns:
            ValuedObjectVectorized instance with vectorized stolen object data
        """
        if obj_parsed is None:
            return ValuedObjectVectorized(entity_type=pd.Series())
        # Return ObjectVectorized instance
        return ValuedObjectVectorized(
            # Vectorize obj_type using TAXONOMIC_VECTORIZERS["OBJECT"]
            entity_type=TAXONOMIC_VECTORIZERS["OBJECT"](obj_parsed.obj_type),
            # Encode color using IObjectMapper.encode_color()
            color=IObjectMapper.encode_color(obj_parsed.color),
            # Add value vectorization using encode_value()
            # DamagedObjectVectorized expects Optional[float] for value
            value = obj_parsed.value
        )