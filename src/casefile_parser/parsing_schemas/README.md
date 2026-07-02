# Case File Parser Schemas

This folder contains the comprehensive schema definitions for the Case File Analysis system, supporting both JSON-based structured parsing and graph-based triplet parsing approaches. The schemas define data models, validation rules, and transformation workflows for extracting structured information from case file documents.

## Folder Structure

```
schemas/
├── __init__.py                              # Main package exports
├── types/                                   # Core shared types
│   ├── ParseDocument.py                    # Base document representation
│   └── EnrichmentState.py                  # Workflow state management
├── json_parser/                            # JSON-based parsing schemas
│   ├── __init__.py                         # JSON parser exports
│   ├── Entity.py                           # Base entity class
│   ├── Object.py                           # Physical object schema
│   ├── Agents.py                           # Person, Group, Organization schemas
│   ├── Event.py                            # Event classification and phases
│   ├── EventSequence.py                    # Sequential event modeling
│   ├── CaseFile.py                         # Complete case file schema
│   ├── Motive.py                           # Criminal motive classification
│   ├── JSONPromptTemplate.py               # LLM prompt template
│   └── types/                              # JSON parser type utilities
│       ├── Stringlike.py                   # String validation/coercion
│       └── Listlike.py                     # List validation/coercion
└── triplet_parser/                         # Graph-based parsing schemas
    ├── __init__.py                         # Triplet parser exports
    ├── TripletPromptTemplate.py            # Graph extraction prompts
    ├── CaseFileSchema.csv                  # Knowledge graph schema
    ├── schema_inference_rules.json         # Graph inference rules
    ├── prompt.txt                          # Detailed parsing instructions
    └── types/                              # Graph-specific types
        ├── GraphNode.py                    # Knowledge graph nodes
        ├── GraphRelationship.py            # Knowledge graph edges
        ├── GraphParseDocument.py           # Graph document container
        └── GraphEnrichmentState.py         # Graph workflow state
```

## Core Types (`types/`)

### ParseDocument
**Location**: `types/ParseDocument.py`

Base dataclass representing a parsed document with structured data:

```python
@dataclass
class ParseDocument:
    source_text: str                    # Original text that was parsed
    data: Dict[str, Any]               # Dictionary containing parsed data
    metadata: Optional[Dict[str, Any]] # Optional parsing metadata
```

**Purpose**: Provides a common interface for all parsing outputs, enabling consistent data flow between different parsing strategies.

### EnrichmentState
**Location**: `types/EnrichmentState.py`

TypedDict defining the state structure for LangGraph workflows during iterative enrichment:

```python
@dataclass
class EnrichmentState(TypedDict):
    document: str                           # Preprocessed document text
    graphs: List[ParseDocument]             # Graph documents from each iteration
    accumulated_triplets: List[Dict[str, Any]]  # Running list of relationship triplets
    current_step: int                       # Current iteration number
    max_steps: int                         # Maximum allowed iterations
    combined_nodes: Dict[str, Any]         # Merged nodes by ID
    combined_relationships: Dict[str, Any]  # Merged relationships
    enriched_prompt: Optional[str]         # Context-enriched prompt
    error: Optional[str]                   # Error messages
```

**Purpose**: Manages state flow through iterative parsing workflows, supporting incremental knowledge extraction and accumulation.

## JSON Parser Schemas (`json_parser/`)

The JSON parser uses Pydantic models to define structured schemas for case file data extraction. This approach creates strongly-typed, validated output suitable for database storage and analysis.

### Core Entity Hierarchy

#### Entity (Base Class)
**Location**: `json_parser/Entity.py`

Base entity with common attributes:
- `name`: Full name of the entity
- `notable_features`: Distinguishing characteristics

#### Object
**Location**: `json_parser/Object.py`

Represents physical objects involved in events:

**Key Fields**:
- `obj_type`: General category (e.g., 'overwear', 'gun', 'hammer', 'car')
- `obj_subtype`: Specific type (e.g., 'hoodie', 'revolver', 'ball-peen', 'sedan')
- `color`, `style`, `manufacturer`, `model`: Physical attributes
- `serial_number`: Unique identifier
- `damage_level`: Integer severity (1=low, 2=medium, 3=high)
- `value`: Monetary value in local currency

#### Agents
**Location**: `json_parser/Agents.py`

Defines human and organizational entities:

**Person**: Individual entities with detailed attributes
- Physical: `gender`, `age_years_lower_bound`/`upper_bound`, `height_feet_inches`, `build`
- Clothing: `clothing_overwear`, `clothing_shirt`, `clothing_pants`, `clothing_shoes`
- Accessories: `clothing_accessories` (list of items like masks, sunglasses)

