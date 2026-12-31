"""
TextPreprocessor: cleans raw case-file text before it is sent to a parser.

Currently it removes the header block: everything up to and including the
first line containing a marker ("REPORT" by default). Calling an instance
applies this cleaning to a string.
"""
from typing import List, Tuple, Dict, Optional, Any
from spacy.tokens import Doc
import pandas as pd
import matplotlib.pyplot as plt
import logging
import re


class TextPreprocessor:
    """
    A class for handling text cleaning and preprocessing operations.
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def remove_headers(self, text: str, header_marker: str = "REPORT") -> str:
        """
        Remove headers from text by finding a marker and returning content below it.
        
        Args:
            text: Input text to process
            header_marker: Text marker that indicates end of header section
            
        Returns:
            Text with headers removed
        """
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if header_marker in line:
                return "\n".join(lines[index + 1:])
        return text
    
    def __call__(self, text: str) -> str:
        return self.remove_headers(text)