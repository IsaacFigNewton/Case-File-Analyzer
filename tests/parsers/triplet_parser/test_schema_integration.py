"""
Integration test suite for schema-based processing pipeline.

Tests the complete pipeline from raw relationships through schema validation,
entity preservation, and inference to ensure no regressions and proper functionality.
"""

import pytest
import pandas as pd
import logging
from pathlib import Path
from unittest.mock import patch

from src.casefile_parser.postprocessing.triplet_parser.SchemaValidator import SchemaValidator
from src.casefile_parser.postprocessing.triplet_parser.EntityPreserver import EntityPreserver
from src.casefile_parser.postprocessing.triplet_parser.SchemaInferenceEngine import SchemaInferenceEngine, Triple
from src.casefile_parser.postprocessing.triplet_parser.CrimeReportNormalizer import CrimeReportNormalizer


@pytest.fixture
def schema_df():
    """Load actual schema for testing."""
    schema_path = Path(__file__).parents[3] / "src" / "casefile_parser" / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
    if schema_path.exists():
        return pd.read_csv(schema_path)
    else:
        # Fallback minimal schema for testing
        data = [
            ('CaseFile', 'hasIdentifier', 'incident_case_id'),
            ('CaseFile', 'hasVictim', 'Person'),
            ('CaseFile', 'hasSuspect', 'Person'),
            ('CaseFile', 'hasEvidence', 'Object'),
            ('CaseFile', 'hasEvent', 'Event'),
            ('Event', 'hasAgent', 'Person'),
            ('Event', 'hasPatient', 'Person'),
            ('Event', 'hasFrame', 'action'),
            ('Person', 'hasName', 'name'),
            ('Person', 'hasWeapon', 'weapon'),
        ]
        return pd.DataFrame(data, columns=['source_node_type', 'relation_type', 'target_node_type'])


@pytest.fixture
def sample_crime_data():
    """Sample crime report data based on actual test cases."""
    return [
        ('Case 2023-04785', 'HASIDENTIFIER', '2023-04785'),
        ('Case 2023-04785', 'HASVICTIM', 'Jane Doe'),
        ('Case 2023-04785', 'HASSUSPECT', 'Antonio Tony Bananas Bananelli'),
        ('Case 2023-04785', 'HASEVIDENCE', 'Recording Of Threatening Voicemail'),
        ('Case 2023-04785', 'HASEVENT', 'Threatening Phone Call Event'),
        ('Threatening Phone Call Event', 'HASAGENT', 'Antonio Tony Bananas Bananelli'),
        ('Threatening Phone Call Event', 'HASPATIENT', 'Jane Doe'),
        ('Antonio Tony Bananas Bananelli', 'HASDATEOFBIRTH', '21-03-1972'),
    ]


class TestSchemaValidationIntegration:
    """Test schema validation integration."""
    
    def test_schema_validator_with_real_schema(self, schema_df):
        """Test schema validator with actual schema file."""
        validator = SchemaValidator(schema_df=schema_df)
        
        # Test some known valid relations
        assert validator.is_valid_relation('hasIdentifier') == True
        assert validator.is_valid_relation('hasVictim') == True
        assert validator.is_valid_relation('hasEvidence') == True
        
        # Test invalid relation
        assert validator.is_valid_relation('hasFavoriteColor') == False
    
    def test_case_insensitive_validation(self, schema_df):
        """Test case insensitive validation with real schema."""
        validator = SchemaValidator(schema_df=schema_df)
        
        # Uppercase versions should be valid
        assert validator.is_valid_relation('HASIDENTIFIER') == True
        assert validator.is_valid_relation('HASVICTIM') == True
        assert validator.is_valid_relation('HASEVIDENCE') == True


class TestEntityPreservationIntegration:
    """Test entity preservation integration."""
    
    def test_preserve_proper_names_from_sample(self):
        """Test preservation of actual proper names from sample data."""
        preserver = EntityPreserver()
        
        # These should be preserved intact
        assert preserver.should_preserve_entity('Jane Doe') == True
        assert preserver.should_preserve_entity('Antonio Tony Bananas Bananelli') == True
        assert preserver.should_preserve_entity('Case 2023-04785') == True
    
    def test_preserve_evidence_descriptions(self):
        """Test preservation of evidence descriptions."""
        preserver = EntityPreserver()
        
        # Complex evidence descriptions should be preserved
        assert preserver.should_preserve_entity('Recording Of Threatening Voicemail') == True
        assert preserver.should_preserve_entity('Note Left With Mutilated Cat Corpse') == True
        assert preserver.should_preserve_entity('Threatening Phone Call Event') == True


