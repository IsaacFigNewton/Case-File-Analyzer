"""
Test suite for EntityPreserver - Conservative entity boundary detection.
"""

import pytest
from unittest.mock import MagicMock
import logging

from src.casefile_parser.postprocessing.triplet_parser.EntityPreserver import EntityPreserver


@pytest.fixture
def entity_preserver():
    """Create EntityPreserver instance for testing."""
    return EntityPreserver()


class TestEntityPreservation:
    """Test core entity preservation functionality."""
    
    def test_preserve_proper_nouns(self, entity_preserver):
        """Test preservation of proper nouns."""
        # Single proper nouns
        assert entity_preserver.should_preserve_entity('John') == True
        assert entity_preserver.should_preserve_entity('Smith') == True
        
        # Multiple proper nouns
        assert entity_preserver.should_preserve_entity('Jane Doe') == True
        assert entity_preserver.should_preserve_entity('Antonio Tony Bananas Bananelli') == True
        assert entity_preserver.should_preserve_entity('New York') == True
    
    def test_preserve_structured_identifiers(self, entity_preserver):
        """Test preservation of structured identifiers."""
        assert entity_preserver.should_preserve_entity('Case 2023-04785') == True
        assert entity_preserver.should_preserve_entity('Badge 1234') == True
        assert entity_preserver.should_preserve_entity('Report 567') == True
        assert entity_preserver.should_preserve_entity('Incident 789') == True
    
    def test_preserve_dates_and_times(self, entity_preserver):
        """Test preservation of date and time patterns."""
        assert entity_preserver.should_preserve_entity('12-04-2023') == True
        assert entity_preserver.should_preserve_entity('04/12/2023') == True
        assert entity_preserver.should_preserve_entity('14:30:00') == True
        assert entity_preserver.should_preserve_entity('2:30') == True
    
    def test_preserve_phone_numbers(self, entity_preserver):
        """Test preservation of phone number patterns."""
        assert entity_preserver.should_preserve_entity('555-123-4567') == True
        assert entity_preserver.should_preserve_entity('555.123.4567') == True
        assert entity_preserver.should_preserve_entity('5551234567') == True
    
    def test_preserve_addresses(self, entity_preserver):
        """Test preservation of address patterns."""
        assert entity_preserver.should_preserve_entity('123 Main Street') == True
        assert entity_preserver.should_preserve_entity('456 Oak Avenue') == True
        assert entity_preserver.should_preserve_entity('789 First Drive') == True
    
    def test_preserve_known_compounds(self, entity_preserver):
        """Test preservation of known compound terms."""
        assert entity_preserver.should_preserve_entity('Witness Tampering') == True
        assert entity_preserver.should_preserve_entity('Identity Theft') == True
        assert entity_preserver.should_preserve_entity('Apartment Complex') == True
        assert entity_preserver.should_preserve_entity('Police Officer') == True
    
    def test_preserve_quoted_strings(self, entity_preserver):
        """Test preservation of quoted strings."""
        assert entity_preserver.should_preserve_entity('"Threatening message"') == True
        assert entity_preserver.should_preserve_entity('"If You Know What\'s Good"') == True
    
    def test_preserve_special_characters(self, entity_preserver):
        """Test preservation of terms with special characters."""
        assert entity_preserver.should_preserve_entity('Mother-in-law') == True
        assert entity_preserver.should_preserve_entity('Self-defense') == True
        assert entity_preserver.should_preserve_entity('O\'Brien') == True
        assert entity_preserver.should_preserve_entity('St. Patrick\'s Day') == True


class TestSafeToDecompose:
    """Test identification of terms safe to decompose."""
    
    def test_common_words_not_preserved(self, entity_preserver):
        """Test that common single words are not preserved."""
        assert entity_preserver.should_preserve_entity('tool') == False
        assert entity_preserver.should_preserve_entity('weapon') == False
        assert entity_preserver.should_preserve_entity('evidence') == False
    
    def test_safe_decomposition_patterns(self, entity_preserver):
        """Test patterns that are safe to decompose."""
        # Simple adjective + noun patterns might be safe
        # But the preserver errs on the side of caution
        result = entity_preserver.split_only_if_safe('red car')
        # Should preserve due to uncertain decomposition
        assert len(result) == 1 or result == ['red car']
    
    def test_unsafe_decomposition_rejected(self, entity_preserver):
        """Test that unsafe decompositions are rejected."""
        # Proper nouns should never be decomposed
        result = entity_preserver.split_only_if_safe('Jane Doe')
        assert result == ['Jane Doe']
        
        result = entity_preserver.split_only_if_safe('Case 123-456')
        assert result == ['Case 123-456']


class TestDecompositionValidation:
    """Test decomposition validation functionality."""
    
    def test_valid_decomposition(self, entity_preserver):
        """Test validation of safe decompositions."""
        # Simple single words should allow decomposition
        is_valid = entity_preserver.validate_decomposition('red tool', ['red', 'tool'])
        # Result depends on preservation rules, but should not crash
        assert isinstance(is_valid, bool)
    
    def test_invalid_decomposition_proper_noun(self, entity_preserver):
        """Test rejection of decomposition that would fragment proper nouns."""
        is_valid = entity_preserver.validate_decomposition('Jane Doe', ['Jane', 'Doe'])
        assert is_valid == False
    
    def test_invalid_decomposition_preservable_component(self, entity_preserver):
        """Test rejection when component should be preserved."""
        # If original term should be preserved, decomposition is invalid
        is_valid = entity_preserver.validate_decomposition('Witness Tampering', ['Witness', 'Tampering'])
        assert is_valid == False


