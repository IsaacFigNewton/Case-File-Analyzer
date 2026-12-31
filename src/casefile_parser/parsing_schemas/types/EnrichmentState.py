"""
EnrichmentState: the state passed between steps of an iterative LangGraph
parsing workflow.

It carries the document being parsed, the graph produced at each iteration,
the triplets, nodes and relationships accumulated so far, the step counter and
limit, the prompt for the next pass, and any error. The JSON and triplet
parsers extend it with their own fields (JSONEnrichmentState,
GraphEnrichmentState).
"""
from typing import List, Dict, Optional, Any, Union, TypedDict, Tuple
from dataclasses import dataclass
from .ParseDocument import ParseDocument

@dataclass
class EnrichmentState(TypedDict):
    """
    State schema for graph enrichment workflow.
    
    This TypedDict defines the structure of state that flows through
    the LangGraph workflow during iterative enrichment.
    
    Attributes:
        document: The preprocessed document text being parsed
        graphs: List of graph documents produced at each iteration
        accumulated_triplets: Running list of all discovered relationship triplets
        current_step: Current iteration number in the enrichment process
        max_steps: Maximum number of enrichment iterations allowed
        combined_nodes: Merged dictionary of all discovered nodes by ID
        combined_relationships: Merged dictionary of all discovered relationships
        enriched_prompt: Context-enriched prompt for next iteration
        error: Error message if any step fails
    """
    document: str
    graphs: List[ParseDocument]
    accumulated_triplets: List[Dict[str, Any]]
    current_step: int
    max_steps: int
    combined_nodes: Dict[str, Any]
    combined_relationships: Dict[str, Any]
    enriched_prompt: Optional[str]
    error: Optional[str]