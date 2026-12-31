"""
CaseFileMapper: converts a CaseFileParsed into a CaseFileVectorized.

It encodes offense types, location, use of force and physical harm with the
taxonomy vectorizers; parses start and end dates and times and spiral-encodes
them; splits victims and suspects into people, groups and organizations,
mapping each and counting them; and maps weapons and tools, the escape
vehicle, drugs, motives, and damaged and stolen objects with their own
mappers. Missing values are left for later steps in the pipeline to fill.
"""
from typing import Optional, Union, List
import re
from dateutil import parser
from pydantic import BaseModel, field_validator, ConfigDict, ValidationInfo
import pandas as pd

from .helpers.IMapper import IMapper
from ..vectorization.TemporalProcessor import TemporalProcessor
from ..vectorization.SpiralVectorizer import SpiralVectorizer
from ..config.vectorization_config import DATE_ENCODING, TIME_ENCODING
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from ..parsing_schemas.json_parser.types.Listlike import Listlike
from ..parsing_schemas.json_parser.AgentsParsed import PersonParsed, GroupOfPeopleParsed, OrganizationParsed
from ..parsing_schemas.json_parser.MotiveParsed import MotiveParsed
from ..parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed

from .AgentsMapper import PersonMapper, GroupOfPeopleMapper, OrganizationMapper
from .ObjectMapper import ObjectMapper, DamagedObjectMapper, StolenObjectMapper, WeaponToolMapper
from .DrugMapper import DrugMapper
from .MotiveMapper import MotiveMapper

from ..vectorization_schemas.CaseFileVectorized import CaseFileVectorized

temporal_processor = TemporalProcessor()
date_vectorizer = SpiralVectorizer(DATE_ENCODING["weights"], DATE_ENCODING["cycle_length"])
time_vectorizer = SpiralVectorizer(TIME_ENCODING["weights"], TIME_ENCODING["cycle_length"])

person_mapper = PersonMapper()
group_mapper = GroupOfPeopleMapper()
org_mapper = OrganizationMapper()

motive_mapper = MotiveMapper()

obj_mapper = ObjectMapper()
damaged_obj_mapper = DamagedObjectMapper()
stolen_obj_mapper = StolenObjectMapper()
weapon_tool_mapper = WeaponToolMapper()

drug_mapper = DrugMapper()


