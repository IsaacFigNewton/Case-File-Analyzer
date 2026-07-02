from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass


@dataclass  
class GraphRelationship:
    """Represents a relationship in the knowledge graph."""
    source_node: str
    target_node: str
    relation_type: str
    properties: Optional[Dict[str, Any]] = None

    def __hash__(self):
        return hash((
            self.source_node,
            self.relation_type,
            self.target_node,
            str(self.properties)
        ))


def nx_to_GraphRelationship(
        source_node: str,
        target_node: str,
        relation_type: str,
        properties: Optional[Dict[str, Any]] = None
    ) -> GraphRelationship:
    return GraphRelationship(
        source_node=source_node,
        target_node=target_node,
        relation_type=relation_type,
        properties=properties
    )


def GraphRelationship_to_nx(
        edge: GraphRelationship
    ) -> Tuple[int, int, Dict[str, Any]]:
    return (
        int(edge.source_node, base=10),
        int(edge.target_node, base=10),
        {
        "source_node": edge.source_node,
        "target_node": edge.target_node,
        "relation_type": edge.relation_type,
        "properties": edge.properties
        }
    )