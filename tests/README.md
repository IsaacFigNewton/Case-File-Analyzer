# Test Suite for Case File Analysis

This directory contains the comprehensive test suite for the Case File Analysis project, covering all major components including parsers, postprocessing modules, and utilities.

## Test Structure

```
tests/
├── conftest.py                     # Pytest configuration and shared fixtures
├── parsers/                        # Parser component tests
│   ├── json_parser/
│   │   └── test_json_parser.py     # JSON parser functionality tests
│   └── triplet_parser/
│       ├── test_chain_builder.py   # Chain building and schema validation
│       ├── test_chain_builder_llm_graph_transformer.py  # LLM integration tests
│       ├── test_integration_pipeline.py  # End-to-end pipeline tests
│       └── test_schema_integration.py  # Schema integration tests
├── postprocessing/                 # Postprocessing module tests
│   ├── test_entity_preserver.py    # Entity preservation tests
│   ├── test_entity_registry.py     # Entity registration and management
│   ├── test_graph_schema_transformer.py  # Graph transformation tests
│   ├── test_metrics_collector.py   # Metrics collection tests
│   ├── test_schema_inference_engine.py  # Schema inference tests
│   ├── test_schema_validator.py    # Schema validation tests
│   └── test_triplet_parser.py      # Triplet parsing tests
├── test_casefile_manager.py        # Case file management tests
├── test_examples_parser.py         # Example parsing tests
├── test_llm_provider_manager.py    # LLM provider management tests
├── test_schema_mapper.py           # CSV edge list <-> JSON schema conversion tests
└── test_structured_logger.py       # Structured logging tests
```

## Running Tests

### Prerequisites

Ensure you have the required dependencies installed:
```bash
pip install pytest pytest-cov
```

### Basic Test Execution

Run all tests:
```bash
pytest
```

Run tests with verbose output:
```bash
pytest -v
```

### Test Categories

The test suite uses markers to categorize tests. You can run specific categories:

```bash
# Run only unit tests
pytest -m unit

# Run only integration tests
pytest -m integration

# Run parser-related tests
pytest -m parser

# Run entity extraction tests
pytest -m entities

# Run relation extraction tests
pytest -m relations

# Skip slow tests
pytest -m "not slow"
```

### Coverage Reports

Generate coverage report:
```bash
pytest --cov=src --cov-report=html --cov-report=term-missing
```

## Test Components

### Core Functionality Tests

- **CaseFileManager** (`test_casefile_manager.py`): Tests case file loading and storage (CSV and JSON), storage backends (local and S3), and error handling
- **SchemaMapper** (`test_schema_mapper.py`): Tests conversion between CSV edge lists and the JSON case file schema
- **LLM Provider Manager** (`test_llm_provider_manager.py`): Tests LLM provider integration and management
- **Structured Logger** (`test_structured_logger.py`): Tests logging functionality and structured output

### Parser Tests

#### JSON Parser (`parsers/json_parser/`)
- Tests JSON document parsing and processing
- Validates LLM integration for JSON content extraction
- Covers error handling and format validation

#### Triplet Parser (`parsers/triplet_parser/`)
- **Chain Builder**: Tests schema validation and chain construction
- **LLM Graph Transformer**: Tests LLM integration for graph transformation
- **Integration Pipeline**: End-to-end testing of the complete parsing pipeline
- **Schema Integration**: Tests schema compliance and integration

### Postprocessing Tests

- **Entity Registry** (`test_entity_registry.py`): Tests entity registration, consolidation, and deduplication
- **Entity Preserver** (`test_entity_preserver.py`): Tests entity preservation during processing
- **Graph Schema Transformer** (`test_graph_schema_transformer.py`): Tests graph structure transformation
- **Schema Validator** (`test_schema_validator.py`): Tests strict schema compliance enforcement
- **Schema Inference Engine** (`test_schema_inference_engine.py`): Tests automatic schema inference
- **Metrics Collector** (`test_metrics_collector.py`): Tests performance and usage metrics collection
- **Triplet Parser** (`test_triplet_parser.py`): Tests triplet extraction and processing

## Test Configuration

### Pytest Configuration (`pytest.ini`)

The test suite is configured with:
- Test discovery patterns (`test_*.py`)
- Custom markers for categorization
- Output formatting and verbosity options
- Timeout settings (300 seconds)
- Warning filters

### Shared Fixtures (`conftest.py`)

The `conftest.py` file provides:
- **Sample Data**: Predefined case file text for testing
- **Mock Objects**: LLM and NLP mocking utilities
- **Temporary Directories**: Safe test file handling
- **Environment Setup**: Test-specific configuration
- **Custom Assertions**: Domain-specific validation helpers

### Available Fixtures

- `sample_case_text`: Simple case file text for basic testing
- `complex_case_text`: Complex case file for integration testing
- `temp_directory`: Temporary directory for file operations
- `parser_minimal`: Minimal parser configuration for fast testing
- `mock_nlp`: Mocked spaCy NLP object
- `assertions`: Custom assertion helpers for case file validation

## Test Markers

Tests are automatically marked based on their purpose:

- `unit`: Unit tests for individual components
- `integration`: Integration tests for component interaction
- `slow`: Tests that may take longer to execute
- `parser`: Parser-related functionality tests
- `entities`: Entity extraction tests
- `relations`: Relation extraction tests
- `utilities`: Utility function tests

## Best Practices

### Writing New Tests

1. Use appropriate markers to categorize your tests
2. Leverage existing fixtures from `conftest.py`
3. Follow the naming convention: `test_*.py` for files, `test_*` for functions
4. Use descriptive test names that explain what is being tested
5. Mock external dependencies (LLMs, file systems, etc.)

### Test Organization

- Place tests in the same directory structure as the source code
- Group related tests in the same file
- Use setup/teardown methods for test-specific initialization
- Keep tests focused and test one thing at a time

### Performance Considerations

- Mark slow tests with `@pytest.mark.slow`
- Use minimal test data where possible
- Mock expensive operations (LLM calls, file I/O)
- Consider using `pytest-xdist` for parallel test execution

## Troubleshooting

### Common Issues

1. **Missing Dependencies**: Ensure all required packages are installed
2. **SpaCy Model**: Some tests require the `en_core_web_sm` model
3. **Environment Variables**: Tests may require specific environment setup
4. **File Permissions**: Ensure proper permissions for temporary file creation

### Debugging Tests

Use pytest's debugging options:
```bash
# Stop on first failure
pytest -x

# Drop into debugger on failure
pytest --pdb

# Show local variables in tracebacks
pytest -l --tb=long
```

## Contributing

When adding new functionality:
1. Write corresponding tests in the appropriate directory
2. Add appropriate markers to categorize your tests
3. Update this README if you add new test categories or significant functionality
4. Ensure all tests pass before submitting changes

For questions about testing or to report issues, please refer to the project's main documentation.