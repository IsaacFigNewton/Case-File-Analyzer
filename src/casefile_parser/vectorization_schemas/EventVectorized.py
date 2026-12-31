"""
EventVectorized: the numeric form of a single event.

entity_type holds an embedding of the event's semantic frame. The agents
and patients are split into lists of vectorized people, groups and
organizations. Tools, weapon, harm type and the violent/offense flags are
encoded as well.
"""
from typing import Optional, Union, List
from enum import Enum
from pydantic import BaseModel, Field, ConfigDict
import pandas as pd

from .EntityVectorized import EntityVectorized
from .ObjectVectorized import ObjectVectorized
from .AgentsVectorized import PersonVectorized, GroupOfPeopleVectorized

class EventVectorized(EntityVectorized):
    # Set the configuration to allow arbitrary types
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # frame: pd.Series = Field(..., description="The semantic frame or action type")
    agent_persons: List[PersonVectorized] = Field(..., description="The ID of the suspect/attacker performing an action")
    agent_groups: List[GroupOfPeopleVectorized] = Field(..., description="The ID of the suspect/attacker performing an action")
    agent_organizations: List[EntityVectorized] = Field(..., description="The ID of the suspect/attacker performing an action")
    
    patient_persons: List[PersonVectorized] = Field(..., description="The ID of the entity affected by the action")
    patient_groups: List[GroupOfPeopleVectorized] = Field(..., description="The ID of the entity affected by the action")
    patient_organizations: List[EntityVectorized] = Field(..., description="The ID of the entity affected by the action")

    tools: Optional[List[ObjectVectorized]] = Field(None, description="Multiple tools involved")
    weapon: Optional[ObjectVectorized] = Field(None, description="Weapon used if applicable")
    harm_type: Optional[pd.Series] = Field(None, description="Type of harm if applicable")
    is_violent: float = Field(False, description="Whether this event involves violence")
    is_offense: float = Field(False, description="Whether this constitutes an offense")