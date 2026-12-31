"""
EventSequenceMapper: converts an EventSequenceParsed into an
EventSequenceVectorized by mapping every event in each phase with
EventMapper.
"""
from typing import List, Optional, Union
from pydantic import BaseModel, Field

from .helpers.IMapper import IMapper
from ..vectorizers.config import TAXONOMIC_VECTORIZERS, has_data

from .EventMapper import *
from ..parsing_schemas.json_parser.types.Listlike import Listlike
from ..parsing_schemas.json_parser.EventSequenceParsed import EventSequenceParsed
from ..vectorization_schemas.EventSequenceVectorized import EventSequenceVectorized

event_mapper = EventMapper()

class EventSequenceMapper(IMapper):
    """Schema for modeling a sequence of events with distinct phases."""

    @staticmethod
    def __call__(parsed_obj: EventSequenceParsed) -> EventSequenceVectorized:
        # Phase 0: Planning & Setup (Optional)
        p_s = []
        if parsed_obj.planning_setup is not None:
            p_s = Listlike.validate(parsed_obj.planning_setup)
        planning_setup = [event_mapper(o) for o in p_s]

        # Phase 1: Initial Access / Entrance
        ent = []
        if parsed_obj.entrance is not None:
            ent = Listlike.validate(parsed_obj.entrance)
        entrance = [event_mapper(o) for o in ent]

        # Phase 2: Rising Action / Instrumental Initiation
        r_a = []
        if parsed_obj.rising_action is not None:
            r_a = Listlike.validate(parsed_obj.rising_action)
        rising_action = [event_mapper(o) for o in r_a]

        # Phase 3: Attack / Primary Offense
        atk = []
        if parsed_obj.attack is not None:
            atk = Listlike.validate(parsed_obj.attack)
        attack = [event_mapper(o) for o in atk]

        # Phase 4: Falling Action / Post-condition
        f_a = []
        if parsed_obj.falling_action is not None:
            f_a = Listlike.validate(parsed_obj.falling_action)
        falling_action = [event_mapper(o) for o in f_a]

        # Phase 5: Exit
        ex = []
        if parsed_obj.exit is not None:
            ex = Listlike.validate(parsed_obj.exit)
        exit_ = [event_mapper(o) for o in ex]

        return EventSequenceVectorized(
            planning_setup=planning_setup,
            entrance=entrance,
            rising_action=rising_action,
            attack=attack,
            falling_action=falling_action,
            exit=exit_,
        )