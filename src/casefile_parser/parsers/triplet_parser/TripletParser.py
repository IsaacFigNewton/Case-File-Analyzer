#!/usr/bin/env python3
"""
Refactored LangchainParser using LangGraph for iterative graph enrichment.

This module provides a modernized parser that uses:
- LangGraph for orchestrating iterative enrichment workflows
- Clean separation of concerns with state management
- Simplified architecture focused solely on graph-based parsing
"""

import logging
from typing import List, Dict, Optional, Any, Union, TypedDict, Tuple, Set
from pathlib import Path
import pandas as pd

from langchain_core.documents import Document
from langchain_experimental.graph_transformers import LLMGraphTransformer

from ...LLMProviderManager import LLMProviderManager
from ...preprocessing.TextPreprocessor import TextPreprocessor
from ...parsing_schemas.triplet_parser import TripletPromptTemplate
from ...parsing_schemas.triplet_parser.types import *
from ...interfaces.triplet_parser.ITripletParser import ITripletParser


class TripletParser(ITripletParser):
    """
    Modern parser using LangGraph for iterative knowledge graph enrichment.
    
    This parser focuses exclusively on graph-based extraction with iterative
    enrichment capabilities powered by LangGraph's state management.
    """
    
    def __init__(self,
            llm_provider_manager: Optional[LLMProviderManager] = None,
            schema_path: Optional[Union[pd.DataFrame, str, Path]] = None,
            text_preprocessor: Optional[TextPreprocessor] = None,
            model_config: Optional[Dict[str, Any]] = None,
            max_enrichment_steps: int = 2
        ):
        """
        Initialize the LangGraph-based parser.
        
        Args:
            llm_provider_manager: LLM provider manager instance
            schema_path: Path to schema file or DataFrame
            text_preprocessor: Text preprocessing instance
            model_config: Model configuration dict (model_id, temperature, etc.)
            max_enrichment_steps: Maximum enrichment iterations
        """
        super().__init__(
            llm_provider_manager=llm_provider_manager,
            schema_path=schema_path,
            text_preprocessor=text_preprocessor,
            model_config=model_config,
            max_enrichment_steps=max_enrichment_steps
        )
    
    
    def _initial_extraction(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        """Perform initial graph extraction without context."""
        try:
            llm = self.llm_provider_manager.get_provider()
            
            # Create initial transformer
            transformer = LLMGraphTransformer(
                llm=llm,
                allowed_nodes=self.allowed_nodes,
                allowed_relationships=self.allowed_relationships,
                node_properties=["type", "properties"],
                relationship_properties=["properties"]
            )
            
            # Extract initial graph
            graph_docs = transformer.convert_to_graph_documents([Document(page_content=state["document"])])
            
            if graph_docs:
                initial_graph = self._convert_to_graph_document(graph_docs[0])
                state["graphs"].append(initial_graph)
                
                # Initialize accumulation structures
                state["accumulated_triplets"] = self._graph_to_triplets_list(initial_graph, step=0)
                state["combined_nodes"] = {
                    node.id: node
                    for node in initial_graph.data.get('nodes', [])
                    if isinstance(node, GraphNode)
                }
                state["combined_relationships"] = {
                    rel
                    for rel in initial_graph.data.get('relationships', [])
                    if isinstance(rel, GraphRelationship)
                }
                
                self.logger.info(f"Initial extraction: {len(initial_graph.data.get('nodes', []))} nodes, "
                               f"{len(initial_graph.data.get('relationships', []))} relationships")
            else:
                self.logger.warning("Initial extraction produced no results")
                
        except Exception as e:
            state["error"] = f"Initial extraction failed: {e}"
            self.logger.error(state["error"])
            
        return state
    
    def _iterative_extraction(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        """Perform extraction with enriched context."""
        try:
            llm = self.llm_provider_manager.get_provider()
            
            transformer = LLMGraphTransformer(
                llm=llm,
                allowed_nodes=self.allowed_nodes,
                allowed_relationships=self.allowed_relationships,
                node_properties=["type", "properties"],
                relationship_properties=["properties"],
                prompt=TripletPromptTemplate(
                    format_instructions=state.get("enriched_prompt", ""),
                    prior_triplets=state["combined_relationships"],
                    text=state["document"],
                    do_enrichment=True
                )
            )
            
            # Extract with context
            graph_docs = transformer.convert_to_graph_documents([Document(page_content=state["document"])])
            
            if graph_docs:
                step_graph = self._convert_to_graph_document(graph_docs[0])
                state["graphs"].append(step_graph)
                
                # Update accumulated triplets
                step_triplets = self._graph_to_triplets_list(
                    step_graph, 
                    step=state["current_step"]
                )
                state["current_step"] += 1
                state["accumulated_triplets"].extend(step_triplets)  # Use extend instead of pd.concat
                
                self.logger.info(f"Step {state['current_step']}: "
                               f"+{len(step_graph.data.get('nodes', []))} nodes, "
                               f"+{len(step_graph.data.get('relationships', []))} relationships")
            else:
                self.logger.info(f"Step {state['current_step']} produced no new results")
                
        except Exception as e:
            state["error"] = f"Iterative extraction failed at step {state['current_step']}: {e}"
            self.logger.error(state["error"])
            
        return state
    

# Factory function for backward compatibility
def create_parser(schema_path: Optional[Union[pd.DataFrame, str, Path]] = None,
                 **kwargs) -> TripletParser:
    """
    Create a LangGraph-based parser instance.
    
    Args:
        schema_path: Path to schema file or DataFrame
        **kwargs: Additional configuration options
        
    Returns:
        Configured LangGraphParser instance
    """
    return TripletParser(schema_path=schema_path, **kwargs)