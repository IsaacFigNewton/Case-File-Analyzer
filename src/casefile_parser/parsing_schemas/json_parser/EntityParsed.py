from typing import Optional
from pydantic import BaseModel, Field

from .types import Stringlike

class EntityParsed(BaseModel):
    name: Optional[Stringlike] = None
    """Full name of the individual, group, organization, or object (e.g. 'Johnny Appleseed', 'Apple', 'Granny Smith Apple')."""
    notable_features: Optional[Stringlike] = None
    """Any distinguishing features, or null."""