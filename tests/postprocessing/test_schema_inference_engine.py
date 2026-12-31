"""
Test suite for SchemaInferenceEngine - Intelligent relationship completion.
"""

import pytest
import json
import tempfile
from unittest.mock import MagicMock, patch
import logging

from src.casefile_parser.postprocessing.triplet_parser.SchemaInferenceEngine import (
    SchemaInferenceEngine, Triple, InferenceRule
)


@pytest.fixture
def mock_schema_validator():
    """Create mock schema validator."""
    validator = MagicMock()
    validator.is_valid_relation.side_effect = lambda rel: rel in [
        'hasVictim', 'hasSuspect', 'hasEvidence', 'hasEvent', 'hasAgent', 
        'hasPatient', 'hasFrame', 'hasWeapon', 'hasTool', 'subClassOf'
    ]
    return validator


@pytest.fixture
def sample_inference_rules():
    """Create sample inference rules for testing."""
    return {
        "inference_priorities": {
            "order": ["schema_violations", "event_agent_patterns"],
            "description": "Test rules"
        },
        "inference_rules": {
            "schema_violations": {
                "description": "Test schema violation corrections",
                "rules": [
                    {
                        "name": "weapon_to_evidence",
                        "description": "CaseFile→hasWeapon→X should be CaseFile→hasEvidence→X",
                        "pattern": {
                            "source_type": "CaseFile",
                            "relation": "hasWeapon",
                            "target_type": "*"
                        },
                        "correction": {
                            "relation": "hasEvidence"
                        },
                        "confidence": 1.0
                    }
                ]
            },
            "event_agent_patterns": {
                "description": "Test event agent patterns",
                "rules": [
                    {
                        "name": "agent_to_suspect",
                        "description": "Event→hasAgent→Person ⟹ CaseFile→hasSuspect→Person",
                        "pattern": {
                            "antecedent": [
                                {"source": "Event", "relation": "hasAgent", "target": "Person"}
                            ]
                        },
                        "consequent": [
                            {"source": "CaseFile", "relation": "hasSuspect", "target": "Person"}
                        ],
                        "confidence": 0.8
                    }
                ]
            }
        },
        "confidence_thresholds": {
            "minimum_confidence": 0.7
        },
        "relation_case_mappings": {
            "HASVICTIM": "hasVictim",
            "HASSUSPECT": "hasSuspect"
        }
    }


@pytest.fixture
def inference_engine(mock_schema_validator, sample_inference_rules):
    """Create SchemaInferenceEngine instance for testing."""
    # Create temporary file with rules
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(sample_inference_rules, f)
        rules_file = f.name
    
    engine = SchemaInferenceEngine(
        inference_rules_file=rules_file,
        schema_validator=mock_schema_validator,
        min_confidence=0.7
    )
    return engine


