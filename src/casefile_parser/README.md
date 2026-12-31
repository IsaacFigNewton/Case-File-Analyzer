# Case File Parser

A comprehensive Python library for parsing and analyzing case file documents using Large Language Models (LLMs). The library supports multiple parsing strategies, from structured JSON extraction to iterative knowledge graph construction, enabling flexible analysis of unstructured case file data.

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Package Structure](#package-structure)
- [Core Components](#core-components)
- [Parser Types](#parser-types)
- [Data Flow](#data-flow)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Usage Examples](#usage-examples)
- [API Reference](#api-reference)

## Overview

The Case File Parser library provides a sophisticated framework for extracting structured information from unstructured case file documents. It leverages modern LLM technologies and supports multiple parsing strategies:

### Key Features

- **Multi-Provider LLM Support**: Seamlessly integrates with AWS Bedrock, Anthropic Claude, OpenAI GPT, and Cohere
- **Dual Parsing Strategies**: JSON-based structured extraction and graph-based iterative enrichment
- **Schema-Driven Extraction**: Configurable schemas ensure consistent and validated output
- **Iterative Enrichment**: LangGraph-powered workflows for progressive knowledge discovery
- **Enterprise-Grade**: Comprehensive error handling, logging, and monitoring
- **Batch Processing**: Efficient processing of large document collections
- **Type Safety**: Full type hints and Pydantic validation throughout

## Architecture

### High-Level Architecture

```mermaid
graph TB
    subgraph "Input Layer"
        RawDocs[Raw Case Files]
        Schema[Schema Definitions]
    end

    subgraph "Core Layer"
        Manager[LLMProviderManager]
        CaseFiles[CaseFileManager]
        Preprocessor[TextPreprocessor]
        SchemaMan[SchemaManager]
    end

    subgraph "Parser Layer"
        JSONParser[JSON Parser]
        TripletParser[Triplet Parser]
    end

    subgraph "Output Layer"
        Structured[Structured JSON]
        Graph[Knowledge Graph]
    end

    RawDocs --> Preprocessor
    Schema --> SchemaMan
    Preprocessor --> JSONParser
    Preprocessor --> TripletParser
    SchemaMan --> JSONParser
    SchemaMan --> TripletParser
    Manager --> JSONParser
    Manager --> TripletParser
    CaseFiles --> Manager
    JSONParser --> Structured
    TripletParser --> Graph
```

### Complete Class Inheritance Structure

The Case File Parser architecture implements a sophisticated multi-layer inheritance system organized by functional domains:

#### Core Parser Interfaces

```mermaid
classDiagram
    class ABC {
        <<Python ABC>>
    }

    class ILangGraphParser {
        <<abstract interface>>
        +parse()
        +parse_batch()
        +get_workflow_visualization()
        +get_parsing_capabilities()
        #_parse_schema()
        #_build_workflow()
        #_preprocess_document()
        #_initial_extraction()
        #_iterative_extraction()
        #_merge_graphs()
        #_should_continue()
        #_finalize_graph()
        #_convert_to_graph_document()
    }

    class ITripletParser {
        <<specialized interface>>
        +_parse_schema() ✓
        +_build_workflow() ✓
        +_preprocess_document() ✓
        +_merge_graphs() ✓
        +_should_continue() ✓
        +_finalize_graph() ✓
        +parse() ✓
        +parse_batch() ✓
        +get_workflow_visualization() ✓
        +get_parsing_capabilities() ✓
        +_convert_to_graph_document() ✓
        +_graph_to_triplets_list() ✓
        #_initial_extraction()
        #_iterative_extraction()
    }

    class IJSONParser {
        <<specialized interface>>
        +call_llm()
        +parse_case_files()
        +_convert_to_json_state()
        +_extract_json_fields()
        +_validate_against_schema()
        +_should_continue_extraction()
        +_iterative_field_discovery()
        +_finalize_json()
        #_parse_schema()
        #_build_workflow()
        #_preprocess_document()
        #_initial_extraction()
        #_iterative_extraction()
        #_merge_graphs()
        #_should_continue()
        #_finalize_graph()
        #parse()
        #parse_batch()
        #get_workflow_visualization()
        #get_parsing_capabilities()
        #_convert_to_graph_document()
    }

    class TripletParser {
        <<concrete implementation>>
        +_initial_extraction() ✓
        +_iterative_extraction() ✓
    }

    class JSONParser {
        <<concrete implementation>>
        +call_llm() ✓
        +parse_case_files() ✓
        +_convert_to_json_state() ✓
        +_extract_json_fields() ✓
        +_validate_against_schema() ✓
        +_should_continue_extraction() ✓
        +_iterative_field_discovery() ✓
        +_finalize_json() ✓
        +load_and_parse_case_files() ✓
        +clean_parsed_files() ✓
        +store_parsed_files() ✓
        +get_parsing_statistics() ✓
        +get_provider_status() ✓
        +update_model_config() ✓
    }

    ABC <|-- ILangGraphParser
    ILangGraphParser <|-- ITripletParser
    ILangGraphParser <|-- IJSONParser
    ITripletParser <|-- TripletParser
    IJSONParser <|-- JSONParser
```

#### Schema and Data Model Hierarchy

```mermaid
classDiagram
    class BaseModel {
        <<Pydantic>>
    }

    class Entity {
        +name: Optional[Stringlike]
        +notable_features: Optional[Stringlike]
    }

    class Person {
        +gender: Optional[Stringlike]
        +age_years_lower_bound: Optional[int]
        +age_years_upper_bound: Optional[int]
        +height_feet_inches: Optional[Listlike[int]]
        +build: Optional[Stringlike]
        +clothing_overwear: Optional[Object]
        +clothing_shirt: Optional[Object]
        +clothing_pants: Optional[Object]
        +clothing_shoes: Optional[Object]
        +clothing_accessories: Optional[Listlike[Stringlike]]
    }

    class GroupOfPeople {
        +group_type: Optional[Stringlike]
        +group_members: Optional[Listlike[Person]]
    }

    class Organization {
        +org_type: Optional[Stringlike]
    }

    class Object {
        +obj_type: Stringlike
        +obj_subtype: Optional[Stringlike]
        +color: Optional[Stringlike]
        +style: Optional[Stringlike]
        +manufacturer: Optional[Stringlike]
        +model: Optional[Stringlike]
        +serial_number: Optional[Stringlike]
        +damage_level: Optional[int]
        +value: Optional[float]
    }

    class EventWithReferentIDs {
        +frame: Stringlike
        +agent: int
        +patient: int
    }

    class PlanningEvent {
        +planned_action: Optional[Stringlike]
        +vehicle: Optional[Stringlike]
        +tools: Optional[List[Stringlike]]
    }

    class ComplexEvent {
        +tools: Optional[List[Stringlike]]
        +weapon: Optional[Stringlike]
        +harm_type: Optional[Stringlike]
        +is_violent: bool
        +is_offense: bool
    }

    class AttackEvent {
        +weapon: Optional[Stringlike]
        +harm_type: Stringlike
        +phase: EventPhase
        +is_violent: bool
        +is_offense: bool
    }

    class CaseFile {
        +incident_case_id: Optional[Stringlike]
        +primary_offense_type: Stringlike
        +instrumental_offense_types: Optional[Listlike[Stringlike]]
        +dates_start: Optional[Stringlike]
        +dates_start_margin_of_error: Optional[Stringlike]
        +dates_end: Optional[Stringlike]
        +dates_end_margin_of_error: Optional[Stringlike]
        +times_start: Optional[Stringlike]
        +times_start_margin_of_error: Optional[Listlike[Optional[int]]]
        +times_end: Optional[Stringlike]
        +times_end_margin_of_error: Optional[Listlike[Optional[int]]]
        +location_dwelling_ID: Optional[Stringlike]
        +location_street: Optional[Stringlike]
        +location_city: Optional[Stringlike]
        +location_landmark: Optional[Stringlike]
        +location_environment: Optional[Stringlike]
        +victim_person_count: Optional[int]
        +victim_organization_count: Optional[int]
        +suspect_person_count: Optional[int]
        +suspect_organization_count: Optional[int]
        +victims: Optional[Listlike[Agent]]
        +suspects: Optional[Listlike[Union[Person, Organization]]]
        +escape_method_type: Optional[Stringlike]
        +escape_method_object: Optional[Object]
        +evidence_other: Optional[Listlike[Stringlike]]
        +evidence_collected_fingerprints: Optional[bool]
        +evidence_collected_recording: Optional[bool]
        +evidence_collected_footage: Optional[bool]
        +evidence_collected_footage_moe: Optional[int]
        +evidence_collected_statement_witness: Optional[bool]
        +evidence_collected_statement_victim: Optional[bool]
        +harm_victims_physical: Optional[Listlike[Stringlike]]
        +harm_victims_abstract: Optional[Listlike[Stringlike]]
        +harm_objects_damaged: Optional[Listlike[Object]]
        +harm_objects_stolen: Optional[Listlike[Object]]
        +suspect_motives: Optional[Motive]
        +is_case_cleared: Optional[bool]
        +additional_notes: Optional[Stringlike]
    }

    class EventSequence {
        +planning_setup: Optional[Listlike[PlanningEvent]]
        +entrance: Optional[Listlike[Union[EventWithReferentIDs, ComplexEvent]]]
        +rising_action: Optional[Listlike[Union[EventWithReferentIDs, ComplexEvent]]]
        +attack: Optional[Listlike[Union[AttackEvent, ComplexEvent]]]
        +falling_action: Optional[Listlike[Union[ComplexEvent, EventWithReferentIDs]]]
        +exit: Optional[Listlike[EventWithReferentIDs]]
    }

    class Motive {
        +hate_crime: Optional[bool]
        +organized_crime: Optional[bool]
        +instrumental_crime: Optional[bool]
        +crime_of_passion: Optional[bool]
        +crime_of_necessity: Optional[bool]
    }

    BaseModel <|-- Entity
    BaseModel <|-- EventWithReferentIDs
    BaseModel <|-- CaseFile
    BaseModel <|-- EventSequence
    BaseModel <|-- Motive
    Entity <|-- Person
    Entity <|-- GroupOfPeople
    Entity <|-- Organization
    Entity <|-- Object
    EventWithReferentIDs <|-- PlanningEvent
    EventWithReferentIDs <|-- ComplexEvent
    EventWithReferentIDs <|-- AttackEvent
```

#### Document and State Management

```mermaid
classDiagram
    class ParseDocument {
        <<dataclass>>
        +source_text: str
        +data: Dict[str, Any]
        +metadata: Optional[Dict[str, Any]]
    }

    class GraphParseDocument {
        <<dataclass>>
        +source_text: str
        +data: Dict[str, List[GraphNode] | List[GraphRelationship]]
        +metadata: Optional[Dict[str, Any]]
    }

    class EnrichmentState {
        <<TypedDict>>
        +document: str
        +graphs: List[ParseDocument]
        +accumulated_triplets: List[Dict[str, Any]]
        +current_step: int
        +max_steps: int
        +combined_nodes: Dict[str, Any]
        +combined_relationships: Dict[str, Any]
        +enriched_prompt: Optional[str]
        +error: Optional[str]
    }

    class GraphEnrichmentState {
        <<TypedDict>>
        +document: str
        +graphs: List[GraphParseDocument]
        +accumulated_triplets: List[Dict[str, Any]]
        +current_step: int
        +max_steps: int
        +combined_nodes: Dict[str, GraphNode]
        +combined_relationships: Set[GraphRelationship]
        +enriched_prompt: Optional[str]
        +error: Optional[str]
    }

    class JSONEnrichmentState {
        <<TypedDict>>
        +document: str
        +graphs: List[ParseDocument]
        +accumulated_triplets: List[Dict[str, Any]]
        +current_step: int
        +max_steps: int
        +combined_nodes: Dict[str, Any]
        +combined_relationships: Dict[str, Any]
        +enriched_prompt: Optional[str]
        +error: Optional[str]
        +discovered_fields: Dict[str, Any]
        +schema_violations: List[str]
        +extraction_mode: str
        +case_file: Optional[CaseFile]
        +field_confidence: Dict[str, float]
        +iteration_improvements: Dict[int, List[str]]
    }

    class GraphNode {
        <<dataclass>>
        +id: str
        +type: str
        +properties: Dict[str, Any]
        +__hash__()
    }

    class GraphRelationship {
        <<dataclass>>
        +source_node: str
        +target_node: str
        +relation_type: str
        +properties: Optional[Dict[str, Any]]
        +__hash__()
    }

    ParseDocument <|-- GraphParseDocument
    EnrichmentState <|-- GraphEnrichmentState
    EnrichmentState <|-- JSONEnrichmentState
```

#### Storage and Manager Hierarchy

```mermaid
classDiagram
    class StorageBackend {
        <<abstract>>
        +list_files(directory: str, extension: str) List[str]
        +read_file(path: str) str
        +write_file(path: str, content: str, content_type: str) None
        +ensure_directory(directory: str) None
    }

    class S3StorageBackend {
        +list_files(directory: str, extension: str) List[str] ✓
        +read_file(path: str) str ✓
        +write_file(path: str, content: str, content_type: str) None ✓
        +ensure_directory(directory: str) None ✓
    }

    class LocalStorageBackend {
        +list_files(directory: str, extension: str) List[str] ✓
        +read_file(path: str) str ✓
        +write_file(path: str, content: str, content_type: str) None ✓
        +ensure_directory(directory: str) None ✓
    }

    class CaseFileManager {
        +load_casefiles(sample_size: int, fmt: type) Tuple[pd.DataFrame, List[str] | List[CaseFileParsed] | pd.DataFrame]
        +store_casefiles(parsed_files: pd.DataFrame | List[Dict | CaseFileParsed]) None
    }

    class SchemaMapper {
        +csv_to_json_schema(csv_df: pd.DataFrame) List[Dict]
        +json_schema_to_csv(casefiles: List[Dict | CaseFileParsed]) pd.DataFrame
    }

    class LLMProviderManager {
        +get_available_providers() List[str]
        +get_provider(preferred: Optional[str]) Any
        +is_provider_available(provider_name: str) bool
        +get_mapped_model_id(provider_name: str) str
        +fallback_to_next_provider() Optional[Any]
        +get_provider_status() Dict[str, Dict[str, Any]]
        +register_provider() None
        -_setup_bedrock_llm() Any
        -_setup_anthropic_llm() Any
        -_setup_openai_llm() Any
        -_setup_cohere_llm() Any
    }

    class TextPreprocessor {
        +remove_headers(text: str, header_marker: str) str
        +__call__(text: str) str
    }

    StorageBackend <|-- S3StorageBackend
    StorageBackend <|-- LocalStorageBackend
    CaseFileManager o-- StorageBackend : uses
```

#### Postprocessing Utilities (Composition-Based)

```mermaid
classDiagram
    class CrimeReportNormalizer {
        +normalize_triple()
        +normalize_dataset()
        +split_words()
    }

    class EntityPreserver {
        +should_preserve_entity()
        +split_only_if_safe()
        +validate_decomposition()
    }

    class EntityRegistry {
        +register_entity()
        +register_relationship()
        +consolidate()
    }

    class SchemaValidator {
        +is_valid_relation()
        +validate_triple()
        +filter_valid_triples()
    }

    class SchemaInferenceEngine {
        +infer_missing_relations()
        +correct_schema_violations()
    }

    class Triple {
        <<dataclass>>
        +source_node: str
        +relation_type: str
        +target_node: str
        +to_tuple()
    }

    class InferenceRule {
        <<dataclass>>
        +name: str
        +description: str
        +pattern: Dict[str, Any]
        +consequent: List[Dict[str, Any]]
        +confidence: float
    }

    CrimeReportNormalizer o-- SchemaValidator
    CrimeReportNormalizer o-- EntityPreserver
    SchemaInferenceEngine o-- SchemaValidator
    EntityRegistry o-- GraphNode
    EntityRegistry o-- GraphRelationship
```

#### Custom Type System

```mermaid
classDiagram
    class str {
        <<Python built-in>>
    }

    class Generic~T~ {
        <<Python typing>>
    }

    class Enum {
        <<Python enum>>
    }

    class Stringlike {
        +__get_pydantic_core_schema__()
        +validate(value: Any) -> str
    }

    class Listlike~T~ {
        +__get_pydantic_core_schema__()
        +validate(value: Any) -> list
    }

    class EventPhase {
        PLANNING_SETUP
        ENTRANCE
        RISING_ACTION
        ATTACK
        FALLING_ACTION
    }

    class CaseFileFormat {
        CSV_EDGE_LIST
        JSON_SCHEMA
    }

    str <|-- Stringlike
    str <|-- EventPhase
    Generic <|-- Listlike
    Enum <|-- EventPhase
    Enum <|-- CaseFileFormat
```

#### Utility Classes (Non-Hierarchical)

```mermaid
classDiagram
    class ExamplesParser {
        +__init__(samples_dir: str)
        +setup_logging() logger
        +check_provider_setup() bool
        +load_sample_files() List[Dict[str, Any]]
        +generate_summary_report(results: List, samples: List)
        +run_demo(demo_title: str, demo_description: str, parser_specific_demo_func)
        +print_header(title: str, char: str, width: int)
        +print_subheader(title: str, char: str, width: int)
        +print_demo_header(title: str, description: str)
        +print_demo_footer(parser_type: str, additional_info: List)
        +process_sample_results(sample: Dict, parsed_result: Any, duration: float, success: bool, error: str) Dict[str, Any]
        +print_file_info(sample: Dict, index: int)
        +demonstrate_provider_fallback_base(samples: List, parser_instance)
        -_load_environment()
        -_setup_project_path()
    }

    class MetricsCollector {
        +__init__(max_quality_samples: int, logger: Optional[Logger])
        +record_processing(result: Dict[str, Any])
        +get_current_metrics() Dict[str, Any]
        +get_health_status() Dict[str, Any]
        -_initialize_metrics()
    }

    note for ExamplesParser "Uses composition over inheritance"
    note for MetricsCollector "Dependency injection pattern"
```

## Package Structure

**Note**: BaseParser is an internal abstract class not exported in the main package interface. The exported classes are listed in `__init__.py`.

```
src/casefile_parser/
├── __init__.py                 # Package exports and initialization
├── BaseParser.py               # Abstract base parser class
├── LLMProviderManager.py       # Multi-provider LLM management
├── CaseFileManager.py          # File I/O and data management
├── UnifiedLLMManager.py        # Unified LLM interface (deprecated)
├── StructuredLogger.py         # Logging utilities
├── SchemaManager.py            # Schema loading and validation
├── ChainBuilder.py             # LangChain workflow construction
│
├── config/                     # Configuration files
│   ├── _loader.py              # Reads the JSON files in this folder
│   ├── config.py               # Date formats and entity identifier patterns
│   ├── constants.py            # Embedding model and feature-prefix tree (built from the JSON files)
│   ├── entity_preservation.json   # Compound terms EntityPreserver keeps whole, decomposition patterns
│   ├── entity_preservation.py     # Loads entity_preservation.json
│   ├── parsing_config.json     # Embedding model name, vague times, street suffixes
│   ├── parsing_config.py       # Loads parsing_config.json
│   ├── provider_config.json   # LLM providers: models, defaults, Claude thinking, fallback
│   ├── schema_inference_rules.json # Graph inference rules and confidence thresholds
│   ├── taxonomy_config.json    # OBJECT taxonomy branches (weapons, tools, clothing)
│   ├── taxonomy_config.py      # Loads the taxonomies and taxonomy_config.json
│   ├── vectorization_config.json  # Feature prefixes, date/time spiral encodings, temporal field pairs
│   └── vectorization_config.py    # Loads vectorization_config.json
│
├── interfaces/                 # Abstract interfaces and contracts
│   ├── __init__.py
│   ├── ILangGraphParser.py     # Base LangGraph interface
│   ├── json_parser/
│   │   ├── __init__.py
│   │   └── IJSONParser.py      # JSON parser interface
│   └── triplet_parser/
│       ├── __init__.py
│       └── ITripletParser.py   # Triplet parser interface
│
├── parsers/                    # Concrete parser implementations
│   ├── __init__.py
│   ├── json_parser/
│   │   ├── __init__.py
│   │   └── JSONParser.py       # JSON extraction parser
│   └── triplet_parser/
│       ├── __init__.py
│       └── TripletParser.py    # Graph extraction parser
│
├── preprocessing/              # Text preprocessing utilities
│   ├── __init__.py
│   └── TextPreprocessor.py     # Document cleaning and preparation
│
├── postprocessing/             # Post-processing utilities
│   ├── __init__.py
│   └── triplet_parser/         # Graph postprocessing
│       ├── __init__.py
│       ├── CrimeReportNormalizer.py
│       ├── EntityPreserver.py
│       ├── EntityRegistry.py
│       ├── SchemaInferenceEngine.py
│       ├── SchemaValidator.py
│       └── TripletParser.py
│
├── schemas/                    # Data models and validation
│   ├── __init__.py
│   ├── types/                  # Core type definitions
│   │   ├── __init__.py
│   │   ├── ParseDocument.py    # Base document type
│   │   └── EnrichmentState.py  # Workflow state type
│   ├── json_parser/            # JSON parser schemas
│   │   ├── __init__.py
│   │   ├── CaseFile.py         # Complete case file schema
│   │   ├── Entity.py           # Entity definitions
│   │   ├── Event.py            # Event modeling
│   │   ├── EventSequence.py    # Event sequence modeling
│   │   ├── JSONPromptTemplate.py # Prompt templates
│   │   ├── Agents.py           # Agent definitions
│   │   ├── Motive.py           # Motive modeling
│   │   ├── Object.py           # Object definitions
│   │   └── types/              # JSON-specific types
│   │       ├── __init__.py
│   │       ├── Listlike.py
│   │       └── Stringlike.py
│   └── triplet_parser/         # Graph parser schemas
│       ├── __init__.py
│       ├── TripletPromptTemplate.py # Graph prompt templates
│       ├── types/              # Graph-specific types
│       │   ├── __init__.py
│       │   ├── GraphNode.py    # Node definitions
│       │   ├── GraphRelationship.py # Edge definitions
│       │   ├── GraphEnrichmentState.py # Enrichment state
│       │   └── GraphParseDocument.py # Document type
│       └── CaseFileSchema.csv  # Knowledge graph schema
│
└── utils/                      # Utility modules
    ├── __init__.py
    ├── MetricsCollector.py     # Performance metrics
    └── ExamplesParser.py       # Demo utilities
```

## Core Components

### LLMProviderManager

Manages multiple LLM providers with automatic fallback:

```python
from casefile_parser import LLMProviderManager

manager = LLMProviderManager(
    preferred_provider="anthropic",
    model_config={
        "max_tokens": 4096
    }
)

# Get available providers
providers = manager.get_available_providers()

# Get configured LLM
llm = manager.get_llm()
```

### TextPreprocessor

Cleans and prepares documents for parsing:

```python
from casefile_parser.preprocessing import TextPreprocessor

preprocessor = TextPreprocessor()
cleaned_text = preprocessor.remove_headers(raw_text, header_marker="REPORT")
```

### CaseFileManager

Handles file I/O and data persistence:

```python
from casefile_parser import CaseFileManager

manager = CaseFileManager(base_path="./data")
df, metadata = manager.load_casefiles(sample_size=100)
manager.save_results(results, output_path="./output.json")
```

## Parser Types

### JSON Parser

Extracts structured data into predefined schemas with dual-mode operation:

#### Legacy Mode (Single-Pass Extraction)
```python
from casefile_parser.parsers.json_parser import JSONParser

# Initialize in legacy mode
parser = JSONParser(
    model_id="global.anthropic.claude-sonnet-5-6",
    preferred_provider="anthropic",
    extraction_mode="legacy"
)

# Parse single document
result = parser.call_llm(document_text)

# Batch processing
results = parser.parse_case_files(df, max_files=50)
```

#### Iterative Mode (Multi-Pass with Field Discovery)
```python
from casefile_parser.parsers.json_parser import JSONParser

# Initialize in iterative mode
parser = JSONParser(
    extraction_mode="iterative",
    max_enrichment_steps=3,
    preferred_provider="anthropic"
)

# Parse with iterative enrichment
result = parser.parse(document_text, max_steps=5)

# Access discovered fields and confidence scores
if result:
    discovered_fields = result.get('discovered_fields', {})
    field_confidence = result.get('field_confidence', {})
    case_file = result.get('case_file')
```

### Triplet Parser

Builds knowledge graphs through iterative enrichment:

```python
from casefile_parser.parsers.triplet_parser import TripletParser

parser = TripletParser(
    schema_path="schemas/CaseFileSchema.csv",
    max_enrichment_steps=3
)

# Parse with enrichment
graph = parser.parse(document_text, thread_id="case_001")

# Access graph data
nodes = graph.data['nodes']
relationships = graph.data['relationships']
```

## Data Flow

### JSON Parser Workflow

#### Legacy Mode (Single-Pass)
```mermaid
graph LR
    subgraph "Input"
        Text[Raw Text]
        Schema[JSON Schema]
    end

    subgraph "Processing"
        Preprocess[Preprocessing]
        Prompt[Prompt Template]
        LLM[LLM Call]
        Validate[Validation]
    end

    subgraph "Output"
        JSON[CaseFile Object]
    end

    Text --> Preprocess
    Schema --> Prompt
    Preprocess --> Prompt
    Prompt --> LLM
    LLM --> Validate
    Validate --> JSON
```

#### Iterative Mode (Multi-Pass with Field Discovery)
```mermaid
graph TB
    subgraph "Initialization"
        Doc[Document]
        Config[Configuration]
    end

    subgraph "LangGraph Workflow"
        Preprocess[Preprocess Document]
        Initial[Initial Extraction]
        ExtractJSON[Extract JSON Fields]
        ValidateSchema[Validate Against Schema]
        Decision{Continue?}
        IterativeDiscovery[Iterative Field Discovery]
        Finalize[Finalize JSON]
    end

    subgraph "Output"
        FinalJSON[Enhanced CaseFile]
        Metadata[Field Confidence & Metadata]
    end

    Doc --> Preprocess
    Config --> Initial
    Preprocess --> Initial
    Initial --> ExtractJSON
    ExtractJSON --> ValidateSchema
    ValidateSchema --> Decision
    Decision -->|continue| IterativeDiscovery
    Decision -->|finish| Finalize
    IterativeDiscovery --> ExtractJSON
    Finalize --> FinalJSON
    Finalize --> Metadata
```

### Triplet Parser Workflow

```mermaid
graph TB
    subgraph "Initialization"
        Doc[Document]
        Schema[Graph Schema]
    end

    subgraph "LangGraph Workflow"
        Preprocess[Preprocess Document]
        Initial[Initial Extraction]
        Iterative[Iterative Extraction]
        Merge[Merge Graphs]
        Decision{Continue?}
        Finalize[Finalize Graph]
    end

    subgraph "Output"
        Graph[Knowledge Graph]
    end

    Doc --> Preprocess
    Schema --> Initial
    Preprocess --> Initial
    Initial --> Iterative
    Iterative --> Merge
    Merge --> Decision
    Decision -->|Yes| Iterative
    Decision -->|No| Finalize
    Finalize --> Graph
```

### State Management Flow

```mermaid
stateDiagram-v2
    [*] --> Initialize: Create EnrichmentState
    Initialize --> Preprocess: Clean document
    Preprocess --> InitialExtraction: First pass
    InitialExtraction --> IterativeExtraction: Add context

    state IterativeExtraction {
        [*] --> ExtractWithContext
        ExtractWithContext --> MergeResults
        MergeResults --> CheckConvergence
        CheckConvergence --> [*]: Continue
        CheckConvergence --> Complete: Converged
    }

    IterativeExtraction --> Finalize: Max steps reached
    Complete --> Finalize
    Finalize --> [*]: Return GraphDocument
```

## Quick Start

### Basic JSON Parsing

```python
from casefile_parser.parsers.json_parser import JSONParser

# Initialize parser
parser = JSONParser()

# Parse document
text = "Officer Smith responded to a robbery at 123 Main St..."
result = parser.call_llm(text)

# Access results
print(f"Case ID: {result.incident_case_id}")
print(f"Primary Offense: {result.primary_offense_type}")
```

### Basic Graph Parsing

```python
from casefile_parser.parsers.triplet_parser import TripletParser

# Initialize with schema
parser = TripletParser(schema_path="schemas/CaseFileSchema.csv")

# Parse and build graph
graph = parser.parse(text)

# Explore graph
for node in graph.data['nodes']:
    print(f"Entity: {node.id} (Type: {node.type})")
```

### Model Configuration

```python
model_config = {
    # A model_mappings key in config/provider_config.json; omit to use its "default_model"
    "model_id": "global.anthropic.claude-sonnet-5-6",
    "max_tokens": 4096,
    # No temperature/top_p/top_k: Claude models reject non-default sampling parameters
    "fallback_enabled": True,
    "preferred_provider": "anthropic"
}

parser = JSONParser(**model_config)
```

## Advanced Usage Examples

### Advanced JSON Parsing with Fallback

```python
from casefile_parser.parsers.json_parser import JSONParser
from casefile_parser import CaseFileManager

# Setup with fallback chain
parser = JSONParser(
    preferred_provider="anthropic",
    fallback_enabled=True
)

# Load case files
manager = CaseFileManager()
df, _ = manager.load_casefiles(sample_size=100)

# Batch process with progress tracking
results = []
for idx, row in df.iterrows():
    try:
        result = parser.call_llm(row['contents'])
        results.append(result)
        print(f"Processed {idx+1}/{len(df)}")
    except Exception as e:
        print(f"Error processing {idx}: {e}")

# Save results
manager.save_results(results, "output/parsed_cases.json")
```

### Graph Parsing with Iterative Enrichment

```python
from casefile_parser.parsers.triplet_parser import TripletParser
import pandas as pd

# Load schema
schema_df = pd.read_csv("schemas/CaseFileSchema.csv")

# Initialize parser with custom settings
parser = TripletParser(
    schema_path=schema_df,
    max_enrichment_steps=5,
    model_config={
        "model_id": "global.anthropic.claude-opus-5-6"  # gpt-6.3-astra on OpenAI
    }
)

# Parse with monitoring
def parse_with_monitoring(text, case_id):
    print(f"Parsing case {case_id}...")

    result = parser.parse(
        document=text,
        thread_id=case_id,
        max_steps=3
    )

    if result:
        stats = {
            'nodes': len(result.data.get('nodes', [])),
            'relationships': len(result.data.get('relationships', [])),
            'iterations': result.metadata.get('inference_steps_completed', 0)
        }
        print(f"Case {case_id}: {stats}")
        return result

    return None

# Process multiple cases
cases = ["case_001", "case_002", "case_003"]
graphs = []

for case_id in cases:
    text = load_case_text(case_id)  # Your loading function
    graph = parse_with_monitoring(text, case_id)
    if graph:
        graphs.append(graph)
```

### Workflow Visualization

```python
from casefile_parser.parsers.triplet_parser import TripletParser

# Initialize parser
parser = TripletParser(schema_path="schemas/CaseFileSchema.csv")

# Get workflow visualization
mermaid_diagram = parser.get_workflow_visualization()

# Save to file
with open("workflow.mmd", "w") as f:
    f.write(mermaid_diagram)

print("Workflow diagram saved to workflow.mmd")
```

## API Reference

### Core Classes

#### LLMProviderManager

```python
class LLMProviderManager:
    def __init__(
        self,
        preferred_provider: Optional[str] = None,
        model_config: Optional[Dict[str, Any]] = None
    )

    def get_available_providers(self) -> List[str]
    def get_llm(self, provider: Optional[str] = None) -> BaseLanguageModel
    def get_provider_status(self) -> Dict[str, Any]
```

#### JSONParser

```python
class JSONParser(IJSONParser):
    def __init__(
        self,
        llm_provider_manager: Optional[LLMProviderManager] = None,
        schema_path: Optional[Union[pd.DataFrame, str]] = None,
        text_preprocessor: Optional[TextPreprocessor] = None,
        model_config: Optional[Dict[str, Any]] = None,
        max_enrichment_steps: int = 3,
        extraction_mode: str = "legacy",
        dataset_path: str = "dxhub-spd-hackathon",
        s3_client: Optional[Any] = None
    )

    # Legacy compatibility methods
    def call_llm(self, document: str) -> Optional[CaseFile]
    def parse_case_files(
        self,
        case_files_df: pd.DataFrame,
        max_files: Optional[int] = None
    ) -> List[Dict[str, Any]]

    # Modern LangGraph workflow methods
    def parse(
        self,
        document: str,
        max_steps: Optional[int] = None,
        thread_id: str = "default"
    ) -> Optional[JSONEnrichmentState]

    def parse_batch(
        self,
        documents: List[str],
        max_steps: Optional[int] = None
    ) -> List[Optional[JSONEnrichmentState]]

    # JSON-specific workflow methods
    def _convert_to_json_state(self, case_file: CaseFile) -> JSONEnrichmentState
    def _extract_json_fields(self, state: JSONEnrichmentState) -> JSONEnrichmentState
    def _validate_against_schema(self, state: JSONEnrichmentState) -> JSONEnrichmentState
    def _should_continue_extraction(self, state: JSONEnrichmentState) -> str
    def _iterative_field_discovery(self, state: JSONEnrichmentState) -> JSONEnrichmentState
    def _finalize_json(self, state: JSONEnrichmentState) -> JSONEnrichmentState

    # Utility methods
    def clean_parsed_files(self, parsed_files: List[Dict[str, Any]]) -> pd.DataFrame
    def get_parsing_statistics(self, parsed_files: List[Dict[str, Any]]) -> Dict[str, Any]
    def get_workflow_visualization(self) -> str
    def get_parsing_capabilities(self) -> Dict[str, Any]
```

#### TripletParser

```python
class TripletParser(ITripletParser):
    def __init__(
        self,
        llm_provider_manager: Optional[LLMProviderManager] = None,
        schema_path: Optional[Union[pd.DataFrame, str, Path]] = None,
        text_preprocessor: Optional[TextPreprocessor] = None,
        model_config: Optional[Dict[str, Any]] = None,
        max_enrichment_steps: int = 3
    )

    def parse(
        self,
        document: str,
        max_steps: Optional[int] = None,
        thread_id: str = "default"
    ) -> Optional[GraphParseDocument]

    def parse_batch(
        self,
        documents: List[str],
        max_steps: Optional[int] = None
    ) -> List[Optional[GraphParseDocument]]
```

### Schema Types

#### CaseFile

```python
class CaseFile(BaseModel):
    incident_case_id: Optional[Stringlike]
    primary_offense_type: Stringlike
    instrumental_offense_types: Optional[Listlike[Stringlike]]
    dates_start: Optional[Stringlike]
    dates_start_margin_of_error: Optional[Stringlike]
    dates_end: Optional[Stringlike]
    dates_end_margin_of_error: Optional[Stringlike]
    times_start: Optional[Stringlike]
    times_end: Optional[Stringlike]
    locations: Optional[Listlike[Object]]
    suspects: Optional[Listlike[Agent]]
    victims: Optional[Listlike[Agent]]
    witnesses: Optional[Listlike[Agent]]
    evidence: Optional[Listlike[Object]]
    events: Optional[EventSequence]
    entities: Optional[Listlike[Entity]]
    motives: Optional[Listlike[Motive]]
```

#### GraphParseDocument

```python
@dataclass
class GraphParseDocument(ParseDocument):
    data: Dict[str, Union[List[GraphNode], List[GraphRelationship]]]
    metadata: Optional[Dict[str, Any]]
```

#### JSONEnrichmentState

```python
class JSONEnrichmentState(EnrichmentState):
    discovered_fields: Dict[str, Any]
    schema_violations: List[str]
    extraction_mode: str  # "legacy" or "iterative"
    case_file: Optional[CaseFile]
    field_confidence: Dict[str, float]
    iteration_improvements: Dict[int, List[str]]
```
