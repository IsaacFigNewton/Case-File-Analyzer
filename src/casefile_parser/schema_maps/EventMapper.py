"""
EventMapper: converts a parsed event into an EventVectorized.

The semantic frame is embedded with the default sentence-embedding model.
The agent and patient are each mapped as a person, group or organization,
depending on their type. Tools, weapon and harm type are encoded when
present.
"""
from typing import Optional, Union, List
from enum import Enum
from pydantic import BaseModel, Field
import pandas as pd

from ..config.constants import DEFAULT_EMBEDDING_MODEL
from .helpers.IMapper import IMapper
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from ..parsing_schemas.json_parser.types.Listlike import Listlike
from ..parsing_schemas.json_parser.AgentsParsed import PersonParsed, GroupOfPeopleParsed, OrganizationParsed
from ..parsing_schemas.json_parser.EventParsed import EventWithReferentIDsParsed, AttackEventParsed, ComplexEventParsed, PlanningEventParsed

from .ObjectMapper import ObjectMapper
from .AgentsMapper import PersonMapper, GroupOfPeopleMapper, OrganizationMapper

from ..vectorization_schemas.EventVectorized import EventVectorized

person_mapper = PersonMapper()
group_mapper = GroupOfPeopleMapper()
org_mapper = OrganizationMapper()

obj_mapper = ObjectMapper()

class EventMapper(IMapper):
    @staticmethod
    def __call__(parsed_obj: PlanningEventParsed\
                                |EventWithReferentIDsParsed\
                                    |AttackEventParsed\
                                        |ComplexEventParsed
        ) -> EventVectorized:
        """
        Vectorize a parsed Event object into an EventMapper instance.
        """

        # Semantic frame
        frame = pd.Series(DEFAULT_EMBEDDING_MODEL.encode([parsed_obj.frame])[0])

        # -------------------------
        # Agents
        # -------------------------
        # look up agent with this referent id
        agent = parsed_obj.agent
        agent_persons = person_mapper(agent if isinstance(agent, PersonParsed) else None)
        agent_groups = group_mapper(agent if isinstance(agent, GroupOfPeopleParsed) else None)
        agent_orgs = org_mapper(agent if isinstance(agent, OrganizationParsed) else None)

        # -------------------------
        # Patients
        # -------------------------
        # look up patient with this referent id
        patient = parsed_obj.patient
        patient_persons = person_mapper(patient if isinstance(patient, PersonParsed) else None)
        patient_groups = group_mapper(patient if isinstance(patient, GroupOfPeopleParsed) else None)
        patient_orgs = org_mapper(patient if isinstance(patient, OrganizationParsed) else None)

        # -------------------------
        # Instruments / effects
        # -------------------------
        tools = None
        if has_data(parsed_obj.tools):
            t = Listlike.validate(parsed_obj.tools)
            tools = [obj_mapper(o) for o in t]

        weapon = None
        if has_data(parsed_obj.weapon):
            weapon = obj_mapper(parsed_obj.weapon) 
        
        harm_type = None
        if has_data(parsed_obj.harm_type):
            harm_type = TAXONOMIC_VECTORIZERS["harm_type"](parsed_obj.harm_type)

        return EventVectorized(
            entity_type=frame,
            agent_persons=[agent_persons],
            agent_groups=[agent_groups],
            agent_organizations=[agent_orgs],
            patient_persons=[patient_persons],
            patient_groups=[patient_groups],
            patient_organizations=[patient_orgs],
            tools=tools,
            weapon=weapon,
            harm_type=harm_type,
            is_violent=float(parsed_obj.is_violent),
            is_offense=float(parsed_obj.is_offense),
        )