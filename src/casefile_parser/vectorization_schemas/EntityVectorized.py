"""
EntityVectorized: base schema for the numeric form of an entity.

entity_type holds the entity's encoded type as a pandas Series (for example
a one-hot or multi-hot taxonomy vector, or a text embedding). The other
vectorized schemas extend it.
"""
from typing import Optional, Union, List
from pydantic import BaseModel, ConfigDict
import pandas as pd

class EntityVectorized(BaseModel):
    # Set the configuration to allow arbitrary types
    model_config = ConfigDict(arbitrary_types_allowed=True)

    entity_type: pd.Series