class TestPreservationReasons:
    """Test preservation reason tracking."""
    
    def test_proper_noun_reason(self, entity_preserver):
        """Test proper noun preservation reason."""
        reason = entity_preserver.get_preservation_reason('Jane Doe')
        assert reason == 'proper_noun'
    
    def test_known_compound_reason(self, entity_preserver):
        """Test known compound preservation reason."""
        reason = entity_preserver.get_preservation_reason('Witness Tampering')
        assert reason == 'known_compound'
    
    def test_structured_identifier_reason(self, entity_preserver):
        """Test structured identifier preservation reason."""
        reason = entity_preserver.get_preservation_reason('Case 2023-04785')
        assert reason == 'structured_identifier'
    
    def test_quoted_string_reason(self, entity_preserver):
        """Test quoted string preservation reason."""
        reason = entity_preserver.get_preservation_reason('"Threatening message"')
        assert reason == 'quoted_string'
    
    def test_no_preservation_reason(self, entity_preserver):
        """Test no preservation reason for decomposable terms."""
        reason = entity_preserver.get_preservation_reason('simple')
        assert reason is None


class TestEdgeCases:
    """Test edge cases and error handling."""
    
    def test_empty_string(self, entity_preserver):
        """Test handling of empty strings."""
        assert entity_preserver.should_preserve_entity('') == False
        assert entity_preserver.should_preserve_entity('   ') == False
    
    def test_none_value(self, entity_preserver):
        """Test handling of None values."""
        assert entity_preserver.should_preserve_entity(None) == False
    
    def test_single_character(self, entity_preserver):
        """Test handling of single characters."""
        assert entity_preserver.should_preserve_entity('A') == True  # Uppercase = proper noun
        assert entity_preserver.should_preserve_entity('a') == False
    
    def test_numbers_only(self, entity_preserver):
        """Test handling of number-only strings."""
        assert entity_preserver.should_preserve_entity('123') == False
        assert entity_preserver.should_preserve_entity('2023') == False
    
    def test_mixed_case_patterns(self, entity_preserver):
        """Test various mixed case patterns."""
        assert entity_preserver.should_preserve_entity('iPhone') == True  # Starts uppercase
        assert entity_preserver.should_preserve_entity('eBay') == True  # Contains uppercase
        assert entity_preserver.should_preserve_entity('smartphone') == False  # All lowercase


class TestPerformance:
    """Test performance characteristics."""
    
    def test_preservation_performance(self, entity_preserver):
        """Test preservation decision performance."""
        import time
        
        test_terms = [
            'Jane Doe', 'Case 2023-04785', 'Witness Tampering',
            'simple', 'tool', 'weapon', 'red car', 'blue house'
        ] * 100
        
        start_time = time.time()
        for term in test_terms:
            entity_preserver.should_preserve_entity(term)
        end_time = time.time()
        
        # Should be fast (less than 0.1 seconds for 800 checks)
        assert (end_time - start_time) < 0.1
    
    def test_regex_compilation_efficiency(self, entity_preserver):
        """Test that regex patterns are compiled efficiently."""
        # Pattern should be compiled once, not on every call
        assert hasattr(entity_preserver, '_proper_noun_pattern')
        assert hasattr(entity_preserver, '_identifier_patterns')


class TestCaseSensitivity:
    """Test case sensitivity handling."""
    
    def test_case_insensitive_identifiers(self, entity_preserver):
        """Test case insensitive identifier matching."""
        assert entity_preserver.should_preserve_entity('case 2023-04785') == True
        assert entity_preserver.should_preserve_entity('CASE 2023-04785') == True
        assert entity_preserver.should_preserve_entity('Badge 1234') == True
        assert entity_preserver.should_preserve_entity('badge 1234') == True
    
    def test_case_insensitive_compounds(self, entity_preserver):
        """Test case insensitive compound term matching."""
        assert entity_preserver.should_preserve_entity('witness tampering') == True
        assert entity_preserver.should_preserve_entity('WITNESS TAMPERING') == True
        assert entity_preserver.should_preserve_entity('Witness Tampering') == True


class TestStatistics:
    """Test statistics functionality."""
    
    def test_preservation_stats_structure(self, entity_preserver):
        """Test structure of preservation statistics."""
        stats = entity_preserver.get_preservation_stats()
        
        assert isinstance(stats, dict)
        assert 'compound_preservation_rules' in stats
        assert 'identifier_patterns' in stats
        assert isinstance(stats['compound_preservation_rules'], int)
        assert isinstance(stats['identifier_patterns'], int)
    
    def test_preservation_stats_content(self, entity_preserver):
        """Test content of preservation statistics."""
        stats = entity_preserver.get_preservation_stats()
        
        # Should have some compound rules
        assert stats['compound_preservation_rules'] > 0
        # Should have some identifier patterns
        assert stats['identifier_patterns'] > 0


if __name__ == '__main__':
    pytest.main([__file__])