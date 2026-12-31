"""
CaseFileParsed: the top-level schema the JSON parser extracts from a case
file.

It covers the case ID, what the crime was against and the offense types; the
start and end dates and times with margins of error; the location (address,
street, city, landmark, environment); victims and suspects with their counts;
the suspect's weapons, tools, use of force and motives; the escape method;
evidence collected; harm to victims and to objects (damaged or stolen); and
whether the case is cleared. Its field docstrings double as the instructions
the LLM sees.

Field validators normalize raw values when they are available: offense types
and other categorical fields are matched against taxonomies, street names are
lowercased and stripped of suffixes, and helper functions here parse dates
into [month, day, year] and times (including vague ones like "evening") into
[hour, minute].
"""
from typing import Optional, Union
import re
from dateutil import parser
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd
from pathlib import Path

from .types import Listlike, Stringlike
from .AgentsParsed import PersonParsed, GroupOfPeopleParsed, OrganizationParsed, Agent
from .ObjectParsed import ObjectParsed, DamagedObjectParsed, StolenObjectParsed, WeaponToolParsed
from .DrugParsed import DrugParsed
from .MotiveParsed import MotiveParsed

from ..serializers.config import TAXONOMIC_SERIALIZERS, VAGUE_TIMES, STREET_SUFFIXES


def normalize(text):
    return text.strip(" ")

def serialize_date(date_str):
    date_str = date_str.strip()
    if not date_str:
        return [None, None, None]
    try:
        dt = parser.parse(date_str, fuzzy=True)
        return [dt.month, dt.day, dt.year]
    except (ValueError, TypeError):
        return [None, None, None]

def serialize_time(time_str: str) -> list:
    time_str = time_str.strip().lower()
    if not time_str:
        return [None, None]
    # Check for vague times first
    for key in VAGUE_TIMES:
        if key in time_str:
            return list(VAGUE_TIMES[key])
    try:
        dt = parser.parse(time_str, fuzzy=True)
        return [dt.hour, dt.minute]
    except (ValueError, TypeError):
        return [None, None]

def has_data(info: ValidationInfo) -> bool:
    """Check if validation info has raw data available."""
    return hasattr(info, 'data') and 'raw' in info.data

