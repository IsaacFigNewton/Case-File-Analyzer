"""
Interface for LangGraph-based iterative graph enrichment parser.

This interface defines the contract for parsers that use LangGraph to orchestrate
iterative enrichment workflows for knowledge graph extraction.
"""

import logging
from typing import List, Dict, Optional, Any, Union, TypedDict, Tuple
from pathlib import Path
import pandas as pd
from abc import ABC, abstractmethod

from langgraph.graph import StateGraph

from ..parsing_schemas.types import *
from ..parsing_schemas.triplet_parser.types import *
from ..LLMProviderManager import LLMProviderManager
from ..preprocessing.TextPreprocessor import TextPreprocessor


class ILangGraphParser(ABC):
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
            schema_path = Path(__file__).parent.parent / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
            
        if isinstance(schema_path, pd.DataFrame):
            return schema_path
        elif isinstance(schema_path, (str, Path)):
            schema_path = Path(schema_path)
            if not schema_path.exists():
                suggested_path = Path(__file__).parent.parent / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
                raise FileNotFoundError(
                    f"Schema file not found at {schema_path}. "
                    f"Try checking: {suggested_path}"
                )
            return pd.read_csv(schema_path)
        else:
            raise ValueError(f"Invalid schema type: {type(schema_path)}")
    
    @staticmethod
    @abstractmethod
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
        pass
    
    @abstractmethod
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
        pass
    
    @abstractmethod
    def _preprocess_document(self, state: EnrichmentState) -> EnrichmentState:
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
        pass
    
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
    
    @abstractmethod
    def _merge_graphs(self, state: EnrichmentState) -> EnrichmentState:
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
        pass
    
    @abstractmethod
    def _should_continue(self, state: EnrichmentState) -> str:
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
        pass
    
    @abstractmethod
    def _finalize_graph(self, state: EnrichmentState) -> EnrichmentState:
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
        pass
    
    @abstractmethod
    def parse(self, 
             document: str, 
             max_steps: Optional[int] = None,
             thread_id: str = "default") -> Optional[ParseDocument]:
        """
        Parse a document using iterative graph enrichment.
        
        This is the main entry point for parsing a single document. It initializes
        the workflow state and executes the enrichment pipeline.
        
        Args:
            document: Text content to parse into a knowledge graph
            max_steps: Override default max enrichment steps for this parse.
                      If None, uses self.max_enrichment_steps
            thread_id: Unique identifier for this parsing session, enables
                      checkpointing and workflow resumption
        
        Returns:
            ParseDocument: Final enriched graph document with nodes, relationships,
                          source text, and metadata. Returns None if parsing fails.
        
        Example:
            >>> parser = LangGraphParser(schema_path="schema.csv")
            >>> result = parser.parse("John works at Acme Corp.")
            >>> print(f"Found {len(result.data['nodes'])} nodes")
        """
        pass
    
    @abstractmethod
    def parse_batch(self, 
                   documents: List[str],
                   max_steps: Optional[int] = None) -> List[Optional[ParseDocument]]:
        """
        Parse multiple documents in batch.
        
        This method processes multiple documents sequentially, each with its own
        workflow execution and thread ID.
        
        Args:
            documents: List of document texts to parse
            max_steps: Override default max enrichment steps for all documents.
                      If None, uses self.max_enrichment_steps
        
        Returns:
            List[Optional[ParseDocument]]: List of parsed graphs, with None
                                          for any documents that failed to parse
        
        Example:
            >>> docs = ["Doc 1 text", "Doc 2 text", "Doc 3 text"]
            >>> results = parser.parse_batch(docs, max_steps=5)
            >>> successful = [r for r in results if r is not None]
        """
        pass
    
    @abstractmethod
    def get_workflow_visualization(self) -> str:
        """
        Get a Mermaid diagram of the workflow.
        
        This utility generates a visual representation of the LangGraph workflow
        showing nodes and edges in Mermaid diagram format.
        
        Returns:
            str: Mermaid diagram code that can be rendered to visualize
                 the workflow structure
        
        Example:
            >>> mermaid_code = parser.get_workflow_visualization()
            >>> print(mermaid_code)  # Can be rendered in Mermaid-compatible viewers
        """
        pass
    
    @abstractmethod
    def get_parsing_capabilities(self) -> Dict[str, Any]:
        """
        Get parser capabilities and configuration.
        
        This utility returns information about the parser's current configuration
        and capabilities for introspection and debugging.
        
        Returns:
            Dict containing:
                - available_providers: List of available LLM providers
                - max_enrichment_steps: Maximum iteration count
                - schema_loaded: Boolean indicating if schema is loaded
                - allowed_nodes: List of valid node types from schema
                - allowed_relationships: List of valid relationship triplets
                - model_config: Current model configuration dict
        
        Example:
            >>> caps = parser.get_parsing_capabilities()
            >>> print(f"Max steps: {caps['max_enrichment_steps']}")
        """
        pass
    
    # Utility method signatures
    
    @abstractmethod
    def _convert_to_graph_document(self, langchain_graph) -> ParseDocument:
        """
        Convert LangChain graph document to ParseDocument format.
        
        This utility transforms the graph structure from LangChain's format
        to the internal ParseDocument format used by this parser.
        
        Args:
            langchain_graph: Graph document from LangChain's LLMGraphTransformer
        
        Returns:
            ParseDocument: Converted graph in internal format with:
                          - List of GraphNode objects
                          - List of GraphRelationship objects
                          - Empty source_text (filled later)
                          - Empty metadata (filled later)
        """
        pass