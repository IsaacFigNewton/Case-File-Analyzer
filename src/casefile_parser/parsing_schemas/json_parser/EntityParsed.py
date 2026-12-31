"""
EntityParsed: base schema for anything named in a case file (a person,
group, organization or object), with a name and notable features. The
agent, object and drug schemas extend it.
"""
from typing import Optional
from pydantic import BaseModel, Field

from .types import Stringlike

class EntityParsed(BaseModel):
    name: Optional[Stringlike] = None
    """Full name of the individual, group, organization, or object (e.g. 'Johnny Appleseed', 'Apple', 'Granny Smith Apple')."""
    notable_features: Optional[Stringlike] = None
    """Any distinguishing features, or null."""