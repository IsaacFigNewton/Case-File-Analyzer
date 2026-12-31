"""
GraphEnrichmentState: EnrichmentState specialized for the triplet parser.

Narrows the base fields to graph types: graphs are GraphParseDocuments,
combined_nodes maps node IDs to GraphNodes, and combined_relationships is a
set of GraphRelationships.
"""
from typing import List, Dict, Optional, Any, Set

from ...types import EnrichmentState
from .GraphNode import GraphNode
from .GraphRelationship import GraphRelationship
from .GraphParseDocument import GraphParseDocument

class GraphEnrichmentState(EnrichmentState):
    """State schema for graph enrichment workflow."""
    document: str
    graphs: List[GraphParseDocument]
    current_step: int
    max_steps: int
    combined_nodes: Dict[str, GraphNode]
    combined_relationships: Set[GraphRelationship]
    error: Optional[str]
