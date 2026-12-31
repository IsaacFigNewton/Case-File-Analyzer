# Case File Parser Library

This folder contains the parser implementations for processing case files into structured data formats. The library provides two distinct parsing approaches: JSON-based structured parsing and graph-based triplet extraction, each optimized for different use cases and analysis requirements.

## Overview

The parsers in this library are designed to extract structured information from unstructured case file text using Large Language Models (LLMs). They support multiple LLM providers, implement fallback mechanisms, and provide both immediate structured output and iterative graph enrichment capabilities.

### Key Features

- **Multi-Provider LLM Support**: AWS Bedrock, Anthropic Claude, OpenAI GPT, and Cohere
- **Automatic Fallback**: Intelligent provider switching on failures
- **Schema-Driven Extraction**: Configurable schemas for consistent output
- **Iterative Enrichment**: Progressive knowledge graph building
- **Batch Processing**: Efficient multi-document parsing
- **Error Handling**: Comprehensive error recovery and logging

## Parser Types

### JSON Parser (`json_parser/`)

The JSON parser extracts structured information from case files into a predefined JSON schema, ideal for immediate analysis and structured data requirements.

#### Key Components

**JSONParser.py**
- **Purpose**: Main parser class using LangChain with multiple LLM provider support
- **Input**: Raw case file text
- **Output**: Structured `CaseFile` objects with defined fields
- **Key Features**:
  - Multi-provider LLM support (AWS Bedrock, Anthropic, OpenAI, Cohere)
  - Intelligent provider fallback on failures
  - Automatic API key management from environment variables
  - Model mapping between different providers
  - Comprehensive error handling and retry logic

**Core Capabilities**:
```python
# Initialize with preferred provider
parser = JSONParser(
    model_id="global.anthropic.claude-sonnet-5-6",
    preferred_provider="anthropic",
    fallback_enabled=True
)

# Parse single document
result = parser.call_llm(document_text)

# Batch processing
results = parser.parse_case_files(dataframe, max_files=100)
```

#### Schema Integration

The JSON parser uses schemas from `src/casefile_parser/schemas/json_parser/`:
- **CaseFile**: Main document structure with entities, events, and metadata
- **Entity**: People, organizations, locations, and objects
- **Event**: Actions, incidents, and temporal occurrences
- **EventSequence**: Chronological event chains
- **Agents**: Actors and their roles in events
- **Motive**: Reasons and intentions behind actions

### Triplet Parser (`triplet_parser/`)

The triplet parser focuses on knowledge graph extraction using iterative enrichment through LangGraph workflows, ideal for relationship discovery and graph analysis.

#### Key Components

**TripletParser.py**
- **Purpose**: Modern LangGraph-based parser for iterative knowledge graph enrichment
- **Input**: Raw case file text
- **Output**: `GraphParseDocument` with nodes and relationships
- **Key Features**:
  - LangGraph workflow orchestration
  - Iterative enrichment with context accumulation
  - Schema-constrained node and relationship extraction
  - Automatic graph merging and deduplication
  - Checkpointing support for resumable workflows

**Core Workflow**:
```python
# Initialize with schema
parser = TripletParser(
    schema_path="CaseFileSchema.csv",
    max_enrichment_steps=3
)

# Parse with iterative enrichment
result = parser.parse(document_text, thread_id="case_123")

# Access graph components
nodes = result.data['nodes']
relationships = result.data['relationships']
```

#### LangGraph Workflow

The triplet parser implements a sophisticated workflow:

1. **Document Preprocessing**: Text cleaning and preparation
2. **Initial Extraction**: Baseline graph extraction without context
3. **Iterative Extraction**: Context-enriched extraction passes
4. **Graph Merging**: Consolidation of discoveries across iterations
5. **Finalization**: Creation of enriched final graph

## Interfaces and Architecture

### Base Interfaces

Both parsers implement clean interface contracts:

**ILangGraphParser** (`interfaces/ILangGraphParser.py`)
- Abstract base for LangGraph-based parsers
- Defines workflow orchestration methods
- Provides common utility functions

**ITripletParser** (`interfaces/triplet_parser/ITripletParser.py`)
- Specific interface for triplet extraction parsers
- Extends ILangGraphParser with graph-specific methods
- Implements schema loading and parsing logic

### Inheritance Hierarchy

```
ILangGraphParser (Abstract)
    └── ITripletParser (Abstract)
        └── TripletParser (Concrete)

JSONParser (Independent - uses composition pattern)
```

## Data Flow and Workflows

### JSON Parser Workflow

```
Raw Text → Preprocessing → LLM Call → JSON Validation → CaseFile Object
    ↓
Batch Processing → DataFrame → Storage → Analysis
```

### Triplet Parser Workflow

```
Raw Text → Preprocessing → Initial Graph → Iterative Enrichment → Final Graph
    ↓              ↓               ↓              ↓
Schema Loading → Graph Merge → Context Update → Relationship Discovery
```

## Schema System

### JSON Schema Structure

Located in `src/casefile_parser/schemas/json_parser/`:
- Hierarchical object definitions
- Pydantic-based validation
- Flexible field types (Stringlike, Listlike)
- Nested entity relationships

### Graph Schema Structure

Located in `src/casefile_parser/parsing_schemas/triplet_parser/`:
- **GraphNode**: Entities with types and properties
- **GraphRelationship**: Typed relationships between entities
- **GraphEnrichmentState**: Workflow state management
- **GraphParseDocument**: Final enriched graph container

## Usage Examples

### JSON Parsing Example

