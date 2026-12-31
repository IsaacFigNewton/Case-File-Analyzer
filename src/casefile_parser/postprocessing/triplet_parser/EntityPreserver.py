"""
Entity Preserver - Conservative entity boundary detection to prevent fragmentation.

This module implements strict rules to preserve proper nouns and structured
identifiers intact during knowledge graph normalization.
"""

import re
from typing import List, Set, Dict, Optional
import logging
from ...config.config import IDENTIFIER_PATTERNS
from ...config.entity_preservation import (
    PRESERVE_COMPOUNDS,
    SAFE_DECOMPOSITION_PATTERNS,
    IGNORED_LEADING_WORDS,
)


class EntityPreserver:
    """
    Implements conservative entity preservation rules to prevent improper
    fragmentation of names, identifiers, and compound terms.
    
    Core principle: "First, do no harm" - better to preserve entities
    intact than risk incorrect fragmentation.
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        Initialize entity preserver.
        
        Args:
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        
        # Compiled regex patterns for efficiency
        # Match words that start with uppercase OR contain internal uppercase (camelCase, etc.)
        self._proper_noun_pattern = re.compile(r'\b(?:[A-Z][a-zA-Z]*|[a-z]*[A-Z][a-zA-Z]*)\b')

        # Use patterns from config file and compile them
        self._identifier_patterns = {}
        for pattern_name, pattern_string in IDENTIFIER_PATTERNS.items():
            # Add re.IGNORECASE flag for case_id and badge_number patterns
            if pattern_name in ['case_id', 'badge_number', 'address_number']:
                self._identifier_patterns[pattern_name] = re.compile(pattern_string, re.IGNORECASE)
            else:
                self._identifier_patterns[pattern_name] = re.compile(pattern_string)
        
        # Compound terms that should be preserved, from config/entity_preservation.json
        self.preserve_compounds = set(PRESERVE_COMPOUNDS)
        self._safe_decomposition_patterns = [re.compile(p) for p in SAFE_DECOMPOSITION_PATTERNS]
        
        # Convert to case-insensitive set for fast lookup
        self.preserve_compounds_lower = {term.lower() for term in self.preserve_compounds}
        
        self.logger.info(f"EntityPreserver initialized with {len(self.preserve_compounds)} compound preservation rules")
    
    def should_preserve_entity(self, term: str) -> bool:
        """
        Determine if an entity should be preserved intact.
        
        Args:
            term: Term to evaluate
            
        Returns:
            True if entity should be preserved, False if safe to decompose
        """
        if not term or len(term.strip()) == 0:
            return False
        
        term = term.strip()
        
        # Rule 1: Preserve known compound terms
        if term.lower() in self.preserve_compounds_lower:
            self.logger.debug(f"Preserving known compound: '{term}'")
            return True
        
        # Rule 2: Preserve structured identifiers (check before proper nouns for specificity)
        if self._is_structured_identifier(term):
            self.logger.debug(f"Preserving structured identifier: '{term}'")
            return True
        
        # Rule 3: Preserve proper nouns (any capitalization pattern)
        if self._contains_proper_noun(term):
            self.logger.debug(f"Preserving proper noun: '{term}'")
            return True
        
        # Rule 4: Preserve quoted strings
        if term.startswith('"') and term.endswith('"'):
            self.logger.debug(f"Preserving quoted string: '{term}'")
            return True
        
        # Rule 5: Preserve multi-word terms with apostrophes or special chars
        if any(char in term for char in ["'", "-", ".", ","]) and len(term.split()) > 1:
            self.logger.debug(f"Preserving special character term: '{term}'")
            return True
        
        # Rule 6: Default to preservation for multi-word terms when uncertain
        if len(term.split()) > 1:
            # Only allow decomposition for very common patterns
            if not self._is_safe_to_decompose(term):
                self.logger.debug(f"Preserving multi-word term (uncertain): '{term}'")
                return True
        
        return False
    
    def _contains_proper_noun(self, term: str) -> bool:
        """Check if term contains proper nouns (capitalized words)."""
        words = term.split()
        
        # Check for capitalized words that aren't at sentence start
        for i, word in enumerate(words):
            if self._proper_noun_pattern.match(word):
                # Allow common words at the start that might be capitalized, 
                # but preserve single uppercase letters as they are likely proper nouns/identifiers
                if i == 0 and len(word) > 1 and word.lower() in IGNORED_LEADING_WORDS:
                    continue
                return True
        
        return False
    
    def _is_structured_identifier(self, term: str) -> bool:
        """Check if term matches structured identifier patterns."""
        for pattern_name, pattern in self._identifier_patterns.items():
            if pattern.search(term):
                return True
        return False
    
    def _is_safe_to_decompose(self, term: str) -> bool:
        """
        Check if multi-word term is safe to decompose.
        
        Only very common, unambiguous patterns should return True here.
        This method is intentionally conservative - when in doubt, preserve.
        """
        term_lower = term.lower()
        
        # Safe patterns for decomposition (config/entity_preservation.json) -
        # keep this list VERY restrictive
        for pattern in self._safe_decomposition_patterns:
            if pattern.search(term_lower):
                return True
        
        # Default to preservation - err on the side of caution
        return False
    
    def get_preservation_reason(self, term: str) -> Optional[str]:
        """
        Get the reason why a term should be preserved (for debugging/logging).
        
        Args:
            term: Term to evaluate
            
        Returns:
            String description of preservation reason, None if not preserved
        """
        if not self.should_preserve_entity(term):
            return None
        
        term = term.strip()
        
        if term.lower() in self.preserve_compounds_lower:
            return "known_compound"
        elif self._is_structured_identifier(term):
            return "structured_identifier"
        elif self._contains_proper_noun(term):
            return "proper_noun"
        elif term.startswith('"') and term.endswith('"'):
            return "quoted_string"
        elif any(char in term for char in ["'", "-", ".", ","]) and len(term.split()) > 1:
            return "special_characters"
        elif len(term.split()) > 1:
            return "multi_word_uncertain"
        else:
            return "unknown_preservation_reason"
    
    def split_only_if_safe(self, term: str) -> List[str]:
        """
        Split term only if it's safe to do so, otherwise return as single item.
        
        Args:
            term: Term to potentially split
            
        Returns:
            List with either the original term or safely split components
        """
        if self.should_preserve_entity(term):
            return [term]
        
        # If safe to decompose, do basic whitespace splitting
        return term.split()
    
    def validate_decomposition(self, original: str, components: List[str]) -> bool:
        """
        Validate that a proposed decomposition doesn't violate preservation rules.
        
        Args:
            original: Original term
            components: Proposed decomposed components
            
        Returns:
            True if decomposition is valid, False if it violates preservation rules
        """
        # If original should be preserved, decomposition is invalid
        if self.should_preserve_entity(original):
            return False
        
        # Check if any component should be preserved (indicating over-decomposition)
        for component in components:
            if self.should_preserve_entity(component):
                self.logger.warning(f"Decomposition would fragment preservable component '{component}' from '{original}'")
                return False
        
        return True
    
    def get_preservation_stats(self) -> Dict[str, int]:
        """Get statistics about preservation patterns (for monitoring)."""
        return {
            'compound_preservation_rules': len(self.preserve_compounds),
            'identifier_patterns': len(self._identifier_patterns)
        }