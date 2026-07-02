# CaseFile Parser Utils

This directory contains utility modules that provide common functionality across the CaseFile Parser project. These utilities consolidate shared patterns, eliminate code duplication, and provide essential support services for the parsing components.

## Overview

The `utils` package contains two main utility modules:

- **`MetricsCollector`**: Simplified metrics collection and health monitoring
- **`ExamplesParser`**: Shared demo functionality and common utilities for example scripts

These utilities support the broader CaseFile Parser ecosystem by providing standardized approaches to metrics collection, demo script functionality, and common operations.

## Modules

### MetricsCollector

**File**: `MetricsCollector.py`

A streamlined metrics collection system that tracks essential processing statistics and health indicators. This module was refactored from a complex 492-line implementation down to ~60 lines by removing enterprise-level monitoring overhead while maintaining core functionality.

#### Key Features

- **Processing Metrics**: Tracks total documents processed, success/failure counts, and processing times
- **Success Rate Calculation**: Automatically calculates success and error rates
- **Health Status Monitoring**: Provides health status assessment based on error rates
- **Simplified Design**: Focused on essential metrics without unnecessary complexity

#### Usage Example

```python
from casefile_parser.utils.MetricsCollector import MetricsCollector

# Initialize metrics collector
metrics = MetricsCollector()

# Record processing result
result = {
    'error_type': None,  # None for success, string for error
    'processing_time': 2.5  # Processing time in seconds
}
metrics.record_processing(result)

# Get current metrics
current_metrics = metrics.get_current_metrics()
print(f"Success rate: {current_metrics['success_rate']:.2%}")

# Check health status
health = metrics.get_health_status()
print(f"System status: {health['status']}")
```

#### Metrics Tracked

- `total_documents_processed`: Total number of documents processed
- `successful_processing`: Number of successful processing attempts
- `failed_processing`: Number of failed processing attempts
- `success_rate`: Percentage of successful processing attempts
- `error_rate`: Percentage of failed processing attempts
- `total_processing_time`: Cumulative processing time
- `avg_processing_time`: Average processing time per document

#### Health Status Levels

- **Healthy**: Error rate ≤ 10%
- **Warning**: Error rate 10-20%
- **Unhealthy**: Error rate > 20%

### ExamplesParser

**File**: `ExamplesParser.py`

A comprehensive base class that provides common functionality for demo scripts across different parser implementations. This module consolidates shared utility functions, environment setup, file handling, and reporting functionality that was previously duplicated across multiple demo scripts.

#### Key Features

- **Environment Management**: Automatic .env file loading and environment variable setup
- **Project Path Configuration**: Intelligent project root detection and Python path setup
- **Provider Configuration**: LLM provider availability checking and validation
- **Sample File Management**: Standardized loading and handling of sample crime reports
- **Logging Setup**: Consistent logging configuration across demos
- **Formatted Output**: Standardized headers, reports, and formatting utilities
- **Error Analysis**: Comprehensive error categorization and reporting
- **Performance Metrics**: Processing time analysis and statistics generation

#### Usage Example

```python
from src.casefile_parser.utils.ExamplesParser import ExamplesParser

# Initialize the examples parser
examples = ExamplesParser(samples_dir="./samples")

# Set up logging
logger = examples.setup_logging()

# Check provider configuration
if not examples.check_provider_setup():
    print("No LLM providers configured")
    exit(1)

# Load sample files
samples = examples.load_sample_files()

# Run a complete demo
def my_parser_demo(examples_parser, samples):
    results = []
    for sample in samples:
        # Your parser-specific logic here
        result = process_sample(sample)
        results.append(result)
    return results

examples.run_demo(
    "My Parser Demo",
    "Demonstrates my parser functionality",
    my_parser_demo
)
```

#### Environment Setup

The ExamplesParser automatically:

1. **Loads .env files**: Attempts to load environment variables from `.env` file
2. **Configures Python path**: Adds the project root to `sys.path` for imports
3. **Sets up logging**: Configures consistent logging format and level