**GroupOfPeople**: Collective entities
- `group_type`: Type of group (e.g., 'activists', 'residents')
- `group_members`: List of named Person entities

**Organization**: Institutional entities
- `org_type`: Organization type (e.g., 'store', 'business')

**Agent**: Union type combining Person, GroupOfPeople, Organization

### Event Modeling

#### Event Types and Phases
**Location**: `json_parser/Event.py`

Defines event classification with semantic role labeling:

**EventPhase Enum**:
- `PLANNING_SETUP`: Pre-incident preparation
- `ENTRANCE`: Initial access to target
- `RISING_ACTION`: Escalating actions
- `ATTACK`: Primary offense
- `FALLING_ACTION`: Post-incident actions

**Event Classes**:
- `EventWithReferentIDs`: Base event with semantic roles
  - `frame`: Semantic frame/action type
  - `agent`: ID of entity performing action
  - `patient`: ID of entity affected by action

- `PlanningEvent`: Planning/reconnaissance activities
- `ComplexEvent`: Multi-participant events with tools/weapons
- `AttackEvent`: Harmful actions with violence flags

#### EventSequence
**Location**: `json_parser/EventSequence.py`

Models sequential event progression through distinct phases:

```python
class EventSequence(BaseModel):
    planning_setup: Optional[Listlike[PlanningEvent]]     # Phase 0: Preparation
    entrance: Optional[Listlike[ComplexEvent]]            # Phase 1: Initial access
    rising_action: Optional[Listlike[ComplexEvent]]       # Phase 2: Escalation
    attack: Optional[Listlike[AttackEvent]]               # Phase 3: Primary offense
    falling_action: Optional[Listlike[ComplexEvent]]      # Phase 4: Aftermath
    exit: Optional[Listlike[EventWithReferentIDs]]        # Phase 5: Escape
```

**Purpose**: Captures the temporal and causal structure of criminal events, enabling pattern analysis and investigative modeling.

### Complete Case File Schema

#### CaseFile
**Location**: `json_parser/CaseFile.py`

Comprehensive schema for complete case file data:

**Key Sections**:
- **Identifiers**: `incident_case_id`, `primary_offense_type`, `instrumental_offense_types`
- **Temporal Data**: Start/end dates and times with margin of error tracking
- **Location**: Address components, landmarks, environment classification
- **Participants**: Victim/suspect counts and detailed information
- **Evidence**: Collection flags for fingerprints, footage, statements
- **Harm Assessment**: Physical and psychological harm categorization
- **Methods**: Escape methods, force used, coercion tactics
- **Resolution**: Case clearance status, suspect motives, additional notes

#### Motive
**Location**: `json_parser/Motive.py`

Criminal motive classification:
- `hate_crime`: Bias-motivated offenses
- `organized_crime`: Criminal organization involvement
- `instrumental_crime`: Goal-oriented criminal activity
- `crime_of_passion`: Emotionally-driven offenses
- `crime_of_necessity`: Survival-motivated crimes

### Type Utilities

#### Stringlike
**Location**: `json_parser/types/Stringlike.py`

Custom string type with robust validation and coercion:
- Handles type conversion from various input types
- Provides Pydantic integration for automatic validation
- Supports nullable values

#### Listlike
**Location**: `json_parser/types/Listlike.py`

Generic list type supporting flexible sequence validation:
- Coerces iterable types to lists
- Maintains type safety for list elements
- Integrates with Pydantic's generic type system

#### JSONPromptTemplate
**Location**: `json_parser/JSONPromptTemplate.py`

LangChain prompt template for JSON extraction:
- Structured prompt format for LLM JSON generation
- Format instructions integration
- Request isolation and output validation

## Triplet Parser Schemas (`triplet_parser/`)

The triplet parser extracts knowledge graphs using subject-predicate-object relationships, enabling flexible relationship modeling and graph-based analysis.

### Graph Components

#### GraphNode
**Location**: `triplet_parser/types/GraphNode.py`

Represents entities in the knowledge graph:

```python
@dataclass
class GraphNode:
    id: str                          # Unique node identifier
    type: str                        # Entity type (Person, Organization, etc.)
    properties: Dict[str, Any]       # Node attributes and metadata
```

**Features**:
- Hash implementation for set operations
- NetworkX conversion utilities (`nx_to_GraphNode`, `GraphNode_to_nx`)
- Type-safe property storage

#### GraphRelationship
**Location**: `triplet_parser/types/GraphRelationship.py`

Represents relationships between entities:

```python
@dataclass
class GraphRelationship:
    source_node: str                      # Source entity ID
    target_node: str                      # Target entity ID
    relation_type: str                    # Relationship type
    properties: Optional[Dict[str, Any]]  # Relationship metadata
```

