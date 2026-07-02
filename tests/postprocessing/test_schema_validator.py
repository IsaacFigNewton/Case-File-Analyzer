"""
Test suite for SchemaValidator - Strict schema compliance enforcement.
"""

import pytest
import pandas as pd
from unittest.mock import MagicMock
import logging

from src.casefile_parser.postprocessing.triplet_parser.SchemaValidator import SchemaValidator


@pytest.fixture
def sample_schema_df():
    """Create sample schema DataFrame for testing."""
    data = [
        ('CaseFile', 'hasIdentifier', 'incident_case_id'),
        ('CaseFile', 'hasVictim', 'Person'),
        ('CaseFile', 'hasSuspect', 'Person'),
        ('CaseFile', 'hasEvidence', 'Object'),
        ('Event', 'hasAgent', 'Person'),
        ('Event', 'hasPatient', 'Person'),
        ('Event', 'hasFrame', 'action'),
        ('Person', 'hasName', 'name'),
        ('Person', 'hasWeapon', 'weapon'),
        ('Object', 'subClassOf', 'item')
    ]
    return pd.DataFrame(data, columns=['source_node_type', 'relation_type', 'target_node_type'])


@pytest.fixture
def schema_validator(sample_schema_df):
    """Create SchemaValidator instance for testing."""
    return SchemaValidator(schema_df=sample_schema_df)


class TestSchemaValidatorInitialization:
    """Test schema validator initialization."""
    
    def test_init_with_dataframe(self, sample_schema_df):
        """Test initialization with DataFrame."""
        validator = SchemaValidator(schema_df=sample_schema_df)
        
        assert validator.schema_df is not None
        assert len(validator.valid_relations) > 0
        assert 'hasIdentifier' in validator.valid_relations
        assert 'hasVictim' in validator.valid_relations
    
    def test_init_with_file(self, tmp_path, sample_schema_df):
        """Test initialization with CSV file."""
        schema_file = tmp_path / "test_schema.csv"
        sample_schema_df.to_csv(schema_file, index=False)
        
        validator = SchemaValidator(schema_file=str(schema_file))
        
        assert validator.schema_df is not None
        assert len(validator.valid_relations) > 0
    
    def test_init_with_invalid_file(self):
        """Test initialization with non-existent file."""
        with pytest.raises(FileNotFoundError):
            SchemaValidator(schema_file="non_existent_file.csv")
    
    def test_case_insensitive_relations(self, schema_validator):
        """Test that both camelCase and uppercase relations are recognized."""
        assert schema_validator.is_valid_relation('hasIdentifier')
        assert schema_validator.is_valid_relation('HASIDENTIFIER')
        assert schema_validator.is_valid_relation('hasidentifier')


class TestRelationValidation:
    """Test relation validation functionality."""
    
    def test_valid_relations(self, schema_validator):
        """Test recognition of valid relations."""
        assert schema_validator.is_valid_relation('hasIdentifier') == True
        assert schema_validator.is_valid_relation('hasVictim') == True
        assert schema_validator.is_valid_relation('hasEvidence') == True
    
    def test_invalid_relations(self, schema_validator):
        """Test rejection of invalid relations."""
        assert schema_validator.is_valid_relation('hasDescription') == False
        assert schema_validator.is_valid_relation('invalidRelation') == False
        assert schema_validator.is_valid_relation('') == False
    
    def test_case_variations(self, schema_validator):
        """Test case-insensitive validation."""
        assert schema_validator.is_valid_relation('HASVICTIM') == True
        assert schema_validator.is_valid_relation('hasvictim') == True
        assert schema_validator.is_valid_relation('HasVictim') == True


class TestTripleValidation:
    """Test comprehensive triple validation."""
    
    def test_valid_triple_basic(self, schema_validator):
        """Test validation of basic valid triple."""
        result = schema_validator.validate_triple('CaseFile', 'hasVictim', 'Person')
        
        assert result['is_valid'] == True
        assert len(result['errors']) == 0
    
    def test_invalid_relation_triple(self, schema_validator):
        """Test validation of triple with invalid relation."""
        result = schema_validator.validate_triple('CaseFile', 'hasDescription', 'some_description')
        
        assert result['is_valid'] == False
        assert len(result['errors']) > 0
        assert 'Invalid relation' in result['errors'][0]
    
    def test_case_correction_suggestion(self, schema_validator):
        """Test case correction suggestions."""
        result = schema_validator.validate_triple('CaseFile', 'HASVICTIM', 'Person')
        
        # Should be valid due to case-insensitive matching
        assert result['is_valid'] == True


class TestTripleFiltering:
    """Test triple filtering functionality."""
    
    def test_filter_valid_triples(self, schema_validator):
        """Test filtering of valid vs invalid triples."""
        triples = [
            ('CaseFile', 'hasVictim', 'Person'),
            ('CaseFile', 'hasDescription', 'some_desc'),  # Invalid
            ('Event', 'hasAgent', 'Person'),
            ('Person', 'invalidRelation', 'value'),  # Invalid
            ('Object', 'subClassOf', 'item')
        ]
        
        valid, invalid = schema_validator.filter_valid_triples(triples)
        
        assert len(valid) == 3
        assert len(invalid) == 2
        
        # Check valid triples
        assert ('CaseFile', 'hasVictim', 'Person') in valid
        assert ('Event', 'hasAgent', 'Person') in valid
        assert ('Object', 'subClassOf', 'item') in valid
        
        # Check invalid triples
        assert ('CaseFile', 'hasDescription', 'some_desc') in invalid
        assert ('Person', 'invalidRelation', 'value') in invalid
    
    def test_empty_triple_list(self, schema_validator):
        """Test filtering empty triple list."""
        valid, invalid = schema_validator.filter_valid_triples([])
        
        assert len(valid) == 0
        assert len(invalid) == 0


