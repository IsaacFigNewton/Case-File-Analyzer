# Case File Parser Interfaces

This folder contains the abstract base classes and interfaces that define the contracts for different types of parsers in the Case File Analysis system. These interfaces establish the foundation for LangGraph-based iterative enrichment workflows for knowledge graph extraction.

## Overview

The interfaces in this folder implement a modern parser architecture that focuses on graph-based extraction with iterative enrichment capabilities. The system is built around LangGraph's state management framework to progressively build knowledge graphs through multiple extraction passes, each enriched with context from previous discoveries.

### Key Features

- **Iterative Enrichment**: Multiple extraction passes with each iteration building upon previous discoveries
- **State Management**: LangGraph workflow orchestration with automatic state transitions
- **Schema-Driven Extraction**: Constrained extraction based on predefined node and relationship types
- **Graph Merging & Deduplication**: Automatic consolidation of discoveries across iterations
- **Checkpointing Support**: Resumable workflows for long-running operations
- **Error Handling**: Robust error management throughout the extraction pipeline

## Architecture

```
interfaces/
├── __init__.py                          # Package initialization (empty)
├── ILangGraphParser.py                  # Base LangGraph parser interface
├── json_parser/
│   ├── __init__.py                      # JSON parser package exports
│   └── IJSONParser.py                   # JSON-specific parser interface
└── triplet_parser/
    ├── __init__.py                      # Triplet parser package exports
    └── ITripletParser.py                # Triplet-specific parser interface
```

## Interface Hierarchy

```
ILangGraphParser (abstract)
├── IJSONParser (abstract)
└── ITripletParser (concrete implementation)
```

## Core Interfaces

### ILangGraphParser

**File**: `ILangGraphParser.py`

The foundational abstract base class for all LangGraph-based iterative enrichment parsers. This interface defines the core contract for parsers that use LangGraph to orchestrate iterative enrichment workflows.

#### Key Responsibilities

- **Workflow Management**: Defines the LangGraph workflow structure and state transitions
- **Schema Handling**: Loading and parsing of graph schemas that constrain extraction
- **Component Integration**: Coordination of LLM providers, text preprocessors, and other components
- **Lifecycle Management**: Full parsing lifecycle from initialization to finalization

#### Core Methods

##### Initialization
```python
def __init__(self,
             llm_provider_manager: Optional[LLMProviderManager] = None,
             schema_path: Optional[Union[pd.DataFrame, str, Path]] = None,
             text_preprocessor: Optional[TextPreprocessor] = None,
             model_config: Optional[Dict[str, Any]] = None,
             max_enrichment_steps: int = 3)
```

Sets up all components needed for iterative graph extraction, including schema loading, LLM provider initialization, and LangGraph workflow building.

##### Schema Management
```python
@staticmethod
@abstractmethod
def _parse_schema(schema_df: pd.DataFrame) -> Tuple[List[str], List[Tuple[str, str, str]]]
```

Processes schema DataFrame to extract allowed node types and relationship triplets that constrain graph extraction.

##### Workflow Construction
```python
@abstractmethod
def _build_workflow(self) -> StateGraph
```

Constructs the LangGraph workflow with nodes for document preprocessing, initial extraction, iterative extraction, graph merging, and finalization.

##### Workflow Nodes
- `_preprocess_document()`: Clean and prepare document text
- `_initial_extraction()`: First extraction pass without context
- `_iterative_extraction()`: Context-enriched extraction passes
- `_merge_graphs()`: Combine discoveries with deduplication
- `_finalize_graph()`: Create final consolidated graph
- `_should_continue()`: Conditional logic for iteration control

##### Main Entry Points
```python
@abstractmethod
def parse(self, document: str, max_steps: Optional[int] = None, thread_id: str = "default") -> Optional[ParseDocument]

@abstractmethod
def parse_batch(self, documents: List[str], max_steps: Optional[int] = None) -> List[Optional[ParseDocument]]
```

Primary methods for single document and batch processing.

##### Utility Methods
- `get_workflow_visualization()`: Generate Mermaid diagram of workflow
- `get_parsing_capabilities()`: Return parser configuration and capabilities
- `_convert_to_graph_document()`: Transform between graph formats

#### State Management

The interface uses `EnrichmentState` TypedDict for workflow state management:

```python
class EnrichmentState(TypedDict):
    document: str                           # Preprocessed document text
    graphs: List[ParseDocument]             # Graphs from each iteration
    accumulated_triplets: List[Dict]        # All discovered triplets
    current_step: int                       # Current iteration number
    max_steps: int                          # Maximum iterations allowed
    combined_nodes: Dict[str, Any]          # Merged nodes by ID
    combined_relationships: Dict[str, Any]  # Merged relationships
    enriched_prompt: Optional[str]          # Context-enriched prompt
    error: Optional[str]                    # Error messages
```

