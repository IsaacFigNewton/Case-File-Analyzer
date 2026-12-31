"""
EventSequenceParsed: schema for an incident as an ordered sequence of
phases.

Each field is a list of events for one phase: planning and setup, entrance,
rising action, attack (the primary offense), falling action, and exit. The
event types come from EventParsed.
"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field

from .types import Listlike
from .EventParsed import *

class EventSequenceParsed(BaseModel):
    """Schema for modeling a sequence of events with distinct phases."""
    
    # Phase 0: Planning & Setup (Optional)
    planning_setup: Optional[Listlike[PlanningEventParsed]] = Field(
        default_factory=Listlike,
        description="Pre-incident planning, reconnaissance, and preparation activities (e.g. casing the location, gathering intel, acquiring tools)."
    )
    
    # Phase 1: Initial Access/Entrance
    entrance: Optional[Listlike[Union[EventWithReferentIDsParsed, ComplexEventParsed]]] = Field(
        default_factory=Listlike,
        description="The suspect's means of initial access to the victim/target (e.g. forced entry, approach from behind, infiltration)."
    )
    
    # Phase 2: Rising Action/Instrumental Initiation
    rising_action: Optional[Listlike[Union[EventWithReferentIDsParsed, ComplexEventParsed]]] = Field(
        default_factory=Listlike,
        description="Escalating actions and secondary offenses to prepare for the main attack (e.g. disabling security, subduing guards, creating distractions)."
    )
        
    # Phase 3: Attack/Primary Offense
    attack: Optional[Listlike[Union[AttackEventParsed, ComplexEventParsed]]] = Field(
        default_factory=Listlike,
        description="The primary offense or attack on the victim/s (e.g. robbery, assault, murder, kidnapping, data breach)."
    )
    
    # Phase 4: Falling Action/Post-condition
    falling_action: Optional[Listlike[Union[ComplexEventParsed, EventWithReferentIDsParsed]]] = Field(
        default_factory=Listlike,
        description="Managing immediate aftermath and de-escalation, including secondary offenses (e.g. destroying evidence, concealing the crime, threatening witnesses)."
    )
    
    # Phase 5: Exit
    exit: Optional[Listlike[EventWithReferentIDsParsed]] = Field(
        default_factory=Listlike,
        description="Escaping/fleeing from the scene of the primary offense (e.g. running away, driving off, exfiltrating, disappearing into crowd)."
    )