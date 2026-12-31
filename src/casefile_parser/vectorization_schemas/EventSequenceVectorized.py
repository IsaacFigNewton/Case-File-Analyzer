"""
EventSequenceVectorized: the numeric form of an EventSequenceParsed, with a
list of EventVectorized for each phase (planning and setup, entrance, rising
action, attack, falling action, exit).
"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field

from .EventVectorized import *

class EventSequenceVectorized(BaseModel):
    # Phase 0: Planning & Setup (Optional)
    planning_setup: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="Pre-incident planning, reconnaissance, and preparation activities (e.g. casing the location, gathering intel, acquiring tools)."
    )

    # Phase 1: Initial Access/Entrance
    entrance: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="The suspect's means of initial access to the victim/target (e.g. forced entry, approach from behind, infiltration)."
    )

    # Phase 2: Rising Action/Instrumental Initiation
    rising_action: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="Escalating actions and secondary offenses to prepare for the main attack (e.g. disabling security, subduing guards, creating distractions)."
    )

    # Phase 3: Attack/Primary Offense
    attack: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="The primary offense or attack on the victim/s (e.g. robbery, assault, murder, kidnapping, data breach)."
    )

    # Phase 4: Falling Action/Post-condition
    falling_action: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="Managing immediate aftermath and de-escalation, including secondary offenses (e.g. destroying evidence, concealing the crime, threatening witnesses)."
    )

    # Phase 5: Exit
    exit: Optional[List[EventVectorized]] = Field(
        default_factory=List,
        description="Escaping/fleeing from the scene of the primary offense (e.g. running away, driving off, exfiltrating, disappearing into crowd)."
    )