#### Provider Support

Checks for configuration of these LLM providers:

- **AWS Bedrock**: Requires `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`
- **Anthropic**: Requires `ANTHROPIC_API_KEY`
- **OpenAI**: Requires `OPENAI_API_KEY`
- **Cohere**: Requires `COHERE_API_KEY`

#### Output Formatting

Provides standardized formatting methods:

- `print_header()`: Major section headers with customizable characters
- `print_subheader()`: Subsection headers for organization
- `print_demo_header()`: Standardized demo introduction
- `print_demo_footer()`: Standardized demo conclusion
- `print_file_info()`: Consistent file information display

#### Report Generation

Generates comprehensive reports including:

- **Processing Statistics**: Success rates, total samples, character counts
- **Performance Metrics**: Average, minimum, and maximum processing times
- **Error Analysis**: Categorized error types and occurrence counts
- **Health Assessment**: Overall system health based on processing results

## Common Patterns

### Metrics Integration

Both utilities follow consistent patterns for metrics collection:

```python
# Record processing with standardized result format
result = {
    'error_type': None,  # None for success
    'processing_time': duration,
    'success': True
}
metrics.record_processing(result)
```

### Error Handling

Standardized error categorization:

- **Provider/API Errors**: LLM provider or API-related failures
- **Timeout Errors**: Processing timeout failures
- **Other Errors**: General processing errors

### Logging Configuration

Consistent logging setup across all components:

```python
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
```

## Dependencies

### External Dependencies

- `python-dotenv`: Environment variable loading (optional)
- `pathlib`: Path manipulation
- `logging`: Standard logging functionality
- `typing`: Type hints and annotations

### Internal Dependencies

These utilities are designed to be lightweight and minimize dependencies on other project modules. They serve as foundational components that other modules can depend on.

## Best Practices

### For MetricsCollector

1. **Initialize once**: Create a single MetricsCollector instance per processing session
2. **Record consistently**: Always record processing results, even for failures
3. **Check health regularly**: Monitor health status for system monitoring
4. **Handle errors gracefully**: The collector handles malformed input data safely

### For ExamplesParser

1. **Extend, don't modify**: Create subclasses or use composition rather than modifying the base class
2. **Use standardized methods**: Leverage the provided formatting and reporting methods
3. **Follow the demo pattern**: Use `run_demo()` for consistent demo structure
4. **Handle provider failures**: Always check provider setup before attempting processing

## Usage in Project

### Current Usage

The utilities are currently used by:

- **Demo Scripts**: `triplet_parser_demo.py`, `json_parser_demo.py`
- **Test Suites**: Integration tests and metrics validation tests
- **Parser Components**: Various parser implementations for metrics collection

### Integration Points

- **Parser Classes**: Can integrate MetricsCollector for processing metrics
- **Demo Scripts**: Should extend ExamplesParser for consistent functionality
- **Test Suites**: Use utilities for standardized testing patterns
- **CI/CD Pipelines**: Metrics collection for automated quality assessment

## File Structure

```
src/casefile_parser/utils/
├── __init__.py              # Package initialization and exports
├── MetricsCollector.py      # Simplified metrics collection
├── ExamplesParser.py        # Shared demo functionality
└── README.md               # This documentation file
```

## Future Enhancements

### Potential Improvements

1. **Configuration Management**: Centralized configuration utilities
2. **Data Validation**: Common validation patterns and schemas
3. **Caching Utilities**: Shared caching mechanisms for performance
4. **Testing Helpers**: Common test utilities and fixtures
5. **Documentation Generation**: Automated documentation generation utilities

### Migration Notes

The current utilities represent a significant simplification from previous implementations:

- **MetricsCollector**: Reduced from 492 lines to ~60 lines
- **ExamplesParser**: Consolidated ~200+ lines of duplicated code across demos
- **Focus on Essentials**: Removed enterprise features that provided minimal value

This refactoring maintains all essential functionality while significantly improving maintainability and usability.