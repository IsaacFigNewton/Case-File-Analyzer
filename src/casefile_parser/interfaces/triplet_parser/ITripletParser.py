
"""
Interface for LangGraph-based iterative graph enrichment parser.

This interface defines the contract for parsers that use LangGraph to orchestrate
iterative enrichment workflows for knowledge graph extraction.
"""

import logging
from typing import List, Dict, Optional, Any, Union, TypedDict, Tuple
from pathlib import Path
import pandas as pd
from abc import abstractmethod

from langgraph.graph import StateGraph, END
from langchain_community.graphs.graph_document import GraphDocument

from ...parsing_schemas.types import *
from ...parsing_schemas.triplet_parser.types import *
from ...LLMProviderManager import LLMProviderManager
from ...preprocessing.TextPreprocessor import TextPreprocessor

from ..ILangGraphParser import ILangGraphParser

class ITripletParser(ILangGraphParser):
    """
    Interface for parsers using LangGraph for iterative knowledge graph enrichment.
    
    This interface defines a modern parser that focuses exclusively on graph-based
    extraction with iterative enrichment capabilities powered by LangGraph's state
    management. The parser progressively builds a knowledge graph through multiple
    passes, each enriched with context from previous discoveries.
    
    Key Features:
        - Iterative enrichment through multiple extraction passes
        - State management via LangGraph workflow orchestration
        - Schema-driven extraction with allowed nodes and relationships
        - Automatic graph merging and deduplication
        - Checkpointing support for resumable workflows
    """
    
    def __init__(self,
                 llm_provider_manager: Optional[LLMProviderManager] = None,
                 schema_path: Optional[Union[pd.DataFrame, str, Path]] = None,
                 text_preprocessor: Optional[TextPreprocessor] = None,
                 model_config: Optional[Dict[str, Any]] = None,
                 max_enrichment_steps: int = 3):
        """
        Initialize the LangGraph-based parser.
        
        This method sets up all components needed for iterative graph extraction,
        including loading the schema, initializing the LLM provider, and building
        the LangGraph workflow.
        
        Args:
            llm_provider_manager: Manager for LLM provider instances. If None,
                                creates a new one with model_config
            schema_path: Path to CSV schema file, DataFrame, or None to use default.
                        Schema defines allowed nodes and relationships
            text_preprocessor: Instance for preprocessing text before extraction.
                             If None, creates default TextPreprocessor
            model_config: Configuration dict for the LLM model, including:
                         - model_id: Model identifier from provider_config.json (optional;
                           defaults to its "default_model")
                         - temperature: Sampling temperature, used by OpenAI and Cohere only
                           (Claude models reject non-default sampling parameters)
                         - max_tokens: Maximum tokens for generation (optional;
                           defaults to provider_config.json's default_parameters)
            max_enrichment_steps: Maximum number of iterative enrichment passes
        """
        self.logger = logging.getLogger(__name__)
        
        # Initialize model configuration
        # Empty: LLMProviderManager takes its defaults from provider_config.json
        self.model_config = model_config or {}
        
        # Initialize components
        self.llm_provider_manager = llm_provider_manager or LLMProviderManager(**self.model_config)
        self.text_preprocessor = text_preprocessor or TextPreprocessor()
        self.max_enrichment_steps = max_enrichment_steps
        
        # Load schema
        self.schema = self._load_schema(schema_path)
        self.allowed_nodes, self.allowed_relationships = self._parse_schema(self.schema)
        
        # Build the LangGraph workflow
        self.workflow = self._build_workflow()
        # Compile workflow with checkpointer if available
        try:
            from langgraph.checkpoint.memory import MemorySaver
        except ImportError:
            try:
                from langgraph.checkpoint import MemorySaver
            except ImportError:
                MemorySaver = None
        
        if MemorySaver is not None:
            self.app = self.workflow.compile(checkpointer=MemorySaver())
        else:
            self.app = self.workflow.compile()
        
        self.logger.info(f"LangGraphParser initialized with max {max_enrichment_steps} enrichment steps")
    
    def _load_schema(self, schema_path: Optional[Union[pd.DataFrame, str, Path]]) -> pd.DataFrame:
        """
        Load and validate the graph schema.
        
        This method handles loading the schema from various sources (DataFrame,
        file path, or default location) and validates it exists.
        
        Args:
            schema_path: Schema source - can be DataFrame, path string, Path object,
                        or None to use default schema location
        
        Returns:
            pd.DataFrame: Loaded schema with columns for source_node_type,
                         target_node_type, and relation_type
        
        Raises:
            FileNotFoundError: If schema file doesn't exist at specified path
            ValueError: If schema_path is an invalid type
        """
        if schema_path is None:
            schema_path = Path(__file__).parent.parent.parent / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
            
        if isinstance(schema_path, pd.DataFrame):
            return schema_path
        elif isinstance(schema_path, (str, Path)):
            schema_path = Path(schema_path)
            if not schema_path.exists():
                suggested_path = Path(__file__).parent.parent.parent / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
                raise FileNotFoundError(
                    f"Schema file not found at {schema_path}. "
                    f"Try checking: {suggested_path}"
                )
            return pd.read_csv(schema_path)
        else:
            raise ValueError(f"Invalid schema type: {type(schema_path)}")
    
    @staticmethod
    def _parse_schema(schema_df: pd.DataFrame) -> Tuple[List[str], List[Tuple[str, str, str]]]:
        """
        Parse schema DataFrame to extract allowed nodes and relationships.
        
        This method processes the schema to create lists of valid node types
        and relationship triplets that constrain the graph extraction.
        
        Args:
            schema_df: DataFrame with schema definition containing columns:
                      - source_node_type: Type of source node
                      - relation_type: Type of relationship
                      - target_node_type: Type of target node
        
        Returns:
            Tuple containing:
                - List of allowed node type strings
                - List of allowed relationship triplets (source, relation, target)
        """
        allowed_nodes = list(set(
            schema_df['source_node_type'].unique().tolist() + 
            schema_df['target_node_type'].unique().tolist()
        ))
        
        # Extract allowed relationships
        allowed_relationships = [
            (
                row['source_node_type'],
                row['relation_type'],
                row['target_node_type']
            ) 
            for _, row in schema_df.iterrows()
        ]
        
        return allowed_nodes, allowed_relationships
    

    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow for iterative enrichment.
        
        This method constructs the state graph that orchestrates the iterative
        enrichment process. The workflow should include nodes for:
        - Document preprocessing
        - Initial extraction (without context)
        - Context enrichment
        - Iterative extraction (with enriched context)
        - Graph merging
        - Finalization
        
        The workflow uses conditional edges to determine whether to continue
        enrichment or finalize based on convergence criteria.
        
        Returns:
            StateGraph: Configured workflow with all nodes and edges defined
        """
        workflow = StateGraph(GraphEnrichmentState)
        
        # Add nodes
        workflow.add_node("preprocess", self._preprocess_document)
        workflow.add_node("initial_extraction", self._initial_extraction)
        workflow.add_node("iterative_extraction", self._iterative_extraction)
        workflow.add_node("merge_graphs", self._merge_graphs)
        workflow.add_node("finalize", self._finalize_graph)
        
        # Define edges
        workflow.set_entry_point("preprocess")
        workflow.add_edge("preprocess", "initial_extraction")
        workflow.add_edge("initial_extraction", "iterative_extraction")
        workflow.add_edge("iterative_extraction", "merge_graphs")
        workflow.add_conditional_edges(
            "merge_graphs",
            self._should_continue,
            {
                "continue": "iterative_extraction",
                "finish": "finalize"
            }
        )
        workflow.add_edge("finalize", END)
        
        return workflow
    

    def _preprocess_document(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        """
        Preprocess the input document.
        
        This node cleans and prepares the document text for extraction,
        initializing the state for the workflow.
        
        Args:
            state: Current workflow state with raw document text
        
        Returns:
            EnrichmentState: Updated state with:
                - Cleaned document text
                - Initialized empty graphs list
                - Reset step counter
                - Initialized accumulation structures
        
        Side Effects:
            - Updates state["document"] with preprocessed text
            - Initializes state["graphs"] as empty list
            - Sets state["current_step"] to 0
            - May set state["error"] if preprocessing fails
        """
        try:
            cleaned_doc = self.text_preprocessor(state["document"])
            state["document"] = cleaned_doc
            state["graphs"] = []
            state["accumulated_triplets"] = []
            state["current_step"] = 0
            state["combined_nodes"] = {}
            state["combined_relationships"] = set()
            self.logger.info("Document preprocessed successfully")
        except Exception as e:
            state["error"] = f"Preprocessing failed: {e}"
            self.logger.error(state["error"])
        return state
    

    @abstractmethod
    def _initial_extraction(self, state: EnrichmentState) -> EnrichmentState:
        """
        Perform initial graph extraction without context.
        
        This node performs the first extraction pass on the document without
        any enrichment context, establishing the baseline graph.
        
        Args:
            state: Workflow state with preprocessed document
        
        Returns:
            EnrichmentState: Updated state with:
                - Initial graph in state["graphs"]
                - Populated accumulated_triplets
                - Initialized combined_nodes and combined_relationships
        
        Side Effects:
            - Appends initial ParseDocument to state["graphs"]
            - Populates state["accumulated_triplets"] with initial discoveries
            - Initializes state["combined_nodes"] and state["combined_relationships"]
            - May set state["error"] if extraction fails
        """
        pass
        
    @abstractmethod
    def _iterative_extraction(self, state: EnrichmentState) -> EnrichmentState:
        """
        Perform extraction with enriched context.
        
        This node performs additional extraction passes using the context-enriched
        prompt to discover relationships not found in previous iterations.
        
        Args:
            state: Workflow state with enriched prompt and document
        
        Returns:
            EnrichmentState: Updated state with:
                - New graph appended to state["graphs"]
                - Extended accumulated_triplets with new discoveries
        
        Side Effects:
            - Appends new ParseDocument to state["graphs"]
            - Extends state["accumulated_triplets"] with new triplets
            - May set state["error"] if extraction fails
        """
        pass
    
    def _merge_graphs(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        """
        Merge the latest graph with accumulated results.
        
        This node combines nodes and relationships from the latest extraction
        with the accumulated graph, handling deduplication and property merging.
        
        Args:
            state: Workflow state with latest graph and accumulated results
        
        Returns:
            EnrichmentState: Updated state with:
                - Merged nodes in state["combined_nodes"]
                - Merged relationships in state["combined_relationships"]
        
        Side Effects:
            - Updates existing nodes with new properties
            - Adds new unique nodes and relationships
            - May set state["error"] if merging fails
        """
        if not state["graphs"]:
            return state
            
        try:
            latest_graph = state["graphs"][-1]
            
            # Merge nodes
            for node in latest_graph.data.get('nodes', []):
                if isinstance(node, GraphNode):
                    if node.id in state["combined_nodes"]:
                        # Update properties for existing nodes
                        existing = state["combined_nodes"][node.id]
                        existing.properties.update(node.properties)
                    else:
                        state["combined_nodes"][node.id] = node
            
            # Merge relationships (avoid duplicates)
            for rel in latest_graph.data.get('relationships', []):
                if isinstance(rel, GraphRelationship):
                    state["combined_relationships"].add(rel)
                    
            self.logger.info(f"Merged graphs: {len(state['combined_nodes'])} total nodes, "
                           f"{len(state['combined_relationships'])} total relationships")
                           
        except Exception as e:
            state["error"] = f"Graph merging failed: {e}"
            self.logger.error(state["error"])
            
        return state
    
    
    def _should_continue(self, state: GraphEnrichmentState) -> str:
        """
        Determine whether to continue enrichment or finalize.
        
        This conditional edge function evaluates stopping criteria including:
        - Maximum step count reached
        - Error encountered
        - Convergence (no new discoveries)
        
        Args:
            state: Current workflow state
        
        Returns:
            str: Either "continue" to proceed with another iteration
                 or "finish" to finalize the graph
        """
        # Check for errors
        if state.get("error"):
            return "finish"
            
        # Check step count
        if state["current_step"] >= state["max_steps"]:
            self.logger.info(f"Reached maximum steps ({state['max_steps']})")
            return "finish"
            
        # Check for convergence (no new discoveries in last step)
        if len(state["graphs"]) > 1:
            latest_graph = state["graphs"][-1]
            if not latest_graph.data.get('nodes', []) and not latest_graph.data.get('relationships', []):
                self.logger.info("Convergence detected - no new discoveries")
                return "finish"
                
        return "continue"
    
    
    def _finalize_graph(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        """
        Create final enriched graph document.
        
        This terminal node consolidates all accumulated nodes and relationships
        into a final ParseDocument with complete metadata about the enrichment
        process.
        
        Args:
            state: Workflow state with combined graph components
        
        Returns:
            EnrichmentState: Final state with:
                - Single consolidated ParseDocument in state["graphs"]
                - Complete metadata about enrichment process
        
        Side Effects:
            - Replaces state["graphs"] with single final ParseDocument
            - Adds enrichment metadata (steps, counts, method)
            - May set state["error"] if finalization fails
        """
        try:
            final_graph = GraphParseDocument(
                source_text=state["document"],
                data={
                    "nodes": list(state["combined_nodes"].values()),
                    "relationships": list(state["combined_relationships"])
                },
                metadata={
                    'inference_steps_completed': state["current_step"],
                    'total_triplets': len(state["accumulated_triplets"]),
                    'enrichment_method': 'langgraph_iterative',
                    'final_node_count': len(state["combined_nodes"]),
                    'final_relationship_count': len(state["combined_relationships"])
                }
            )
            
            # Replace graphs list with just the final graph
            state["graphs"] = [final_graph]
            
            self.logger.info(f"Finalized graph with {len(final_graph.data.get('nodes', []))} nodes, "
                           f"{len(final_graph.data.get('relationships', []))} relationships")
                           
        except Exception as e:
            state["error"] = f"Finalization failed: {e}"
            self.logger.error(state["error"])
            
        return state
    

    def parse(self, 
             document: str,
             thread_id: str = "default") -> Optional[GraphParseDocument]:
        """
        Parse a document using iterative graph enrichment.
        
        This is the main entry point for parsing a single document. It initializes
        the workflow state and executes the enrichment pipeline.
        
        Args:
            document: Text content to parse into a knowledge graph
            thread_id: Unique identifier for this parsing session, enables
                      checkpointing and workflow resumption
        
        Returns:
            GraphParseDocument: Final enriched graph document with nodes, relationships,
                          source text, and metadata. Returns None if parsing fails.
        
        Example:
            >>> parser = LangGraphParser(schema_path="schema.csv")
            >>> result = parser.parse("John works at Acme Corp.")
            >>> print(f"Found {len(result.data['nodes'])} nodes")
        """
        # Initialize state
        initial_state = GraphEnrichmentState(
            document=document,
            graphs=list(),
            current_step=0,
            max_steps=self.max_enrichment_steps,
            combined_nodes=dict(),
            combined_relationships=set(),
            error=None
        )
        
        try:
            # Run the workflow
            config = {"configurable": {"thread_id": thread_id}}
            final_state = self.app.invoke(initial_state, config)
            
            # Check for errors
            if final_state.get("error"):
                self.logger.error(f"Parsing failed: {final_state['error']}")
                return None
                
            # Return the final graph
            if final_state["graphs"]:
                return final_state["graphs"][0]
            else:
                self.logger.warning("No graph produced")
                return None
                
        except Exception as e:
            self.logger.error(f"Workflow execution failed: {e}")
            return None
    

    def parse_batch(self, 
            documents: List[str],
        ) -> List[Optional[GraphParseDocument]]:
        """
        Parse multiple documents in batch.
        
        Args:
            documents: List of documents to parse
            max_steps: Override default max enrichment steps
            
        Returns:
            List of GraphParseDocuments (None for failed parses)
        """
        results = []
        for i, doc in enumerate(documents):
            self.logger.info(f"Parsing document {i+1}/{len(documents)}")
            result = self.parse(
                doc,
                thread_id=f"batch_{i}"
            )
            results.append(result)
        return results
    
    def get_workflow_visualization(self) -> str:
        """Get a Mermaid diagram of the workflow."""
        return self.app.get_graph().draw_mermaid()
    
    def get_parsing_capabilities(self) -> Dict[str, Any]:
        """Get parser capabilities and configuration."""
        return {
            'available_providers': self.llm_provider_manager.get_available_providers(),
            'max_enrichment_steps': self.max_enrichment_steps,
            'schema_loaded': self.schema is not None,
            'allowed_nodes': self.allowed_nodes,
            'allowed_relationships': self.allowed_relationships,
            'model_config': self.model_config
        }
    
    # Utility methods
    
    def _convert_to_graph_document(self, langchain_graph: GraphDocument) -> GraphParseDocument:
        """
        Convert LangChain GraphDocument to GraphParseDocument format.
        
        This utility transforms the graph structure from LangChain's format
        to the internal GraphParseDocument format used by this parser.
        
        Args:
            langchain_graph: GraphDocument from LangChain's LLMGraphTransformer
        
        Returns:
            GraphParseDocument: Converted graph in internal format with:
                          - List of GraphNode objects
                          - List of GraphRelationship objects
                          - Empty source_text (filled later)
                          - Empty metadata (filled later)
        """
        return GraphParseDocument(
            source_text="",
            data={
                "nodes": [
                    GraphNode(
                        id=str(node.id),
                        type=node.type,
                        properties=node.properties
                    )
                    for node in langchain_graph.nodes
                ],
                "relationships": [
                    GraphRelationship(
                        source_node=str(rel.source.id),
                        target_node=str(rel.target.id),
                        relation_type=rel.type,
                        properties=rel.properties
                    )
                    for rel in langchain_graph.relationships
                ],
            },
            metadata={}
        )
    
    def _graph_to_triplets_list(self, graph: GraphParseDocument, step: int) -> List[Dict[str, Any]]:
        """
        Convert GraphParseDocument to list of triplet dictionaries.
        
        This utility extracts relationship triplets from a graph document
        for accumulation and context building.
        
        Args:
            graph: GraphParseDocument containing nodes and relationships
            step: Current enrichment step number for tracking
        
        Returns:
            List[Dict]: List of triplet dictionaries, each containing:
                       - source_node: Source node ID
                       - relation_type: Relationship type
                       - target_node: Target node ID  
                       - step: Step number when discovered
        """
        triplets = []
        for rel in graph.data.get('relationships', []):
            if isinstance(rel, GraphRelationship):
                triplets.append({
                    'source_node': rel.source_node,
                    'relation_type': rel.relation_type,
                    'target_node': rel.target_node,
                    'step': step
                })
        return triplets