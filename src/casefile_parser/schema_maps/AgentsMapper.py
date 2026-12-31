"""
Mappers that convert parsed people, groups and organizations into their
vectorized forms.

  - PersonMapper: encodes gender as male/female/other indicators, height as
    feet, build and race with their taxonomy vectorizers, and each item of
    clothing with ClothingMapper.
  - GroupOfPeopleMapper and OrganizationMapper: encode the group or
    organization type with the GANG taxonomy vectorizer.

A missing input maps to an empty vectorized instance.
"""
from typing import Optional, Union, List
import numpy as np
import pandas as pd
from pydantic import field_validator, ValidationInfo

from .helpers.IMapper import IMapper
from ..vectorizers.config import TAXONOMIC_VECTORIZERS
from .ObjectMapper import ClothingMapper
from ..parsing_schemas.json_parser.AgentsParsed import *
from ..vectorization_schemas.AgentsVectorized import *

clothing_mapper = ClothingMapper()

class PersonMapper(IMapper):
    @staticmethod
    def __call__(obj_parsed: Optional[PersonParsed]) -> PersonVectorized:
        if obj_parsed is None:
            return PersonVectorized()

        # cast accessories to iterable type
        accessories = list()
        if obj_parsed.clothing_accessories is not None:
            accessories = Listlike.validate(obj_parsed.clothing_accessories)
        
        gender = {
            "male": np.nan,
            "female": np.nan,
            "other": np.nan,
        }
        if obj_parsed.gender is not None:
            g = str(obj_parsed.gender)
            gender = {
                "male": 1 if g.startswith("m") else 0,
                "female": 1 if g.startswith("f") else 0,
                "other": 1 if not g.startswith("m") and not g.startswith("f") else 0,
            }
        gender = pd.Series(gender)

        # cast height to iterable type
        height = list()
        height_feet_inches = None
        if obj_parsed.height_feet_inches is not None:
            height = Listlike.validate(obj_parsed.height_feet_inches)
            if len(height) != 2:
                raise ValueError(f"obj_parsed.height_feet_inches was wrong length: {height}")
            height_feet_inches = height[0] + height[1]/12.0

        return PersonVectorized(
            gender=gender,
            age_years_lower_bound=obj_parsed.age_years_lower_bound,
            age_years_upper_bound=obj_parsed.age_years_upper_bound,
            height_feet_inches=height_feet_inches,
            build=TAXONOMIC_VECTORIZERS["BUILD"](str(obj_parsed.build)),
            race=TAXONOMIC_VECTORIZERS["RACE"](str(obj_parsed.race)),
            is_hispanic=obj_parsed.is_hispanic,
            clothing_overwear=clothing_mapper(obj_parsed.clothing_overwear),
            clothing_shirt=clothing_mapper(obj_parsed.clothing_shirt),
            clothing_pants=clothing_mapper(obj_parsed.clothing_pants),
            clothing_shoes=clothing_mapper(obj_parsed.clothing_shoes),
            clothing_accessories=[clothing_mapper(a) for a in accessories]
        )


class GroupOfPeopleMapper(IMapper):
    @staticmethod
    def __call__(obj_parsed: Optional[GroupOfPeopleParsed]) -> GroupOfPeopleVectorized:
        if obj_parsed is None:
            return GroupOfPeopleVectorized(
                entity_type=pd.Series()
            )
        return GroupOfPeopleVectorized(
            entity_type=TAXONOMIC_VECTORIZERS["GANG"](str(obj_parsed.group_type)),
            group_members=None
        )

# WARNING: will want to expand to other activities, since it's used to cluster criminal and noncriminal organization types
#   currently just uses GANG.tsv taxonomy
class OrganizationMapper(IMapper):
    @staticmethod
    def __call__(obj_parsed: Optional[OrganizationParsed]) -> EntityVectorized:
        if obj_parsed is None:
            return EntityVectorized(
                entity_type=pd.Series()
            )
        return EntityVectorized(
            entity_type=TAXONOMIC_VECTORIZERS["GANG"](str(obj_parsed.org_type))
        )