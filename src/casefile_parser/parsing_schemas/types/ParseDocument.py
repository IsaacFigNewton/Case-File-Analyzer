"""
ParseDocument: the output of one parsing pass over a document.

Holds the source text, the extracted data (e.g. nodes and relationships) and
optional metadata about the pass. GraphParseDocument specializes it for the
triplet parser.
"""
from typing import List, Dict, Optional, Any, Union, TypedDict, Tuple
from dataclasses import dataclass

@dataclass
class ParseDocument:
    """
    Represents a complete graph document with nodes and relationships.
    
    Attributes:
        source_text: Original text that was parsed
        data: Dictionary containing graph data (nodes, relationships)
        metadata: Optional metadata about the parsing process
    """
    source_text: str
    data: Dict[str, Any]
    metadata: Optional[Dict[str, Any]] = None