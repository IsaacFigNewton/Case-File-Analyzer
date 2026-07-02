# Case File Preprocessing Module

This module provides text preprocessing capabilities for the Case File Analysis system. It serves as a crucial data preparation layer that cleans and standardizes input documents before they are processed by the various parsing modules.

## Overview

The preprocessing module is designed to handle raw case file documents and prepare them for structured parsing. It focuses on removing irrelevant metadata, headers, and other noise that could interfere with the extraction of meaningful information. The module integrates seamlessly with all parser implementations in the system.

## Module Structure

```
src/casefile_parser/preprocessing/
├── __init__.py              # Empty module initializer
├── TextPreprocessor.py      # Main preprocessing class
└── README.md               # This documentation file
```

## Core Components

### TextPreprocessor Class

The `TextPreprocessor` class is the main component of this module, providing essential text cleaning operations for case file documents.

**Location**: `src/casefile_parser/preprocessing/TextPreprocessor.py`

#### Key Features

- **Header Removal**: Removes administrative headers and metadata from documents
- **Callable Interface**: Can be used as a function through the `__call__` method
- **Logging Support**: Integrated logging for debugging and monitoring
- **Flexible Configuration**: Customizable header markers for different document types

#### Class Definition

```python
class TextPreprocessor:
    """
    A class for handling text cleaning and preprocessing operations.
    """

    def __init__(self):
        self.logger = logging.getLogger(__name__)
```

#### Methods

##### `remove_headers(text: str, header_marker: str = "REPORT") -> str`

Removes headers from text by finding a specified marker and returning content below it.

**Parameters**:
- `text`: Input text to process
- `header_marker`: Text marker that indicates end of header section (default: "REPORT")

**Returns**: Text with headers removed

**Example Usage**:
```python
preprocessor = TextPreprocessor()
clean_text = preprocessor.remove_headers(document_text, "CASE REPORT")
```

##### `__call__(text: str) -> str`

Convenience method that allows the preprocessor to be used as a callable object. Currently delegates to `remove_headers()` with default parameters.

**Example Usage**:
```python
preprocessor = TextPreprocessor()
clean_text = preprocessor(document_text)  # Same as remove_headers(text)
```

## Integration with Parser System

The preprocessing module is deeply integrated into the Case File Analysis system architecture:

### BaseParser Integration

The `TextPreprocessor` is a core component of the `BaseParser` class, ensuring consistent preprocessing across all parser implementations:

```python
# From BaseParser.py
from .preprocessing.TextPreprocessor import TextPreprocessor

class BaseParser(ABC):
    def __init__(self, text_preprocessor: Optional[TextPreprocessor] = None, ...):
        self.text_preprocessor = text_preprocessor or TextPreprocessor()

    def preprocess_text(self, text: str) -> str:
        """Preprocess text using the configured preprocessor."""
        if self.text_preprocessor:
            return self.text_preprocessor.preprocess(text)
        return text
```

### Parser Implementations

All major parser implementations use the TextPreprocessor:

1. **JSONParser**: Uses preprocessing for cleaning document content before JSON extraction
2. **TripletParser**: Integrates preprocessing in the triplet extraction pipeline
3. **LangGraphParser**: Includes preprocessing as a workflow node

### Workflow Integration

In LangGraph-based parsers, preprocessing is implemented as a dedicated workflow node:

```python
def _preprocess_document(self, state: EnrichmentState) -> EnrichmentState:
    """
    Preprocess the input document.

    Side Effects:
    - Updates state["document"] with preprocessed text
    - Initializes state["graphs"] as empty list
    - Sets state["current_step"] to 0
    - May set state["error"] if preprocessing fails
    """
```

## Usage Examples

### Basic Usage

```python
from casefile_parser.preprocessing.TextPreprocessor import TextPreprocessor

# Create preprocessor instance
preprocessor = TextPreprocessor()

# Clean document with default "REPORT" marker
cleaned_text = preprocessor.remove_headers(raw_document)

# Use custom header marker
cleaned_text = preprocessor.remove_headers(raw_document, "CASE FILE")

# Use as callable
cleaned_text = preprocessor(raw_document)
```

### Integration with Parsers

```python
from casefile_parser.BaseParser import BaseParser
from casefile_parser.preprocessing.TextPreprocessor import TextPreprocessor

# Create custom preprocessor
custom_preprocessor = TextPreprocessor()

# Pass to parser during initialization
parser = SomeParser(text_preprocessor=custom_preprocessor)

# Or use default preprocessor (automatically created)
parser = SomeParser()  # Uses default TextPreprocessor()
```

### Real-world Example

```python
# Example from JSONParser.py
def batch_parse_files(self, data: pd.DataFrame) -> List[Dict]:
    """Parse multiple case files from a DataFrame."""
    for index, row in data.iterrows():
        # Preprocessing is applied here
        content = self.text_preprocessor.remove_headers(row["contents"])
        # Continue with parsing...
```

## Data Flow

The preprocessing module fits into the overall data flow as follows:

```
Raw Document Text
        ↓
[TextPreprocessor]
        ↓
Cleaned Document Text
        ↓
[Parser Implementation]
        ↓
Structured Output
```

## Input Validation and Sanitization

The current implementation provides basic text cleaning through header removal. Future enhancements may include:

- **Input Validation**: Checking for valid text input
- **Character Encoding**: Handling different text encodings
- **Noise Removal**: Removing excessive whitespace, special characters
- **Format Standardization**: Normalizing text format across documents

## Dependencies

The module has minimal dependencies:

```python
from typing import List, Tuple, Dict, Optional, Any
from spacy.tokens import Doc
import pandas as pd
import matplotlib.pyplot as plt
import logging
import re
```

**Note**: Some imports (spacy, matplotlib) are currently unused and may be intended for future features.

## Logging

The preprocessor includes integrated logging support:

```python
self.logger = logging.getLogger(__name__)
```

This enables monitoring and debugging of preprocessing operations across the system.

## Future Enhancements

Potential areas for expansion include:

1. **Advanced Text Cleaning**: More sophisticated noise removal algorithms
2. **Document Structure Detection**: Automatic identification of document sections
3. **Content Validation**: Checking for minimum content requirements
4. **Language Detection**: Handling multi-language documents
5. **Format Normalization**: Standardizing date formats, names, etc.
6. **Configurable Pipelines**: Allowing custom preprocessing chains

## Related Modules

- `src/casefile_parser/BaseParser.py`: Base class that integrates preprocessing
- `src/casefile_parser/parsers/`: All parser implementations that use preprocessing
- `src/casefile_parser/interfaces/`: Parser interfaces that define preprocessing workflows
- `src/casefile_parser/schemas/`: Schema definitions for structured output

## Error Handling

The current implementation provides basic error handling through logging. Future versions may include:

- Specific exception types for preprocessing errors
- Fallback strategies for malformed input
- Detailed error reporting and recovery mechanisms

## Performance Considerations

The preprocessing operations are designed to be lightweight and efficient:

- Simple string operations for header removal
- Minimal memory overhead
- Fast execution suitable for batch processing

For large document collections, consider:
- Batch processing strategies
- Memory-efficient streaming for very large files
- Parallel processing for independent documents