class CaseFileParsed(BaseModel):
    model_config = ConfigDict(
        json_schema_serialization_defaults=True,
        # Allow bypassing validators when context is not provided
        validate_assignment=False
    )

    """A **string** (e.g., `'2023-12345ABC'`) or `null`."""
    incident_case_id: Optional[Stringlike] = None
    """A **string** (e.g., `'individual', 'organization', 'society'`) or `null`."""
    crime_against:  Optional[Stringlike] = None
    
    """A **list** of strings (one or more categories) describing the offenses."""
    offense_types: Optional[Listlike[Stringlike]] = None
    @field_validator('offense_types', mode='after')
    def serialize_offense_types(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["OFFENSE"](info.data['raw'])
        return v


    # Dates
    """**string** (e.g., `'June 14, 2024'`) or `null`."""
    dates_start: Optional[Stringlike] = None
    @field_validator('dates_start', mode='after')
    def serialize_dates_start(cls, v, info: ValidationInfo):
        if has_data(info):
            return serialize_date(info.data['raw'])
        return v
    
    """**string** indicating margin of error in days(e.g., `'2'`) or `null`."""
    dates_start_margin_of_error: Optional[int] = None
    
    """**string** (e.g., `'June 14, 2024'`) or `null`."""
    dates_end: Optional[Stringlike] = None
    @field_validator('dates_end', mode='after')
    def serialize_dates_end(cls, v, info: ValidationInfo):
        if has_data(info):
            return serialize_date(info.data['raw'])
        return v
    
    """**string** indicating margin of error in days (e.g., `'1'`) or `null`."""
    dates_end_margin_of_error: Optional[int] = None


    # Times
    """**string** (e.g., `'5:23 PM'`) or `null`."""
    times_start: Optional[Stringlike] = None
    @field_validator('times_start', mode='after')
    def serialize_times_start(cls, v, info: ValidationInfo):
        if has_data(info):
            return serialize_time(info.data['raw'])
        return v

    """**list** indicating margin of error in minutes and hours (e.g., `(2, 0)` to indicate an MOE of 2 minutes) or `null`."""
    times_start_margin_of_error: Optional[Listlike[Optional[int]]] = None
    @field_validator('times_start_margin_of_error', mode='after')
    def serialize_times_start_margin_of_error(cls, v, info: ValidationInfo):
        if has_data(info):
            return list(info.data["raw"])
        return v

    """**string** (e.g., `'6:23 PM'`) or `null`."""
    times_end: Optional[Stringlike] = None
    @field_validator('times_end', mode='after')
    def serialize_times_end(cls, v, info: ValidationInfo):
        if has_data(info):
            return serialize_time(info.data['raw'])
        return v

    """**list** indicating margin of error in minutes and hours (e.g., `(2, 0)` to indicate an MOE of 2 minutes) or `null`."""
    times_end_margin_of_error: Optional[Listlike[Optional[int]]] = None
    @field_validator('times_end_margin_of_error', mode='after')
    def serialize_times_end_margin_of_error(cls, v, info: ValidationInfo):
        if has_data(info):
            return list(info.data["raw"])
        return v


    # Location
    """Apartment number (e.g. '123D') or null."""
    location_apartment_num: Optional[Stringlike] = None

    """Home address number (e.g. 123) or null."""
    location_address_num: Optional[int] = None
    @field_validator('location_address_num', mode='after')
    def serialize_location_address_num(cls, v, info: ValidationInfo):
        if has_data(info):
            return int(info.data['raw'])
        return v

    """Street/road/avenue/... name (e.g. 'Elm Street') or null."""
    location_street: Optional[Stringlike] = None
    @field_validator('location_street', mode='after')
    def serialize_location_street(cls, v, info: ValidationInfo):
        if has_data(info):
            name = info.data["raw"].lower()
            name = re.sub(r"[^\w\s']", "", name)
            name = name.split(" ")
            if name[-1] in STREET_SUFFIXES:
                name = name[:-1]
            return " ".join(name)
        return v

    """City name (e.g. 'Metropolis') or null."""
    location_city: Optional[Stringlike] = None

    """Landmark name (e.g. 'Central Park') or null."""
    location_landmark: Optional[Stringlike] = None
    @field_validator('location_landmark', mode='after')
    def serialize_location_landmark(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["LOCATION"](info.data['raw'])
        return v

    """Environment/district type(e.g. 'commercial', 'residential', ...) or null."""
    location_environment: Optional[Stringlike] = None
    @field_validator('location_environment', mode='after')
    def serialize_location_environment(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["LOCATION"](info.data['raw'])
        return v
    

    # Victims
    victim_person_count: Optional[int] = None

    victim_organization_count: Optional[int] = None

    """List of victim individuals, groups of individuals, or organizations' information or null."""
    victims: Optional[Listlike[Agent]] = None


    #Suspects
    suspect_person_count: Optional[int] = None

    suspect_organization_count: Optional[int] = None

    """List of suspect individuals, or organizations' information or null."""
    suspects: Optional[Listlike[Union[PersonParsed, OrganizationParsed]]] = None
    
    # Suspect tools, force used
    """List of weapons and tools used by suspect"""
    suspect_weapons_tools: Optional[Listlike[WeaponToolParsed]] = None

    """List of forces used by suspect"""
    suspect_force: Optional[Listlike[str]] = None
    @field_validator('suspect_force', mode='after')
    def serialize_suspect_force(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["FORCE"](info.data['raw'])
        return v
    
    """Likely motives for suspect/s."""
    suspect_motives: Optional[MotiveParsed] = None


    # Suspect's escape method
    """The mode of transport used by the suspect in their escape (e.g. `'running'`)."""
    escape_method_type: Optional[Stringlike] = None

    """String or `null`, for any additional details about the getaway."""
    escape_method_object: Optional[ObjectParsed] = None


    # Evidence collected from the crime scene
    """Boolean indicating whether fingerprints were collected or not."""
    evidence_collected_fingerprints: Optional[bool] = None

    """Boolean indicating whether an audio recording was captured or not."""
    evidence_collected_recording: Optional[bool] = None
    
    """Boolean indicating whether footage was recorded or not."""
    evidence_collected_footage: Optional[bool] = None
    
    """Boolean indicating whether witness statements were collected or not."""
    evidence_collected_statement_witness: Optional[bool] = None

    """Boolean indicating whether victim statements were collected or not."""
    evidence_collected_statement_victim: Optional[bool] = None

    """List of substances found at the scene."""
    evidence_drugs: Optional[Listlike[DrugParsed]] = None

    """List of strings indicating any other evidence collected."""
    evidence_other: Optional[Listlike[Stringlike]] = None


    # Harm caused by the suspect/s
    """List of strings indicating types of physical harm to victims."""
    harm_victims_physical: Optional[Listlike[Stringlike]] = None
    @field_validator('harm_victims_physical', mode='after')
    def serialize_harm_victims_physical(cls, v, info: ValidationInfo):
        if v is None and has_data(info):
            return TAXONOMIC_SERIALIZERS["INJURY"](info.data['raw'])
        return v

    """List of strings indicating types psychological harm to victims."""
    harm_victims_abstract: Optional[Listlike[Stringlike]] = None

    """List of dictionaries indicating types and severities of damage to objects or null."""
    harm_objects_damaged: Optional[Listlike[DamagedObjectParsed]] = None

    """List of dictionaries with entries describing the names and value of any stolen objects or null."""
    harm_objects_stolen: Optional[Listlike[StolenObjectParsed]] = None


    # Additional notes
    """Whether the case has been cleared or not."""
    is_case_cleared: Optional[bool] = None

    """String or `null`, for any free-form text."""
    additional_notes: Optional[Stringlike] = None