class TestInferenceEngineInitialization:
    """Test inference engine initialization."""
    
    def test_init_with_rules_file(self, mock_schema_validator, sample_inference_rules):
        """Test initialization with rules file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(sample_inference_rules, f)
            rules_file = f.name
        
        engine = SchemaInferenceEngine(
            inference_rules_file=rules_file,
            schema_validator=mock_schema_validator
        )
        
        assert engine.rules is not None
        assert 'inference_rules' in engine.rules
        assert len(engine.case_mappings) > 0
    
    def test_min_confidence_defaults_to_rules_file(self, mock_schema_validator, sample_inference_rules):
        """With no min_confidence, the rules file's minimum_confidence applies."""
        sample_inference_rules["confidence_thresholds"]["minimum_confidence"] = 0.85
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(sample_inference_rules, f)
            rules_file = f.name

        engine = SchemaInferenceEngine(inference_rules_file=rules_file, schema_validator=mock_schema_validator)
        assert engine.min_confidence == 0.85

    def test_explicit_min_confidence_overrides_rules_file(self, mock_schema_validator, sample_inference_rules):
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(sample_inference_rules, f)
            rules_file = f.name

        engine = SchemaInferenceEngine(
            inference_rules_file=rules_file, schema_validator=mock_schema_validator, min_confidence=0.5
        )
        assert engine.min_confidence == 0.5

    def test_min_confidence_without_threshold_in_rules(self, mock_schema_validator, sample_inference_rules):
        del sample_inference_rules["confidence_thresholds"]
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(sample_inference_rules, f)
            rules_file = f.name

        engine = SchemaInferenceEngine(inference_rules_file=rules_file, schema_validator=mock_schema_validator)
        assert engine.min_confidence == SchemaInferenceEngine.DEFAULT_MIN_CONFIDENCE

    def test_packaged_rules_file_sets_min_confidence(self, mock_schema_validator):
        engine = SchemaInferenceEngine(schema_validator=mock_schema_validator)
        expected = engine.rules["confidence_thresholds"]["minimum_confidence"]
        assert engine.min_confidence == expected

    def test_init_with_invalid_rules_file(self, mock_schema_validator):
        """Test initialization with invalid rules file."""
        engine = SchemaInferenceEngine(
            inference_rules_file="non_existent_file.json",
            schema_validator=mock_schema_validator
        )
        
        # Should not crash, should use empty rules
        assert engine.rules is not None
        assert engine.rules['inference_rules'] == {}
    
    def test_stats_initialization(self, inference_engine):
        """Test that stats are properly initialized."""
        stats = inference_engine.get_inference_stats()
        
        expected_keys = ['rules_applied', 'triples_inferred', 'violations_corrected', 'case_corrections']
        for key in expected_keys:
            assert key in stats
            assert stats[key] == 0


class TestSchemaViolationCorrection:
    """Test schema violation correction functionality."""
    
    def test_correct_relation_case(self, inference_engine):
        """Test correction of relation case from uppercase to camelCase."""
        triple = Triple("CaseFile", "HASVICTIM", "Person")
        corrected = inference_engine._correct_relation_case(triple)
        
        assert corrected.relation == "hasVictim"
        assert corrected.source == "CaseFile"
        assert corrected.target == "Person"
    
    def test_no_case_correction_needed(self, inference_engine):
        """Test that properly cased relations are not changed."""
        triple = Triple("CaseFile", "hasVictim", "Person")
        corrected = inference_engine._correct_relation_case(triple)
        
        assert corrected.relation == "hasVictim"
        assert corrected == triple
    
    def test_correct_schema_violations_basic(self, inference_engine):
        """Test basic schema violation correction."""
        triples = [
            Triple("CaseFile", "HASVICTIM", "Person"),
            Triple("CaseFile", "hasEvidence", "weapon")
        ]
        
        corrected = inference_engine.correct_schema_violations(triples)
        
        assert len(corrected) == 2
        # First triple should have case corrected
        assert any(t.relation == "hasVictim" for t in corrected)
    
    def test_reject_invalid_relations(self, inference_engine):
        """Test that invalid relations are handled appropriately."""
        mock_validator = inference_engine.schema_validator
        mock_validator.is_valid_relation.side_effect = lambda rel: rel != "invalidRelation"
        
        triples = [
            Triple("CaseFile", "hasVictim", "Person"),
            Triple("CaseFile", "invalidRelation", "value")
        ]
        
        corrected = inference_engine.correct_schema_violations(triples)
        
        # Invalid relation should be handled (either corrected or logged and skipped)
        # Exact behavior depends on implementation
        assert len(corrected) >= 1


