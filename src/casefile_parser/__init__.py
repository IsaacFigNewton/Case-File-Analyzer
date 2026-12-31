"""
Case File Parser - A comprehensive toolkit for parsing and analyzing case files.

This module provides tools for extracting structured information from legal and
investigative documents using advanced NLP techniques and graph-based analysis.

The names below are imported on first access rather than when the package is
imported, so `import casefile_parser.<submodule>` only loads what that
submodule needs. This keeps the AWS Lambda packages small: the visualize
Lambda, for example, never imports the LLM or embedding dependencies.
"""
import importlib
from typing import Any

# public name -> module (relative to this package) that defines it
_LAZY_ATTRIBUTES = {
    'JSONParser': '.parsers.json_parser.JSONParser',
    'TripletParser': '.parsers.triplet_parser.TripletParser',
    'StructuredLogger': '.StructuredLogger',
    'CaseFileManager': '.storage.CaseFileManager',
    'LLMProviderManager': '.LLMProviderManager',
    'TextPreprocessor': '.preprocessing.TextPreprocessor',
}

# names that used to be re-exported with `from .config.constants import *`
_CONSTANTS_MODULE = '.config.constants'

__all__ = [
    'JSONParser',
    'TripletParser',
    'StructuredLogger',
    'CaseFileManager',
    'LLMProviderManager',
    'TextPreprocessor'
]


def __getattr__(name: str) -> Any:
    if name in _LAZY_ATTRIBUTES:
        value = getattr(importlib.import_module(_LAZY_ATTRIBUTES[name], __name__), name)
    elif not name.startswith('_'):
        constants = importlib.import_module(_CONSTANTS_MODULE, __name__)
        if not hasattr(constants, name):
            raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
        value = getattr(constants, name)
    else:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(_LAZY_ATTRIBUTES))