**Features**:
- Directional relationship modeling
- Property-rich relationship support
- NetworkX integration for graph analysis

#### GraphParseDocument
**Location**: `triplet_parser/types/GraphParseDocument.py`

Specialized ParseDocument for graph data:

```python
@dataclass
class GraphParseDocument(ParseDocument):
    data: Dict[
        str,
        List[GraphNode] | List[GraphRelationship]
    ]
```

**Purpose**: Type-safe container for graph parsing results with explicit node/relationship separation.

#### GraphEnrichmentState
**Location**: `triplet_parser/types/GraphEnrichmentState.py`

Graph-specific enrichment state:

```python
class GraphEnrichmentState(EnrichmentState):
    combined_nodes: Dict[str, GraphNode]        # Merged nodes by ID
    combined_relationships: Set[GraphRelationship]  # Unique relationships
```

**Features**: Extends base EnrichmentState with graph-specific data structures and deduplication.

### Knowledge Graph Schema

#### CaseFileSchema.csv
**Location**: `triplet_parser/CaseFileSchema.csv`

Defines the complete knowledge graph schema with 84 relationship types across 6 entity types:

**Entity Types**:
- `CaseFile`: Root entity containing all case information
- `Person`: Individual entities (suspects, victims, witnesses, officers)
- `Organization`: Organizational entities (businesses, agencies)
- `Object`: Physical items with ontological classification
- `Event`: Actions with semantic role assignments
- `ClothingItem`: Appearance items for identification

**Relationship Categories**:
1. **Case Properties** (16): Identifiers, temporal data, crime types
2. **Location Data** (5): Address components, environment types
3. **Participant Links** (4): Suspect, victim, witness relationships
4. **Evidence Collection** (7): Fingerprints, footage, statements
5. **Force/Methods** (5): Physical force, threats, weapons
6. **Person Attributes** (19): Demographics, physical characteristics
7. **Organization Attributes** (5): Names, types, contact information
8. **Object Properties** (4): Descriptions, classifications, conditions
9. **Event Properties** (8): Semantic roles, temporal sequencing
10. **Clothing Properties** (2): Colors, types
11. **Additional Data** (9): Notes, harm assessment, evidence

#### Schema Inference Rules
**Location**: `triplet_parser/schema_inference_rules.json`

Comprehensive rule system for graph completion and validation:

**Rule Categories**:

1. **Schema Violations**: Direct corrections for invalid relationships
   - Uppercase relation fixes
   - Invalid weapon/tool relationships to evidence

2. **Event Agent Patterns**: Infer suspect relationships from event roles
   - Agent with weapons → suspect classification
   - Threatening/violent actions → suspect inference

3. **Event Patient Patterns**: Infer victim relationships
   - Event patients → victim classification
   - Harm patterns → victim inference

4. **Orphaned Connections**: Connect isolated entities to CaseFile
   - Standalone events → case connections
   - Attributed persons → suspect/victim roles

5. **Hierarchical Patterns**: Type inference and classification
   - Weapon relationships → Object type inference
   - Property-based type validation

**Confidence System**:
- Rules have confidence scores (0.6-1.0)
- Minimum confidence threshold: 0.7
- High confidence threshold: 0.85
- Rule application prioritization by confidence

#### Parsing Instructions
**Location**: `triplet_parser/prompt.txt`

Detailed 166-line instruction set for LLM-based graph extraction:

**Key Sections**:
1. **Entity Type Definitions**: Core 6 entity types with properties
2. **Relationship Categories**: 84 total relationships organized by domain
3. **Parsing Priority Hierarchy**: Explicit → Contextual → Domain Knowledge
4. **Decision Examples**: 7 detailed parsing scenarios
5. **Quality Validation**: Completeness, accuracy, consistency criteria
6. **Entity Consolidation**: Rules for entity uniqueness and merging
7. **Error Prevention**: Common pitfalls and validation rules
8. **Schema Constraints**: Integration points for schema validation

### Prompt Templates

#### TripletPromptTemplate
**Location**: `triplet_parser/TripletPromptTemplate.py`

Specialized LangChain prompt for iterative graph extraction:

**Features**:
- **Prior Triplet Context**: Incorporates previously discovered relationships
- **Enrichment Instructions**: Guides discovery of additional connections
- **Format Integration**: Combines schema instructions with text input
- **Iterative Support**: Designed for multi-round extraction workflows

**Template Structure**:
```
SPECIFICATIONS → format_instructions
EXISTING TRIPLETS → prior_triplets
ENRICHMENT INSTRUCTIONS → (conditional)
ATTACHED DOCUMENT → text
```

## Data Flow and Transformations

