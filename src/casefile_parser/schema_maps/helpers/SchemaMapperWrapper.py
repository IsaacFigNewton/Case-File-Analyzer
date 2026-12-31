"""
SchemaMapperWrapper: pairs a source (parsed) schema type with a target
(vectorized) schema type and the mapper registered for the source type in
SCHEMA_MAPPERS.

Calling it checks that the input is an instance of the source type before
mapping.
"""
from pydantic import BaseModel
from .IMapper import IMapper
from ..constants import SCHEMA_MAPPERS

class SchemaMapperWrapper:
    """
    Abstract class for creating schema-level mappers that map instances of one Pydantic schema to another
    """
    
    def __init__(self, source_schema_type: type, target_schema_type: type):
        if not issubclass(source_schema_type, BaseModel):
            raise ValueError(f"source_schema_type must be a subclass of Pydantic's BaseModel class.")
        if not issubclass(target_schema_type, BaseModel):
            raise ValueError(f"target_schema_type must be a subclass of Pydantic's BaseModel class.")

        mapper = SCHEMA_MAPPERS.get(source_schema_type, None)
        if mapper is None or not isinstance(mapper, IMapper):
            raise ValueError(f"No valid mapper found for source schema '{source_schema_type}' and target schema '{source_schema_type}'.")
        self.mapper = mapper
        self.source_schema_type = source_schema_type
        self.target_schema_type = target_schema_type

    def __call__(self, source: BaseModel):
        if type(source) != self.source_schema_type:
            raise ValueError(f"Invalid Pydantic model instance provided. Expected instance of {str(self.source_schema_type)}, received {type(source)}.")
        
        return self.target_schema_type(**self.mapper.to_dict())