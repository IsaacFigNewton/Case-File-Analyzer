"""
Schemas for single events in an incident's event sequence.

Each event is a semantic frame (the action) with an agent and a patient,
referenced by entity ID rather than by name to save output tokens and make the
result checkable against the extracted entities. Subclasses add details for
planning events, attacks, and general ("complex") events with tools, weapons
and harm. EventPhaseParsed names the phases of a sequence.
"""
from typing import Optional, Union, List
from enum import Enum
from pydantic import BaseModel, Field

from .types import Stringlike

class EventPhaseParsed(str, Enum):
    """Phases of an event sequence"""
    PLANNING_SETUP = "planning_setup"
    ENTRANCE = "entrance"
    RISING_ACTION = "rising_action"
    ATTACK = "attack"
    FALLING_ACTION = "falling_action"


class EventWithReferentIDsParsed(BaseModel):
    """
    Represents a single event with semantic role labeling performed,
        using Stringlikes' and Stringlikes' unique IDs to reference them
        in order to avoid excess output tokens and additional room for parsing mistakes.
    Also helps with validation, as there should exist paths from the EventSequence structure's head
        to all named entities identified through the first stage of parsing through their associated IDs.
    """
    frame: Stringlike = Field(..., description="The semantic frame or action type")
    agent: int = Field(..., description="The ID of the suspect/attacker performing an action")
    patient: int = Field(..., description="The ID of the entity affected by the action")


class PlanningEventParsed(EventWithReferentIDsParsed):
    """Event representing planning or setup activities"""
    planned_action: Optional[Stringlike] = Field(None, description="What is being planned")
    vehicle: Optional[Stringlike] = Field(None, description="Vehicle used if applicable")
    tools: Optional[List[Stringlike]] = Field(None, description="Tools used for reconnaissance")


class ComplexEventParsed(EventWithReferentIDsParsed):
    """Extended event with phase information and multiple participants/tools"""
    tools: Optional[List[Stringlike]] = Field(None, description="Multiple tools involved")
    weapon: Optional[Stringlike] = Field(None, description="Weapon used if applicable")
    harm_type: Optional[Stringlike] = Field(None, description="Type of harm if applicable")
    is_violent: bool = Field(False, description="Whether the attack physically injured a living being")
    is_offense: bool = Field(False, description="Whether this constitutes an offense")


class AttackEventParsed(EventWithReferentIDsParsed):
    """Event representing an attack or harmful action"""
    weapon: Optional[Stringlike] = Field(None, description="Weapon used")
    harm_type: Stringlike = Field(..., description="Type of harm inflicted")
    is_violent: bool = Field(True, description="Whether the attack physically injured a living being")
