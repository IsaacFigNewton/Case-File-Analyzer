"""
Configuration file for Case File Parser
Contains parameterized hardcoded values for date formats and patterns
"""

# Date and Time Format Labels (as used in CaseFileSchema.csv)
DATE_FORMAT = "MM_DD_YYYY"
TIME_FORMAT = "HH_MM_SS"

# Date and Time Display Formats (for documentation/prompts)
DATE_DISPLAY_FORMAT = "MM/DD/YYYY"
TIME_DISPLAY_FORMAT = "HH:MM:SS"

import re

from .parsing_config import STREET_SUFFIXES

# Street suffixes from parsing_config.json, longest first, as a regex alternation.
# EntityPreserver compiles address_number case-insensitively.
_STREET_SUFFIX_ALTERNATION = "|".join(
    re.escape(suffix.title()) for suffix in sorted(STREET_SUFFIXES, key=lambda s: (-len(s), s))
)

# Regex Patterns for Entity Identification
IDENTIFIER_PATTERNS = {
    'case_id': r'\b(Case|Report|Incident)\s+\d+',
    'badge_number': r'\bBadge\s+\d+',
    'date': r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b',
    'time': r'\b\d{1,2}:\d{2}(:\d{2})?\b',
    'phone': r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',
    'address_number': r'\b\d+\s+[A-Z][a-zA-Z\s]+(' + _STREET_SUFFIX_ALTERNATION + ')'
}