### IJSONParser

**File**: `json_parser/IJSONParser.py`

Extends `ILangGraphParser` to provide a JSON-specific parser interface. This interface inherits all functionality from the base class while potentially adding JSON-specific processing capabilities.

#### Key Features

- Inherits complete LangGraph workflow functionality
- Maintains same initialization parameters and workflow structure
- Designed for JSON document processing workflows
- Preserves all abstract methods requiring implementation

#### Implementation Notes

Currently acts as a specialized variant of `ILangGraphParser` with identical method signatures. Future implementations may add JSON-specific processing logic, validation, or output formatting.

### ITripletParser

**File**: `triplet_parser/ITripletParser.py`

A concrete implementation of `ILangGraphParser` that provides complete functionality for triplet-based knowledge graph extraction. This is the most complete interface in the hierarchy.

#### Key Features

- **Complete Schema Implementation**: Fully implements `_parse_schema()` method
- **Full Workflow Implementation**: Provides concrete `_build_workflow()` method
- **Graph Merging**: Complete implementation of graph merging and deduplication
- **State Management**: Uses `GraphEnrichmentState` for enhanced type safety

#### Concrete Implementations

##### Schema Parsing
```python
@staticmethod
def _parse_schema(schema_df: pd.DataFrame) -> Tuple[List[str], List[Tuple[str, str, str]]]:
    allowed_nodes = list(set(
        schema_df['source_node_type'].unique().tolist() +
        schema_df['target_node_type'].unique().tolist()
    ))

    allowed_relationships = [
        (row['source_node_type'], row['relation_type'], row['target_node_type'])
        for _, row in schema_df.iterrows()
    ]

    return allowed_nodes, allowed_relationships
```

##### Workflow Construction
```python
def _build_workflow(self) -> StateGraph:
    workflow = StateGraph(GraphEnrichmentState)

    # Add workflow nodes
    workflow.add_node("preprocess", self._preprocess_document)
    workflow.add_node("initial_extraction", self._initial_extraction)
    workflow.add_node("iterative_extraction", self._iterative_extraction)
    workflow.add_node("merge_graphs", self._merge_graphs)
    workflow.add_node("finalize", self._finalize_graph)

    # Define workflow edges and conditional logic
    workflow.set_entry_point("preprocess")
    workflow.add_edge("preprocess", "initial_extraction")
    workflow.add_edge("initial_extraction", "iterative_extraction")
    workflow.add_edge("iterative_extraction", "merge_graphs")
    workflow.add_conditional_edges("merge_graphs", self._should_continue, {
        "continue": "iterative_extraction",
        "finish": "finalize"
    })
    workflow.add_edge("finalize", END)

    return workflow
```

##### Graph Merging
```python
def _merge_graphs(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
    # Merge nodes with property updates for existing nodes
    for node in latest_graph.data.get('nodes', []):
        if node.id in state["combined_nodes"]:
            existing = state["combined_nodes"][node.id]
            existing.properties.update(node.properties)
        else:
            state["combined_nodes"][node.id] = node

    # Merge relationships with deduplication
    for rel in latest_graph.data.get('relationships', []):
        state["combined_relationships"].add(rel)
```

##### Enhanced State Management

Uses `GraphEnrichmentState` which extends the base `EnrichmentState` with stronger typing:

```python
class GraphEnrichmentState(EnrichmentState):
    document: str
    graphs: List[GraphParseDocument]        # Strongly typed graph documents
    current_step: int
    max_steps: int
    combined_nodes: Dict[str, GraphNode]    # Strongly typed nodes
    combined_relationships: Set[GraphRelationship]  # Strongly typed relationships
    error: Optional[str]
```

#### Utility Methods

- `_convert_to_graph_document()`: Convert LangChain GraphDocument to GraphParseDocument
- `_graph_to_triplets_list()`: Extract triplet dictionaries from graph documents
- `get_workflow_visualization()`: Generate Mermaid workflow diagrams
- `get_parsing_capabilities()`: Return detailed parser capabilities

## Implementation Requirements

### For New Parser Implementations

When implementing a new parser based on these interfaces:

1. **Choose Your Base**: Extend `ILangGraphParser` for maximum flexibility or `ITripletParser` for triplet-based workflows

2. **Implement Abstract Methods**:
   - `_initial_extraction()`: Core extraction logic without context
   - `_iterative_extraction()`: Context-enriched extraction logic
   - Any other abstract methods depending on chosen base class

3. **Configure Components**:
   - Provide appropriate `model_config` for your LLM
   - Implement schema loading for your domain
   - Configure text preprocessing as needed

4. **Handle State Management**:
   - Use appropriate state classes (`EnrichmentState` or `GraphEnrichmentState`)
   - Ensure proper error handling in all workflow nodes
   - Implement convergence detection in iteration logic

