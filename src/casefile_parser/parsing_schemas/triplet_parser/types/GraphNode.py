"""
GraphNode: a node (entity) in the knowledge graph built by the triplet
parser, with an ID, a type and a dict of properties.

Nodes are hashable so they can be deduplicated in sets. nx_to_GraphNode() and
GraphNode_to_nx() convert to and from the (id, attributes) form NetworkX
uses. GraphNode_to_nx() expects a numeric ID string.
"""
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass

@dataclass
class GraphNode:
    """Represents a node in the knowledge graph."""
    id: str
    type: str
    properties: Dict[str, Any]

    def __hash__(self):
        return hash((
            self.id,
            self.type,
            str(self.properties)
        ))


def nx_to_GraphNode(
        id: str,
        type: str,
        properties: Dict[str, Any]
    ) -> GraphNode:
    return GraphNode(
        id=id,
        type=type,
        properties=properties
    )


def GraphNode_to_nx(
        node: GraphNode
    ) -> Tuple[int, Dict[str, Any]]:
    return (
        int(node.id, base=10),
        {
        "id": node.id,
        "type": node.type,
        "properties": node.properties
        }
    )