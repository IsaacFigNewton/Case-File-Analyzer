#!/usr/bin/env python3
"""
EntityRegistry: collects the entities and relationships found by the
triplet parser into a single NetworkX directed graph.

Entities are keyed by (type, id), so registering the same entity again
updates one node instead of creating a duplicate. A relationship is added only
if its (source type, relation, target type) appears in the schema's allowed
relationships; others are logged and skipped. consolidate() turns the graph
back into lists of GraphNodes and GraphRelationships, and helpers look up
entities and their neighbors, predecessors and successors.
"""
from typing import Dict, List, Tuple, Any, Optional
import logging
import networkx as nx
from ...parsing_schemas.triplet_parser.types import *

class EntityRegistry:
    def __init__(self, allowed_relationships: List[Tuple[str, str, str]], 
                 logger: Optional[logging.Logger] = None):
        """
        Initialize EntityRegistry.
        
        Args:
            allowed_relationships: List of (source_type, relation_type, target_type) tuples
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self.allowed_relationships = allowed_relationships
        self.graph = nx.DiGraph()
        
    def register_entity(self, entity_type: str, entity_id: str, 
                       properties: Dict[str, Any]) -> Tuple[str, str]:
        """
        Register an entity with NetworkX as single source of truth.
        
        Args:
            entity_type: Type of the entity
            entity_id: Identifier for the entity
            properties: Properties associated with the entity
            
        Returns:
            Tuple of (entity_type, semantic_id) representing the entity key
        """
        entity_key = (entity_type, entity_id)
        node_id = self._generate_node_id(entity_type, entity_id)
        
        # All data stored in graph node with structured metadata
        node_attrs = {
            '_entity_type': entity_type,
            '_entity_id': entity_id,
            '_entity_key': entity_key,
            'type': entity_type,  # Keep for backward compatibility
            'entity_id': entity_id,  # Keep for backward compatibility
            **properties
        }
        
        if self.graph.has_node(node_id):
            # Merge with existing node properties
            self.graph.nodes[node_id].update(node_attrs)
        else:
            # Add new node with all attributes
            self.graph.add_node(node_id, **node_attrs)
        
        return entity_key
    
    def register_relationship(self, source_key: Tuple[str, str], 
                            target_key: Tuple[str, str], 
                            relation_type: str, 
                            source_line: int = 0,
                            source_text: str = "") -> None:
        """
        Register a relationship between entities.
        
        Args:
            source_key: Source entity key (type, id)
            target_key: Target entity key (type, id)
            relation_type: Type of relationship
            source_line: Line number (kept for compatibility)
            source_text: Source text (kept for compatibility)
        """
        if not self._is_relationship_allowed(source_key[0], relation_type, target_key[0]):
            self.logger.warning(f"Relationship not allowed: {source_key[0]} -[{relation_type}]-> {target_key[0]}")
            return
        
        # Create node IDs using centralized method
        source_node_id = self._generate_node_id(source_key[0], source_key[1])
        target_node_id = self._generate_node_id(target_key[0], target_key[1])
        
        # Ensure both nodes exist in the graph with structured metadata
        if not self.graph.has_node(source_node_id):
            self.graph.add_node(source_node_id, 
                               _entity_type=source_key[0], 
                               _entity_id=source_key[1],
                               _entity_key=source_key,
                               type=source_key[0], 
                               entity_id=source_key[1])
        if not self.graph.has_node(target_node_id):
            self.graph.add_node(target_node_id, 
                               _entity_type=target_key[0], 
                               _entity_id=target_key[1],
                               _entity_key=target_key,
                               type=target_key[0], 
                               entity_id=target_key[1])
        
        # Add edge with relationship properties
        edge_properties = {
            'relation_type': relation_type,
            'source_line': source_line,
            'source_text': source_text
        }
        self.graph.add_edge(source_node_id, target_node_id, **edge_properties)
    
    def consolidate(self) -> Tuple[List[GraphNode], List[GraphRelationship]]:
        """
        Consolidate entities and relationships from NetworkX graph.
        
        Returns:
            Tuple of (nodes, relationships) for the consolidated graph
        """
        nodes = []
        relationships = []
        
        # Direct node extraction from graph
        for node_id, attrs in self.graph.nodes(data=True):
            entity_type = attrs.get('_entity_type', attrs.get('type', ''))
            entity_id = attrs.get('_entity_id', attrs.get('entity_id', ''))
            
            # Filter out internal metadata for properties
            properties = {k: v for k, v in attrs.items() 
                         if not k.startswith('_') and k not in ['type', 'entity_id']}
            
            # Ensure backward compatibility by including legacy fields
            if 'id' not in properties and entity_id:
                properties['id'] = entity_id
                
            node = GraphNode(
                id=node_id,
                type=entity_type,
                properties=properties
            )
            nodes.append(node)
        
        # Direct edge extraction from graph
        for source, target, attrs in self.graph.edges(data=True):
            relationship = GraphRelationship(
                source_node=source,
                target_node=target,
                relation_type=attrs.get('relation_type', ''),
                properties=attrs
            )
            relationships.append(relationship)
        
        self.logger.info(f"Consolidation complete: {len(nodes)} nodes, {len(relationships)} relationships")
        return nodes, relationships
    
    def _is_relationship_allowed(self, source_type: str, relation_type: str, target_type: str) -> bool:
        """Check if relationship is allowed by schema."""
        return (source_type, relation_type, target_type) in self.allowed_relationships
    
    def get_entity_by_id(self, entity_id: str) -> Optional[Tuple[str, str]]:
        """
        Find entity key by ID using NetworkX graph.
        
        Args:
            entity_id: Entity ID to search for
            
        Returns:
            Entity key if found, None otherwise
        """
        for node_id, node_data in self.graph.nodes(data=True):
            semantic_id = node_data.get('_entity_id', node_data.get('entity_id', ''))
            entity_type = node_data.get('_entity_type', node_data.get('type', ''))
            if semantic_id == entity_id or semantic_id.lower() == entity_id.lower():
                return (entity_type, semantic_id)
        return None
    
    def validate_entities(self) -> Dict[str, Any]:
        """
        Simple entity validation.
        
        Returns:
            Basic validation results
        """
        entity_types = set()
        for node_id, node_data in self.graph.nodes(data=True):
            if 'type' in node_data:
                entity_types.add(node_data['type'])
                
        return {
            'total_entities': self.graph.number_of_nodes(),
            'total_relationships': self.graph.number_of_edges(),
            'entity_types': list(entity_types)
        }
    
    def get_neighbors(self, entity_key: Tuple[str, str]) -> List[str]:
        """
        Get all neighboring nodes for a given entity.
        
        Args:
            entity_key: Entity key (type, id)
            
        Returns:
            List of neighboring node IDs
        """
        node_id = self._generate_node_id(entity_key[0], entity_key[1])
        if self.graph.has_node(node_id):
            return list(self.graph.neighbors(node_id))
        return []
    
    def get_predecessors(self, entity_key: Tuple[str, str]) -> List[str]:
        """
        Get all predecessor nodes for a given entity.
        
        Args:
            entity_key: Entity key (type, id)
            
        Returns:
            List of predecessor node IDs
        """
        node_id = self._generate_node_id(entity_key[0], entity_key[1])
        if self.graph.has_node(node_id):
            return list(self.graph.predecessors(node_id))
        return []
    
    def get_successors(self, entity_key: Tuple[str, str]) -> List[str]:
        """
        Get all successor nodes for a given entity.
        
        Args:
            entity_key: Entity key (type, id)
            
        Returns:
            List of successor node IDs
        """
        node_id = self._generate_node_id(entity_key[0], entity_key[1])
        if self.graph.has_node(node_id):
            return list(self.graph.successors(node_id))
        return []
    
    def get_networkx_graph(self) -> nx.DiGraph:
        """
        Get the underlying NetworkX DiGraph for advanced analysis.
        
        Returns:
            The NetworkX DiGraph instance
        """
        return self.graph
    
    def _generate_node_id(self, entity_type: str, entity_id: str) -> str:
        """
        Generate consistent node ID for NetworkX graph.
        
        Args:
            entity_type: Type of the entity
            entity_id: Identifier for the entity
            
        Returns:
            Formatted node ID
        """
        return f"{entity_type}_{entity_id}".replace(" ", "_").replace("-", "_")
    
    @property
    def entities(self) -> Dict[Tuple[str, str], Dict[str, Any]]:
        """
        Backward compatibility property that reconstructs entities dict from graph.
        
        Returns:
            Dictionary mapping entity keys to properties
        """
        result = {}
        for node_id, attrs in self.graph.nodes(data=True):
            entity_key = attrs.get('_entity_key')
            if entity_key:
                # Extract properties excluding metadata
                properties = {k: v for k, v in attrs.items() 
                             if not k.startswith('_') and k not in ['type', 'entity_id']}
                result[entity_key] = properties
        return result
    
    @property
    def explicit_relationships(self) -> List[Dict[str, Any]]:
        """
        Backward compatibility property for explicit relationships.
        
        Returns:
            List of relationship dictionaries compatible with the old API
        """
        relationships = []
        for source_id, target_id, edge_data in self.graph.edges(data=True):
            # Extract original entity keys from node data
            source_data = self.graph.nodes[source_id]
            target_data = self.graph.nodes[target_id]
            
            source_key = source_data.get('_entity_key', 
                                       (source_data.get('type', ''), source_data.get('entity_id', '')))
            target_key = target_data.get('_entity_key', 
                                       (target_data.get('type', ''), target_data.get('entity_id', '')))
            
            relationships.append({
                'source': source_key,
                'target': target_key,
                'relation': edge_data.get('relation_type', '')
            })
        
        return relationships
    
    # Backward compatibility methods for legacy API
    def generate_graph_nodes(self) -> List[GraphNode]:
        """
        Backward compatibility method for legacy API.
        
        Returns:
            List of consolidated graph nodes
        """
        nodes, _ = self.consolidate()
        return nodes
    
    def generate_graph_relationships(self) -> List[GraphRelationship]:
        """
        Backward compatibility method for legacy API.
        
        Returns:
            List of consolidated graph relationships
        """
        _, relationships = self.consolidate()
        return relationships
    
    @property
    def relationships(self) -> List[GraphRelationship]:
        """
        Property accessor for relationships (backward compatibility).
        
        Returns:
            List of consolidated graph relationships
        """
        return self.generate_graph_relationships()