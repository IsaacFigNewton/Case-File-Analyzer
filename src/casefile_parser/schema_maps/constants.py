"""
Registries that connect parsed schemas, mappers and vectorized schemas.

  - SCHEMA_MAPPERS: for each parsed schema class, the mapper class that
    converts it.
  - REQUIRED_MAPPER_OUTPUT_FIELDS: for each mapper class, the vectorized
    schema class it produces.
"""
# Parser schemas
from ..parsing_schemas.json_parser.EntityParsed import EntityParsed
from ..parsing_schemas.json_parser.MotiveParsed import MotiveParsed
from ..parsing_schemas.json_parser.ObjectParsed import ObjectParsed, WeaponToolParsed, ClothingParsed, DamagedObjectParsed, StolenObjectParsed
from ..parsing_schemas.json_parser.DrugParsed import DrugParsed
from ..parsing_schemas.json_parser.AgentsParsed import PersonParsed, GroupOfPeopleParsed, OrganizationParsed
from ..parsing_schemas.json_parser.EventParsed import EventWithReferentIDsParsed, PlanningEventParsed, AttackEventParsed, ComplexEventParsed
from ..parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed
from ..parsing_schemas.json_parser.EventSequenceParsed import EventSequenceParsed

# Mappers
from .MotiveMapper import MotiveMapper
from .ObjectMapper import ObjectMapper, DamagedObjectMapper, StolenObjectMapper, WeaponToolMapper, ClothingMapper
from .DrugMapper import DrugMapper
from .AgentsMapper import PersonMapper, GroupOfPeopleMapper, OrganizationMapper
from .EventMapper import EventMapper
from .CaseFileMapper import CaseFileMapper
from .EventSequenceMapper import EventSequenceMapper

# Vector Schemas
from ..vectorization_schemas.EntityVectorized import EntityVectorized
from ..vectorization_schemas.MotiveVectorized import MotiveVectorized
from ..vectorization_schemas.ObjectVectorized import ObjectVectorized, DamagedObjectVectorized, ValuedObjectVectorized
from ..vectorization_schemas.DrugVectorized import DrugVectorized
from ..vectorization_schemas.AgentsVectorized import PersonVectorized, GroupOfPeopleVectorized
from ..vectorization_schemas.EventVectorized import EventVectorized
from ..vectorization_schemas.CaseFileVectorized import CaseFileVectorized
from ..vectorization_schemas.EventSequenceVectorized import EventSequenceVectorized


SCHEMA_MAPPERS = {
    # Base entities
    EntityParsed: None,

    # Motive
    MotiveParsed: MotiveMapper,

    # Objects
    ObjectParsed: ObjectMapper,
    WeaponToolParsed: WeaponToolMapper,
    ClothingParsed: ClothingMapper,
    DamagedObjectParsed: DamagedObjectMapper,
    StolenObjectParsed: StolenObjectMapper,

    # Drugs
    DrugParsed: DrugMapper,

    # Agents
    PersonParsed: PersonMapper,
    GroupOfPeopleParsed: GroupOfPeopleMapper,
    OrganizationParsed: OrganizationMapper,

    # Events
    EventWithReferentIDsParsed: EventMapper,
    PlanningEventParsed: EventMapper,
    AttackEventParsed: EventMapper,
    ComplexEventParsed: EventMapper,

    # Case / sequences
    CaseFileParsed: CaseFileMapper,
    EventSequenceParsed: EventSequenceMapper,
}

REQUIRED_MAPPER_OUTPUT_FIELDS = {
    # Motive
    MotiveMapper: MotiveVectorized,

    # Objects
    ObjectMapper: ObjectVectorized,
    WeaponToolMapper: ObjectVectorized,
    ClothingMapper: ObjectVectorized,
    DamagedObjectMapper: DamagedObjectVectorized,
    StolenObjectMapper: ValuedObjectVectorized,

    # Drugs
    DrugMapper: DrugVectorized,

    # Agents
    PersonMapper: PersonVectorized,
    GroupOfPeopleMapper: GroupOfPeopleVectorized,
    OrganizationMapper: EntityVectorized,

    # Events
    EventMapper: EventVectorized,

    # Case / sequences
    CaseFileMapper: CaseFileVectorized,
    EventSequenceMapper: EventSequenceVectorized,
}