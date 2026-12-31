"""
CaseFileVectorized: the numeric form of a whole case file, produced from a
CaseFileParsed by CaseFileMapper.

Categorical fields are encoded Series (offense types, location, use of
force, physical harm), dates and times are spiral-encoded Series, victims and
suspects are split into people, groups and organizations with their counts,
and objects, drugs and motives use their own vectorized schemas.
VectorizationPipeline flattens this into one row of features per case.
"""
from typing import Optional, List
from pydantic import BaseModel, ConfigDict
import pandas as pd

from .EntityVectorized import EntityVectorized
from .AgentsVectorized import PersonVectorized, GroupOfPeopleVectorized
from .ObjectVectorized import ObjectVectorized, ValuedObjectVectorized, DamagedObjectVectorized
from .DrugVectorized import DrugVectorized
from .MotiveVectorized import MotiveVectorized


class CaseFileVectorized(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    crime_against: Optional[pd.Series] = None
    offense_types: Optional[pd.Series] = None

    dates_start: Optional[pd.Series] = None
    dates_end: Optional[pd.Series] = None
    times_start: Optional[pd.Series] = None
    times_end: Optional[pd.Series] = None

    location_city: Optional[str] = None
    location_landmark: Optional[pd.Series] = None
    location_environment: Optional[pd.Series] = None

    victim_person_count: Optional[int] = None
    victim_group_count: Optional[int] = None
    victim_organization_count: Optional[int] = None
    victim_persons: Optional[List[PersonVectorized]] = None
    victim_groups: Optional[List[GroupOfPeopleVectorized]] = None
    victim_organizations: Optional[List[EntityVectorized]] = None

    suspect_person_count: Optional[int] = None
    suspect_organization_count: Optional[int] = None
    suspect_persons: Optional[List[PersonVectorized]] = None
    suspect_organizations: Optional[List[EntityVectorized]] = None

    suspect_weapons_tools: Optional[List[ObjectVectorized]] = None
    suspect_force: Optional[pd.Series] = None
    suspect_motives: Optional[MotiveVectorized] = None
    escape_method_object: Optional[ObjectVectorized] = None

    evidence_collected_fingerprints: Optional[bool] = None
    evidence_collected_recording: Optional[bool] = None
    evidence_collected_footage: Optional[bool] = None
    evidence_collected_statement_witness: Optional[bool] = None
    evidence_collected_statement_victim: Optional[bool] = None
    evidence_drugs: Optional[List[DrugVectorized]] = None

    harm_victims_physical: Optional[pd.Series] = None
    harm_objects_damaged: Optional[List[DamagedObjectVectorized]] = None
    harm_objects_stolen: Optional[List[ValuedObjectVectorized]] = None

    is_case_cleared: Optional[bool] = None