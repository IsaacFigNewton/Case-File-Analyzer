"""
GraphParseDocument: ParseDocument specialized for the triplet parser, whose
data holds lists of GraphNodes and GraphRelationships.
"""
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass
from .GraphNode import GraphNode
from .GraphRelationship import GraphRelationship
from ....parsing_schemas.types.ParseDocument import ParseDocument

@dataclass
class GraphParseDocument(ParseDocument):
    """Represents a complete graph document with nodes and relationships."""
    source_text: str
    data: Dict[
        str,
        List[GraphNode]
        | List[GraphRelationship]
    ]
    metadata: Optional[Dict[str, Any]] = None