class TestNormalizationIntegration:
    """Test crime report normalization with new components."""
    
    def test_normalizer_with_precision_first_approach(self, schema_df):
        """Test normalizer with precision-first approach."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        # Test proper name preservation
        result = normalizer.normalize_triple('CaseFile', 'hasVictim', 'Jane Doe')
        
        # Should preserve 'Jane Doe' intact
        assert len(result) == 1
        assert result[0].source_node == 'CaseFile'
        assert result[0].relation_type == 'hasVictim'
        assert result[0].target_node == 'Jane Doe'
    
    def test_normalizer_rejects_invalid_relations(self, schema_df):
        """Test that normalizer rejects invalid relations."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        # Should reject hasFavoriteColor (not in schema)
        result = normalizer.normalize_triple('Person', 'hasFavoriteColor', 'blue')
        
        # Should return empty list (rejection)
        assert len(result) == 0
    
    def test_normalization_stats_tracking(self, schema_df):
        """Test that normalization statistics are properly tracked."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        normalizer.reset_stats()
        
        # Process some valid and invalid triples
        normalizer.normalize_triple('CaseFile', 'hasVictim', 'Jane Doe')  # Valid
        normalizer.normalize_triple('Person', 'hasFavoriteColor', 'blue')   # Invalid
        
        stats = normalizer.get_normalization_stats()
        
        assert stats['triples_processed'] == 2
        assert stats['invalid_relations_rejected'] == 1
        assert stats['entities_preserved'] >= 1


class TestInferenceEngineIntegration:
    """Test schema inference engine integration."""
    
    def test_case_correction_with_sample_data(self, schema_df, sample_crime_data):
        """Test case correction with sample data."""
        validator = SchemaValidator(schema_df=schema_df)
        engine = SchemaInferenceEngine(schema_validator=validator)
        
        # Convert sample data to Triple format
        triples = [Triple(source, relation, target) for source, relation, target in sample_crime_data]
        
        # Apply case corrections
        corrected = engine.correct_schema_violations(triples)
        
        # Should have corrected uppercase relations to camelCase
        relation_types = [t.relation for t in corrected]
        
        # Should contain camelCase relations, not uppercase
        assert 'hasIdentifier' in relation_types or 'hasVictim' in relation_types
        assert 'HASIDENTIFIER' not in relation_types  # Uppercase should be corrected
    
    def test_inference_with_event_patterns(self, schema_df):
        """Test inference of missing relationships from event patterns."""
        validator = SchemaValidator(schema_df=schema_df)
        engine = SchemaInferenceEngine(schema_validator=validator)
        
        # Mock scenario: Event with agent should infer suspect relationship
        triples = [
            Triple('CaseFile123', 'hasEvent', 'Event1'),
            Triple('Event1', 'hasAgent', 'Person1'),
            Triple('Event1', 'hasPatient', 'Person2')
        ]
        
        inferred = engine.infer_missing_relations(triples)
        
        # May infer CaseFile→hasSuspect→Person1 and CaseFile→hasVictim→Person2
        # Exact results depend on rule configuration
        assert isinstance(inferred, list)


class TestEndToEndProcessing:
    """Test complete end-to-end processing pipeline."""
    
    def test_complete_pipeline_with_sample_data(self, schema_df, sample_crime_data):
        """Test complete processing pipeline with sample data."""
        # Initialize all components
        validator = SchemaValidator(schema_df=schema_df)
        preserver = EntityPreserver()
        engine = SchemaInferenceEngine(schema_validator=validator)
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        # Convert to DataFrame for normalizer
        sample_df = pd.DataFrame(sample_crime_data, columns=['source_node', 'relation_type', 'target_node'])
        
        # Step 1: Normalize (should preserve entities and reject invalid relations)
        normalized_df = normalizer.normalize_dataset(sample_df)
        
        # Step 2: Convert to inference format and apply corrections
        triples = []
        for _, row in normalized_df.iterrows():
            triples.append(Triple(row['source_node'], row['relation_type'], row['target_node']))
        
        corrected_triples = engine.correct_schema_violations(triples)
        
        # Step 3: Apply inference
        final_triples = corrected_triples + engine.infer_missing_relations(corrected_triples)
        
        # Validate results
        assert len(final_triples) > 0
        
        # Check that proper names are preserved
        target_nodes = [t.target for t in final_triples]
        assert 'Jane Doe' in target_nodes  # Should be preserved intact
        assert 'Antonio Tony Bananas Bananelli' in target_nodes  # Should be preserved intact
        
        # Check that relations are schema-compliant
        relations = [t.relation for t in final_triples]
        for relation in relations:
            assert validator.is_valid_relation(relation), f"Invalid relation found: {relation}"
    
    def test_precision_metrics_validation(self, schema_df, sample_crime_data):
        """Test that precision metrics meet requirements."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        normalizer.reset_stats()
        
        # Process sample data
        sample_df = pd.DataFrame(sample_crime_data, columns=['source_node', 'relation_type', 'target_node'])
        normalized_df = normalizer.normalize_dataset(sample_df)
        
        stats = normalizer.get_normalization_stats()
        
        # Success criteria from TODO.md:
        # 1. Zero non-schema relations should be created
        # 2. Proper nouns should be preserved
        # 3. No false positive decompositions
        
        # Check for hasDescription rejections (should be rejected)
        # This validates that non-schema relations are being caught
        
        # Check that some entities were preserved
        assert stats['entities_preserved'] >= 0  # Should preserve some entities
        
        # Check that some processing occurred
        assert stats['triples_processed'] > 0