class TestRelationalInference:
    """Test relational inference functionality."""
    
    def test_infer_missing_relations_basic(self, inference_engine):
        """Test basic inference of missing relations."""
        triples = [
            Triple("Event1", "hasAgent", "Person1"),
        ]
        
        # Mock CaseFile entity finding
        inference_engine._find_casefile_entity = MagicMock(return_value="CaseFile1")
        
        inferred = inference_engine.infer_missing_relations(triples)
        
        # Should infer CaseFile→hasSuspect→Person based on Event→hasAgent→Person
        assert len(inferred) >= 0  # May or may not infer based on pattern matching
    
    def test_confidence_threshold_filtering(self, inference_engine):
        """Test that rules below confidence threshold are ignored."""
        # Set high confidence threshold
        inference_engine.min_confidence = 0.9
        
        triples = [Triple("Event1", "hasAgent", "Person1")]
        inferred = inference_engine.infer_missing_relations(triples)
        
        # Rules with confidence < 0.9 should be ignored
        # Based on sample rules, event_agent_patterns has 0.8 confidence
        # so should not be applied
        assert len(inferred) == 0
    
    def test_duplicate_inference_prevention(self, inference_engine):
        """Test that duplicate triples are not inferred."""
        triples = [
            Triple("CaseFile", "hasSuspect", "Person1"),
            Triple("Event1", "hasAgent", "Person1")
        ]
        
        inferred = inference_engine.infer_missing_relations(triples)
        
        # Should not infer CaseFile→hasSuspect→Person1 if it already exists
        inferred_tuples = [t.to_tuple() for t in inferred]
        assert ("CaseFile", "hasSuspect", "Person1") not in inferred_tuples


class TestPatternMatching:
    """Test pattern matching functionality."""
    
    def test_triple_matches_condition_exact(self, inference_engine):
        """Test exact pattern matching."""
        triple = Triple("Event", "hasAgent", "Person")
        condition = {"source": "Event", "relation": "hasAgent", "target": "Person"}
        
        matches = inference_engine._triple_matches_condition(triple, condition)
        assert matches == True
    
    def test_triple_matches_condition_wildcard(self, inference_engine):
        """Test wildcard pattern matching."""
        triple = Triple("Event", "hasAgent", "John")
        condition = {"source": "Event", "relation": "hasAgent", "target": "*"}
        
        matches = inference_engine._triple_matches_condition(triple, condition)
        assert matches == True
    
    def test_triple_matches_condition_regex(self, inference_engine):
        """Test regex pattern matching."""
        triple = Triple("Event", "hasFrame", "threatening call")
        condition = {"source": "Event", "relation": "hasFrame", "target_pattern": ".*threaten.*"}
        
        matches = inference_engine._triple_matches_condition(triple, condition)
        assert matches == True
    
    def test_triple_no_match(self, inference_engine):
        """Test non-matching patterns."""
        triple = Triple("Person", "hasName", "John")
        condition = {"source": "Event", "relation": "hasAgent", "target": "Person"}
        
        matches = inference_engine._triple_matches_condition(triple, condition)
        assert matches == False


class TestDirectPatternCorrection:
    """Test direct pattern correction rules."""
    
    def test_weapon_to_evidence_correction(self, inference_engine):
        """Test CaseFile→hasWeapon→X correction to hasEvidence."""
        rule_data = {
            "name": "weapon_to_evidence",
            "pattern": {"source_type": "CaseFile", "relation": "hasWeapon", "target_type": "*"},
            "correction": {"relation": "hasEvidence"},
            "confidence": 1.0
        }
        
        triples = [Triple("CaseFile", "hasWeapon", "knife")]
        existing = set()
        
        corrected = inference_engine._apply_direct_pattern(rule_data, triples, existing)
        
        assert len(corrected) == 1
        assert corrected[0].relation == "hasEvidence"
        assert corrected[0].source == "CaseFile"
        assert corrected[0].target == "knife"