### JSON Parser Workflow
1. **Input**: Raw case file text
2. **Template**: JSONPromptTemplate with Pydantic schema
3. **Extraction**: LLM generates JSON conforming to CaseFile schema
4. **Validation**: Pydantic validates and parses JSON
5. **Output**: Structured CaseFile object with nested entities

### Triplet Parser Workflow
1. **Input**: Raw case file text
2. **Schema Loading**: CaseFileSchema.csv defines valid relationships
3. **Initial Extraction**: TripletPromptTemplate guides first-pass extraction
4. **Enrichment**: Iterative discovery with GraphEnrichmentState
5. **Inference**: schema_inference_rules.json applies completion rules
6. **Output**: GraphParseDocument with validated graph structure

### Enrichment Process
1. **State Initialization**: Create EnrichmentState with document
2. **Iterative Extraction**: Multiple parsing rounds with context accumulation
3. **Node Merging**: Combine nodes by ID across iterations
4. **Relationship Deduplication**: Set-based relationship merging
5. **Inference Application**: Rule-based graph completion
6. **Validation**: Schema compliance checking

## Usage Examples

### JSON Parser Usage
```python
from casefile_parser.schemas.json_parser import CaseFile, JSONPromptTemplate

# Create prompt template
prompt = JSONPromptTemplate(format_instructions=CaseFile.model_json_schema())

# Parse case file text
result = llm.invoke(prompt.format(query=case_text))
case_file = CaseFile.model_validate_json(result.content)

# Access structured data
print(case_file.primary_offense_type)
print(case_file.suspects[0].name if case_file.suspects else None)
```

### Triplet Parser Usage
```python
from casefile_parser.schemas.triplet_parser import TripletPromptTemplate
from casefile_parser.schemas.triplet_parser.types import GraphEnrichmentState

# Initialize enrichment state
state = GraphEnrichmentState(
    document=case_text,
    graphs=[],
    current_step=0,
    max_steps=3,
    combined_nodes={},
    combined_relationships=set(),
    error=None
)

# Iterative extraction
for step in range(state.max_steps):
    prompt = TripletPromptTemplate(
        format_instructions=schema_instructions,
        prior_triplets=state.combined_relationships,
        text=state.document,
        do_enrichment=(step > 0)
    )

    # Extract and merge results
    result = llm.invoke(prompt)
    # ... process and merge into state
```

## Dependencies and Relationships

### Internal Dependencies
- **Core Types**: Shared between both parsing approaches
- **Validation**: Pydantic for JSON, custom validation for graphs
- **Prompting**: LangChain integration for both parsers

### External Dependencies
- **Pydantic**: Schema definition and validation
- **LangChain**: Prompt templating and LLM integration
- **NetworkX**: Graph analysis and conversion utilities
- **Typing**: Type hints and generic type support

### Module Relationships
```
types/
├── ParseDocument ← GraphParseDocument
├── EnrichmentState ← GraphEnrichmentState

json_parser/
├── Entity ← Object, Person, GroupOfPeople, Organization
├── Event ← PlanningEvent, ComplexEvent, AttackEvent
├── CaseFile ← (aggregates all other schemas)

triplet_parser/
├── GraphNode + GraphRelationship → GraphParseDocument
├── TripletPromptTemplate ← schema files
├── GraphEnrichmentState ← base EnrichmentState
```

## Validation Rules and Constraints

### JSON Parser Validation
- **Pydantic Models**: Automatic type validation and coercion
- **Field Constraints**: Optional vs required field enforcement
- **Custom Validators**: Stringlike and Listlike type coercion
- **Nested Validation**: Recursive validation of complex objects

### Triplet Parser Validation
- **Schema Compliance**: Relationship type validation against CSV schema
- **Entity Consistency**: Node ID uniqueness and reference integrity
- **Inference Rules**: Automated graph completion and error correction
- **Confidence Thresholds**: Quality-based relationship filtering

### Quality Assurance
- **Completeness**: All available information captured
- **Accuracy**: Faithful representation of source text
- **Consistency**: No contradictory information
- **Informativeness**: Meaningful value addition to knowledge base

## Future Extensions

### Planned Enhancements
1. **Schema Versioning**: Support for evolving schema definitions
2. **Cross-Parser Validation**: Consistency checking between JSON and graph outputs
3. **Performance Optimization**: Caching and incremental parsing
4. **Domain Expansion**: Additional entity types and relationship categories
5. **Multilingual Support**: International case file format handling

### Integration Points
- **Database Schemas**: ORM mapping for persistent storage
- **API Interfaces**: RESTful service schema definitions
- **Analysis Pipelines**: Data transformation for ML workflows
- **Visualization Tools**: Graph rendering and JSON tree display

This comprehensive schema system provides a robust foundation for case file analysis, supporting both structured data extraction and flexible graph-based knowledge representation.