class TestNodeTypes:
    """Test node type extraction and validation."""
    
    def test_node_type_extraction(self, schema_validator):
        """Test extraction of node types from schema."""
        node_types = schema_validator.get_node_types()
        
        assert 'CaseFile' in node_types
        assert 'Event' in node_types
        assert 'Person' in node_types
        assert 'Object' in node_types
    
    def test_lowercase_targets_excluded(self):
        """Test that lowercase target types are not included as node types."""
        data = [
            ('CaseFile', 'hasIdentifier', 'incident_case_id'),  # lowercase target
            ('Person', 'hasName', 'name'),  # lowercase target
            ('CaseFile', 'hasVictim', 'Person'),  # uppercase target
        ]
        schema_df = pd.DataFrame(data, columns=['source_node_type', 'relation_type', 'target_node_type'])
        validator = SchemaValidator(schema_df=schema_df)
        
        node_types = validator.get_node_types()
        
        assert 'CaseFile' in node_types
        assert 'Person' in node_types
        assert 'incident_case_id' not in node_types  # lowercase should be excluded
        assert 'name' not in node_types  # lowercase should be excluded


class TestSchemaSummary:
    """Test schema summary functionality."""
    
    def test_schema_summary_structure(self, schema_validator):
        """Test structure of schema summary."""
        summary = schema_validator.get_schema_summary()
        
        required_keys = ['total_patterns', 'unique_relations', 'unique_source_types', 
                        'unique_target_types', 'node_types', 'sample_relations']
        
        for key in required_keys:
            assert key in summary
        
        assert isinstance(summary['node_types'], list)
        assert isinstance(summary['sample_relations'], list)
        assert summary['total_patterns'] > 0
    
    def test_schema_summary_content(self, schema_validator):
        """Test content of schema summary."""
        summary = schema_validator.get_schema_summary()
        
        assert summary['total_patterns'] == 10  # Based on sample schema
        assert 'CaseFile' in summary['node_types']
        assert 'hasIdentifier' in summary['sample_relations'] or 'hasVictim' in summary['sample_relations']


class TestErrorHandling:
    """Test error handling and edge cases."""
    
    def test_malformed_schema_file(self, tmp_path):
        """Test handling of malformed schema file."""
        malformed_file = tmp_path / "malformed.csv"
        malformed_file.write_text("invalid,csv,data,missing,column")
        
        with pytest.raises(ValueError, match="Schema must contain columns"):
            SchemaValidator(schema_file=str(malformed_file))
    
    def test_empty_schema(self):
        """Test handling of empty schema."""
        empty_schema = pd.DataFrame(columns=['source_node_type', 'relation_type', 'target_node_type'])
        validator = SchemaValidator(schema_df=empty_schema)
        
        assert len(validator.get_valid_relations()) == 0
        assert len(validator.get_node_types()) == 0
    
    def test_none_values_in_schema(self):
        """Test handling of None values in schema."""
        data = [
            ('CaseFile', 'hasIdentifier', None),
            (None, 'hasVictim', 'Person'),
            ('Person', None, 'name')
        ]
        schema_df = pd.DataFrame(data, columns=['source_node_type', 'relation_type', 'target_node_type'])
        
        # Should not crash with None values
        validator = SchemaValidator(schema_df=schema_df)
        assert validator is not None


class TestPerformance:
    """Test performance characteristics."""
    
    def test_large_schema_performance(self):
        """Test performance with large schema."""
        # Create large schema
        data = []
        for i in range(1000):
            data.append((f'Entity{i}', f'relation{i}', f'target{i}'))
        
        large_schema = pd.DataFrame(data, columns=['source_node_type', 'relation_type', 'target_node_type'])
        validator = SchemaValidator(schema_df=large_schema)
        
        # Test O(1) lookup performance
        import time
        start_time = time.time()
        for i in range(100):
            validator.is_valid_relation('relation500')
        end_time = time.time()
        
        # Should be very fast (less than 0.1 seconds for 100 lookups)
        assert (end_time - start_time) < 0.1
    
    def test_batch_filtering_performance(self, schema_validator):
        """Test performance of batch triple filtering."""
        # Create large batch of triples
        large_triple_batch = []
        for i in range(1000):
            if i % 2 == 0:
                large_triple_batch.append(('CaseFile', 'hasVictim', f'Person{i}'))
            else:
                large_triple_batch.append(('CaseFile', 'invalidRelation', f'Value{i}'))
        
        import time
        start_time = time.time()
        valid, invalid = schema_validator.filter_valid_triples(large_triple_batch)
        end_time = time.time()
        
        # Should complete reasonably quickly
        assert (end_time - start_time) < 1.0  # Less than 1 second
        assert len(valid) == 500
        assert len(invalid) == 500


if __name__ == '__main__':
    pytest.main([__file__])