class CaseFileMapper(IMapper):

    @staticmethod
    def __call__(parsed_obj: CaseFileParsed):
        
        # Extract one-hot encoded crime_against
        crime_against = None

        offenses = list()
        if parsed_obj.offense_types is not None:
            offenses = [str(o) for o in Listlike.validate(parsed_obj.offense_types)]
        offense_types = pd.concat([TAXONOMIC_VECTORIZERS["OFFENSE"](o) for o in offenses], axis=0)



        """
        Extract spiral-encoded temporal fields and derivative features (week day, time of day, etc.):
            - duration_days: difference between dates_end and dates_start
            - duration_hours: difference between times_end and times_start
            - time_of_day_category: morning/afternoon/evening/night
            - day_of_week: Monday=0, Sunday=6
            - is_weekend: boolean
            - season: Spring=0, Summer=1, Fall=2, Winter=3
        """
        parsed_dates_start = temporal_processor.parse_date_components(str(parsed_obj.dates_start))
        parsed_dates_end = temporal_processor.parse_date_components(str(parsed_obj.dates_end))
        dates_start = date_vectorizer.predict(parsed_dates_start)
        dates_end = date_vectorizer.predict(parsed_dates_end)
        # Fill in missing values later in pipeline

        parsed_times_start = temporal_processor.parse_time_components(str(parsed_obj.times_start))
        parsed_times_end = temporal_processor.parse_time_components(str(parsed_obj.times_end))
        times_start = time_vectorizer.predict(parsed_times_start)
        times_end = time_vectorizer.predict(parsed_times_end)
        # Fill in missing values later in pipeline


        # use location_city as a mutually-exclusive feature
        #   for evaluating casefile distance similarity/relatedness later in pipeline
        location_city = parsed_obj.location_city
        location_landmark = TAXONOMIC_VECTORIZERS["LOCATION"](str(parsed_obj.location_landmark))
        location_environment = TAXONOMIC_VECTORIZERS["LOCATION"](str(parsed_obj.location_environment))
    
    

        victims = list()
        if parsed_obj.victims is not None:
            victims = [o for o in Listlike.validate(parsed_obj.victims)]
        victim_persons = [person_mapper(o) for o in victims if isinstance(o, PersonParsed)]
        victim_person_count = len(victim_persons)
        victim_groups = [group_mapper(o) for o in victims if isinstance(o, GroupOfPeopleParsed)]
        victim_group_count = len(victim_groups)
        victim_orgs = [org_mapper(o) for o in victims if isinstance(o, OrganizationParsed)]
        victim_org_count = len(victim_orgs)
        
        suspects = list()
        if parsed_obj.suspects is not None:
            suspects = [o for o in Listlike.validate(parsed_obj.suspects)]
        suspect_persons = [person_mapper(o) for o in suspects if isinstance(o, PersonParsed)]
        suspect_person_count = len(suspect_persons)
        suspect_orgs = [org_mapper(o) for o in suspects if isinstance(o, OrganizationParsed)]
        suspect_org_count = len(suspect_orgs)



        forces = list()
        if parsed_obj.suspect_force is not None:
            forces = Listlike.validate(parsed_obj.suspect_force)
        if len(forces) > 0:
            suspect_force = pd.concat([TAXONOMIC_VECTORIZERS["FORCE"](o) for o in forces], axis=1)
            suspect_force = suspect_force.transpose()
            suspect_force = suspect_force.sum(axis=0)
        else:
            suspect_force = pd.Series()

        suspect_motives_obj = motive_mapper(parsed_obj.suspect_motives)
        
        weapons_tools = list()
        if parsed_obj.suspect_weapons_tools is not None:
            weapons_tools = Listlike.validate(parsed_obj.suspect_weapons_tools)
        suspect_weapons_tools = [weapon_tool_mapper(o) for o in weapons_tools]

        escape_method_object = obj_mapper(parsed_obj.escape_method_object)

        drugs = list()
        if parsed_obj.evidence_drugs is not None:
            drugs = Listlike.validate(parsed_obj.evidence_drugs)
        evidence_drugs = [drug_mapper(o) for o in drugs]



        physical_harms = list()
        if parsed_obj.harm_victims_physical is not None:
            physical_harms = Listlike.validate(parsed_obj.harm_victims_physical)
        if len(physical_harms) > 0:
            harm_victims_physical = pd.concat([TAXONOMIC_VECTORIZERS["INJURY"](o) for o in physical_harms], axis=1)
            harm_victims_physical = harm_victims_physical.transpose()
            harm_victims_physical = harm_victims_physical.sum(axis=0)
        else:
            harm_victims_physical = pd.Series()

        objs_damaged = list()
        if parsed_obj.harm_objects_damaged is not None:
            objs_damaged = Listlike.validate(parsed_obj.harm_objects_damaged)
        harm_objects_damaged = [damaged_obj_mapper(o) for o in objs_damaged]

        objs_stolen = list()
        if parsed_obj.harm_objects_stolen is not None:
            objs_stolen = Listlike.validate(parsed_obj.harm_objects_stolen)
        harm_objects_stolen = [stolen_obj_mapper(o) for o in objs_stolen]



        is_case_cleared = parsed_obj.is_case_cleared



        return CaseFileVectorized(
            crime_against=crime_against,
            offense_types=offense_types,

            dates_start=dates_start,
            dates_end=dates_end,
            times_start=times_start,
            times_end=times_end,

            location_city=location_city,
            location_landmark=location_landmark,
            location_environment=location_environment,

            victim_person_count=victim_person_count,
            victim_group_count=victim_group_count,
            victim_organization_count=victim_org_count,
            victim_persons=victim_persons,
            victim_groups=victim_groups,
            victim_organizations=victim_orgs,

            suspect_person_count=suspect_person_count,
            suspect_organization_count=suspect_org_count,
            suspect_persons=suspect_persons,
            suspect_organizations=suspect_orgs,

            suspect_weapons_tools=suspect_weapons_tools,
            suspect_force=suspect_force,
            suspect_motives=suspect_motives_obj,
            escape_method_object=escape_method_object,

            evidence_collected_fingerprints=parsed_obj.evidence_collected_fingerprints,
            evidence_collected_recording=parsed_obj.evidence_collected_recording,
            evidence_collected_footage=parsed_obj.evidence_collected_footage,
            evidence_collected_statement_witness=parsed_obj.evidence_collected_statement_witness,
            evidence_collected_statement_victim=parsed_obj.evidence_collected_statement_victim,
            evidence_drugs=evidence_drugs,

            harm_victims_physical=harm_victims_physical,
            harm_objects_damaged=harm_objects_damaged,
            harm_objects_stolen=harm_objects_stolen,

            is_case_cleared=is_case_cleared
        )