```python
from casefile_parser.parsers.json_parser import JSONParser

# Initialize parser
parser = JSONParser(
    model_id="global.anthropic.claude-sonnet-5-6",
    preferred_provider="anthropic"
)

# Parse case file
case_text = "Officer Smith responded to a robbery at 123 Main St..."
result = parser.call_llm(case_text)

# Access structured data
if result:
    print(f"Case ID: {result.case_id}")
    print(f"Events: {len(result.events)}")
    print(f"Entities: {len(result.entities)}")
```

### Graph Parsing Example

```python
from casefile_parser.parsers.triplet_parser import TripletParser

# Initialize parser with schema
parser = TripletParser(
    schema_path="schemas/CaseFileSchema.csv",
    max_enrichment_steps=3
)

# Parse with iterative enrichment
result = parser.parse(case_text, thread_id="case_001")

# Analyze graph structure
if result:
    nodes = result.data['nodes']
    relationships = result.data['relationships']

    print(f"Discovered {len(nodes)} entities")
    print(f"Found {len(relationships)} relationships")
    print(f"Enrichment steps: {result.metadata['inference_steps_completed']}")
```

### Batch Processing

```python
# JSON batch processing
df = parser.case_file_manager.load_casefiles(sample_size=50)
results = parser.parse_case_files(df[0], max_files=25)

# Graph batch processing
documents = ["Document 1 text", "Document 2 text"]
graph_results = parser.parse_batch(documents)
```

## Configuration and Environment

### Environment Variables

```bash
# API Keys
ANTHROPIC_API_KEY=your_anthropic_key
OPENAI_API_KEY=your_openai_key
COHERE_API_KEY=your_cohere_key

# AWS Configuration (for Bedrock)
AWS_PROFILE=your_profile
AWS_REGION=us-east-1
```

### Model Configuration

```python
model_config = {
    # A model_mappings key in config/provider_config.json; omit to use its "default_model"
    "model_id": "global.anthropic.claude-sonnet-5-6",
    "max_tokens": 4096,
    # No temperature/top_p/top_k: Claude models reject non-default sampling parameters
}
```

## Dependencies and Integration

### Core Dependencies

- **LangChain**: LLM integration and processing chains
- **LangGraph**: Workflow orchestration for iterative parsing
- **Pydantic**: Data validation and schema definitions
- **Pandas**: Data manipulation and batch processing
- **Boto3**: AWS Bedrock integration

### Provider-Specific Dependencies

```bash
# AWS Bedrock
pip install langchain-aws boto3

# Anthropic Claude
pip install langchain-anthropic

# OpenAI
pip install langchain-openai

# Cohere
pip install langchain-cohere
```

### Integration Points

- **CaseFileManager**: File loading and storage operations
- **TextPreprocessor**: Document cleaning and preparation
- **LLMProviderManager**: Provider selection and management
- **Schema System**: Validation and structure definitions

## Error Handling and Monitoring

### Error Recovery

Both parsers implement comprehensive error handling:
- Provider fallback on API failures
- Retry logic with exponential backoff
- Graceful degradation on partial failures
- Detailed error logging and reporting

### Monitoring and Diagnostics

```python
# Check provider status
status = parser.get_provider_status()
print(f"Active provider: {status['active_provider']}")

# Get parsing statistics
stats = parser.get_parsing_statistics(results)
print(f"Success rate: {stats['success_percentage']}")

# View workflow visualization (triplet parser)
mermaid_diagram = parser.get_workflow_visualization()
```

## Performance Considerations

### Optimization Strategies

- **Batch Processing**: Process multiple documents in single calls
- **Provider Selection**: Use fastest available provider
- **Schema Constraints**: Limit extraction scope for faster processing
- **Caching**: Leverage LLM provider caching when available

### Resource Management

- **Memory**: Efficient state management in iterative workflows
- **Rate Limiting**: Respect provider API limits
- **Concurrency**: Parallel processing for batch operations
- **Checkpointing**: Resume interrupted workflows

## Extending the Parsers

### Adding New Providers

```python
# Extend JSONParser with new provider
def _setup_new_provider_llm(self, api_key: str):
    self.llm = NewProviderChat(
        api_key=api_key,
        model=self._get_mapped_model_id("new_provider"),
        temperature=self.temperature
    )
```

### Custom Schema Development

```python
# Define new entity types
class CustomEntity(BaseModel):
    entity_type: str
    properties: Dict[str, Any]
    confidence: float

# Extend graph schema
custom_schema = pd.DataFrame({
    'source_node_type': ['Person', 'Organization'],
    'relation_type': ['EMPLOYED_BY', 'COLLABORATES_WITH'],
    'target_node_type': ['Organization', 'Person']
})
```

## Troubleshooting

### Common Issues

1. **Provider Authentication**: Ensure API keys are properly configured
2. **Schema Validation**: Verify schema files exist and are properly formatted
3. **Memory Issues**: Reduce batch sizes for large document sets
4. **Rate Limiting**: Implement delays between API calls

### Debug Mode

```python
# Enable detailed logging
import logging
logging.basicConfig(level=logging.DEBUG)

# Get comprehensive status
capabilities = parser.get_parsing_capabilities()
provider_status = parser.get_provider_status()
```

## Future Enhancements

### Planned Features

- **Streaming Processing**: Real-time document parsing
- **Multi-modal Support**: Image and document parsing
- **Advanced Caching**: Persistent result caching
- **Parallel Workflows**: Concurrent iterative enrichment
- **Custom Prompt Templates**: User-defined extraction patterns

This parser library provides a comprehensive foundation for case file analysis, supporting both immediate structured extraction and deep relationship discovery through iterative graph enrichment.