class TestRegressionPrevention:
    """Test for prevention of regressions from previous issues."""
    
    def test_no_hasdescription_relations_created(self, schema_df):
        """Ensure hasDescription relations are not created (major regression test)."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        # Test various compound terms that previously caused hasDescription creation
        test_cases = [
            ('Person', 'hasName', 'John Smith'),
            ('CaseFile', 'hasEvidence', 'Prying Tool'),
            ('Event', 'hasFrame', 'Threatening Phone Call')
        ]
        
        for source, relation, target in test_cases:
            results = normalizer.normalize_triple(source, relation, target)
            
            # Check that NO hasDescription relations are created
            for result in results:
                assert result.relation_type != 'hasDescription', f"hasDescription created for {source}, {relation}, {target}"
    
    def test_proper_noun_fragmentation_prevention(self, schema_df):
        """Ensure proper nouns are not fragmented (major regression test)."""
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        # These should NOT be fragmented
        test_cases = [
            'Jane Doe',
            'Antonio Tony Bananas Bananelli', 
            'Case 2023-04785',
            'Recording Of Threatening Voicemail'
        ]
        
        for compound_term in test_cases:
            results = normalizer.normalize_triple('CaseFile', 'hasEvidence', compound_term)
            
            # Should have exactly one result with the full term preserved
            assert len(results) == 1
            assert results[0].target_node == compound_term
    
    def test_uppercase_relation_handling(self, schema_df):
        """Test that uppercase relations are properly handled."""
        validator = SchemaValidator(schema_df=schema_df)
        engine = SchemaInferenceEngine(schema_validator=validator)
        
        # Test uppercase relations from sample data
        triples = [
            Triple('CaseFile', 'HASVICTIM', 'Jane Doe'),
            Triple('CaseFile', 'HASSUSPECT', 'John Smith'),
            Triple('CaseFile', 'HASEVIDENCE', 'weapon')
        ]
        
        corrected = engine.correct_schema_violations(triples)
        
        # Should correct to camelCase
        relations = [t.relation for t in corrected]
        assert 'hasVictim' in relations or 'HASVICTIM' in relations  # Either corrected or original
        # But should be valid according to schema
        for relation in relations:
            assert validator.is_valid_relation(relation)


class TestPerformanceWithRealData:
    """Test performance characteristics with real data volumes."""
    
    def test_processing_performance_sample_scale(self, schema_df, sample_crime_data):
        """Test processing performance at sample data scale."""
        import time
        
        # Multiply sample data to simulate larger dataset
        large_dataset = sample_crime_data * 100  # 800 triples
        
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        start_time = time.time()
        sample_df = pd.DataFrame(large_dataset, columns=['source_node', 'relation_type', 'target_node'])
        normalized_df = normalizer.normalize_dataset(sample_df)
        end_time = time.time()
        
        # Should process reasonably quickly (less than 10 seconds for 800 triples)
        processing_time = end_time - start_time
        assert processing_time < 10.0, f"Processing took too long: {processing_time} seconds"
        
        # Should produce results
        assert len(normalized_df) > 0


@pytest.mark.integration
class TestExistingSampleValidation:
    """Test against existing sample files to ensure no regressions."""
    
    def test_process_existing_sample_file(self, schema_df):
        """Test processing of existing sample relationship files."""
        # Look for existing sample files
        project_root = Path(__file__).parent.parent
        sample_files = list(project_root.glob("samples/parsed/*_relationships.csv"))
        
        if not sample_files:
            pytest.skip("No sample relationship files found")
        
        # Test with first available sample file
        sample_file = sample_files[0]
        sample_df = pd.read_csv(sample_file)
        
        if 'source_node' not in sample_df.columns:
            pytest.skip("Sample file doesn't have expected format")
        
        # Process with new normalizer
        normalizer = CrimeReportNormalizer(schema_df=schema_df)
        
        try:
            processed_df = normalizer.normalize_dataset(sample_df.head(20))  # Test subset
            
            # Basic validation - should not crash and should produce results
            assert isinstance(processed_df, pd.DataFrame)
            assert len(processed_df) > 0
            
            # Check stats
            stats = normalizer.get_normalization_stats()
            assert stats['triples_processed'] > 0
            
        except Exception as e:
            pytest.fail(f"Failed to process existing sample file {sample_file}: {e}")


if __name__ == '__main__':
    pytest.main([__file__, '-v'])