### Example Implementation Pattern

```python
from .interfaces.triplet_parser import ITripletParser

class MyCustomParser(ITripletParser):
    def _initial_extraction(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        # Implement your initial extraction logic
        try:
            # Extract graph using your method
            graph = self._extract_graph(state["document"])
            state["graphs"].append(graph)
            state["accumulated_triplets"].extend(self._graph_to_triplets_list(graph, 0))
        except Exception as e:
            state["error"] = f"Initial extraction failed: {e}"
        return state

    def _iterative_extraction(self, state: GraphEnrichmentState) -> GraphEnrichmentState:
        # Implement your context-enriched extraction logic
        try:
            context = self._build_context(state["accumulated_triplets"])
            enriched_graph = self._extract_with_context(state["document"], context)
            state["graphs"].append(enriched_graph)
            state["current_step"] += 1
        except Exception as e:
            state["error"] = f"Iterative extraction failed: {e}"
        return state
```

## Dependencies

### Core Dependencies
- **LangGraph**: State graph workflow orchestration
- **LangChain**: Graph document types and LLM integration
- **Pandas**: Schema loading and data manipulation
- **Pathlib**: File system operations
- **Typing**: Type annotations and validation

### Internal Dependencies
- `LLMProviderManager`: LLM provider abstraction and management
- `TextPreprocessor`: Document cleaning and preparation
- Schema types from `schemas.types` and `schemas.triplet_parser.types`
- Graph data structures (`GraphNode`, `GraphRelationship`, `GraphParseDocument`)

### Optional Dependencies
- `langgraph.checkpoint.memory.MemorySaver`: Workflow checkpointing (graceful fallback if unavailable)

## Usage Examples

### Basic Parser Usage

```python
from casefile_parser.interfaces.triplet_parser import ITripletParser

# Initialize with default configuration
parser = MyTripletParser(
    schema_path="path/to/schema.csv",
    max_enrichment_steps=5
)

# Parse a single document
result = parser.parse("John works at Acme Corp as a software engineer.")
print(f"Found {len(result.data['nodes'])} nodes and {len(result.data['relationships'])} relationships")

# Parse multiple documents
documents = ["Document 1...", "Document 2...", "Document 3..."]
results = parser.parse_batch(documents)
successful_results = [r for r in results if r is not None]
```

### Advanced Configuration

```python
# Custom model configuration
model_config = {
    # A model_mappings key in config/provider_config.json; omit to use its "default_model"
    "model_id": "global.anthropic.claude-sonnet-5-6",
    "max_tokens": 8192
}

# Custom components
custom_preprocessor = MyTextPreprocessor()
custom_llm_manager = MyLLMProviderManager(**model_config)

parser = MyTripletParser(
    llm_provider_manager=custom_llm_manager,
    text_preprocessor=custom_preprocessor,
    max_enrichment_steps=10
)

# Parse with custom thread ID for checkpointing
result = parser.parse(document, thread_id="custom_session_123")
```

### Workflow Visualization

```python
# Generate Mermaid diagram
mermaid_code = parser.get_workflow_visualization()
print(mermaid_code)

# Check parser capabilities
capabilities = parser.get_parsing_capabilities()
print(f"Available providers: {capabilities['available_providers']}")
print(f"Schema loaded: {capabilities['schema_loaded']}")
print(f"Max steps: {capabilities['max_enrichment_steps']}")
```

## Error Handling

The interfaces provide comprehensive error handling throughout the workflow:

- **Initialization Errors**: Schema loading failures, invalid configurations
- **Preprocessing Errors**: Document cleaning and validation failures
- **Extraction Errors**: LLM processing failures, parsing errors
- **Merging Errors**: Graph combination and deduplication failures
- **Workflow Errors**: State management and transition failures

All errors are captured in the workflow state and logged appropriately, allowing for graceful degradation and debugging.

## Best Practices

1. **Always check for errors** in workflow state before proceeding
2. **Use appropriate logging** throughout your implementation
3. **Implement proper convergence detection** to avoid infinite loops
4. **Handle schema validation** early in the initialization process
5. **Provide meaningful error messages** for debugging
6. **Use type hints consistently** for better IDE support and validation
7. **Test with various document types** to ensure robustness
8. **Monitor performance** especially for batch processing operations

## Future Extensions

The interface architecture is designed to support future enhancements:

- **Multi-modal parsing**: Extension for image, audio, or video content
- **Distributed processing**: Support for parallel document processing
- **Custom schema formats**: Beyond CSV schema definitions
- **Advanced convergence detection**: Machine learning-based stopping criteria
- **Graph quality metrics**: Automated assessment of extraction quality
- **Interactive refinement**: Human-in-the-loop improvement workflows