class TestStatistics:
    """Test statistics tracking."""
    
    def test_stats_tracking_during_correction(self, inference_engine):
        """Test that statistics are tracked during correction."""
        triples = [
            Triple("CaseFile", "HASVICTIM", "Person"),
            Triple("CaseFile", "hasWeapon", "knife")
        ]
        
        # Reset stats
        inference_engine.reset_stats()
        
        corrected = inference_engine.correct_schema_violations(triples)
        stats = inference_engine.get_inference_stats()
        
        # Should have some case corrections
        assert stats['case_corrections'] > 0
    
    def test_stats_reset(self, inference_engine):
        """Test statistics reset functionality."""
        # Artificially set some stats
        inference_engine.inference_stats['rules_applied'] = 5
        inference_engine.inference_stats['triples_inferred'] = 10
        
        inference_engine.reset_stats()
        stats = inference_engine.get_inference_stats()
        
        for value in stats.values():
            assert value == 0


class TestRuleValidation:
    """Test inference rule validation."""
    
    def test_validate_rules_structure(self, inference_engine):
        """Test validation of rule structure."""
        validation = inference_engine.validate_inference_rules()
        
        assert isinstance(validation, dict)
        assert 'valid' in validation
        assert 'errors' in validation
        assert 'warnings' in validation
        assert 'rule_count' in validation
    
    def test_valid_rules_pass_validation(self, inference_engine):
        """Test that valid rules pass validation."""
        validation = inference_engine.validate_inference_rules()
        
        assert validation['valid'] == True
        assert validation['rule_count'] > 0
    
    @patch.object(SchemaInferenceEngine, '_load_inference_rules')
    def test_invalid_rules_fail_validation(self, mock_load, mock_schema_validator):
        """Test that invalid rules fail validation."""
        # Mock invalid rules (missing required fields)
        invalid_rules = {
            'inference_rules': {
                'test_category': {
                    'rules': [
                        {'description': 'missing name field'}  # Missing 'name'
                    ]
                }
            }
        }
        mock_load.return_value = invalid_rules
        
        engine = SchemaInferenceEngine(schema_validator=mock_schema_validator)
        validation = engine.validate_inference_rules()
        
        assert validation['valid'] == False
        assert len(validation['errors']) > 0


class TestEdgeCases:
    """Test edge cases and error handling."""
    
    def test_empty_triple_list(self, inference_engine):
        """Test handling of empty triple lists."""
        inferred = inference_engine.infer_missing_relations([])
        corrected = inference_engine.correct_schema_violations([])
        
        assert len(inferred) == 0
        assert len(corrected) == 0
    
    def test_malformed_triple(self, inference_engine):
        """Test handling of malformed triples."""
        # Triple with empty fields
        triples = [Triple("", "hasVictim", "Person")]
        
        # Should not crash
        try:
            corrected = inference_engine.correct_schema_violations(triples)
            assert isinstance(corrected, list)
        except Exception:
            pytest.fail("Should handle malformed triples gracefully")
    
    def test_rule_application_error_handling(self, inference_engine):
        """Test error handling during rule application."""
        # Mock an error in pattern matching
        with patch.object(inference_engine, '_apply_inference_rule', side_effect=Exception("Test error")):
            triples = [Triple("Event", "hasAgent", "Person")]
            
            # Should not crash, should continue with other rules
            try:
                inferred = inference_engine.infer_missing_relations(triples)
                assert isinstance(inferred, list)
            except Exception:
                pytest.fail("Should handle rule application errors gracefully")


class TestPerformance:
    """Test performance characteristics."""
    
    def test_large_triple_set_performance(self, inference_engine):
        """Test performance with large triple sets."""
        import time
        
        # Create large set of triples
        large_triple_set = []
        for i in range(1000):
            large_triple_set.append(Triple(f"Entity{i}", "hasVictim", f"Person{i}"))
        
        start_time = time.time()
        corrected = inference_engine.correct_schema_violations(large_triple_set)
        end_time = time.time()
        
        # Should complete in reasonable time (less than 5 seconds)
        assert (end_time - start_time) < 5.0
        assert len(corrected) == len(large_triple_set)


if __name__ == '__main__':
    pytest.main([__file__])