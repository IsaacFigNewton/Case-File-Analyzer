from typing import Optional, Union, List
from pydantic import BaseModel, ConfigDict
import pandas as pd

class EntityVectorized(BaseModel):
    # Set the configuration to allow arbitrary types
    model_config = ConfigDict(arbitrary_types_allowed=True)

    entity_type: pd.Series