"""
Schema Inference Engine - Intelligent relationship completion for knowledge graphs.

This module implements schema-based relational inference to complete missing
relationships and correct schema violations while maintaining high precision.
"""

import json
import re
from typing import List, Dict, Set, Tuple, Optional, Any
from pathlib import Path
import logging
from dataclasses import dataclass
from .EntityRegistry import GraphRelationship


@dataclass
class Triple:
    """Represents a knowledge graph triple."""
    source: str
    relation: str
    target: str
    confidence: float = 1.0
    
    def to_tuple(self) -> Tuple[str, str, str]:
        return (self.source, self.relation, self.target)


@dataclass 
class InferenceRule:
    """Represents a single inference rule."""
    name: str
    description: str
    pattern: Dict[str, Any]
    consequent: List[Dict[str, Any]]
    confidence: float


class SchemaInferenceEngine:
    """
    Implements schema-based relational inference for knowledge graphs.
    
    Applies high-confidence inference rules to complete missing relationships
    and correct schema violations while following the principle of conservative
    inference to maintain precision.
    """

    # Used when min_confidence isn't given and the rules file has no
    # confidence_thresholds.minimum_confidence
    DEFAULT_MIN_CONFIDENCE = 0.7
    
    def __init__(self, 
                 inference_rules_file: Optional[str] = None,
                 schema_validator=None,
                 min_confidence: Optional[float] = None,
                 logger: Optional[logging.Logger] = None):
        """
        Initialize inference engine.
        
        Args:
            inference_rules_file: Path to JSON inference rules file
            schema_validator: SchemaValidator instance for validation
            min_confidence: Minimum confidence threshold for rule application. None uses
                the rules file's confidence_thresholds.minimum_confidence
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self.schema_validator = schema_validator
        
        # Load inference rules
        if inference_rules_file:
            self.rules_file = inference_rules_file
        else:
            self.rules_file = str(Path(__file__).parents[2] / "config" / "schema_inference_rules.json")
        
        self.rules = self._load_inference_rules()
        if min_confidence is None:
            min_confidence = self.rules.get('confidence_thresholds', {}).get(
                'minimum_confidence', self.DEFAULT_MIN_CONFIDENCE
            )
        self.min_confidence = min_confidence
        self.case_mappings = self.rules.get('relation_case_mappings', {})
        
        # If no case mappings in rules file, build from schema
        if not self.case_mappings and self.schema_validator:
            self._build_case_mappings_from_schema()
        
        # Statistics tracking
        self.inference_stats = {
            'rules_applied': 0,
            'triples_inferred': 0,
            'violations_corrected': 0,
            'case_corrections': 0
        }
        
        self.logger.info(f"SchemaInferenceEngine initialized with {len(self.rules.get('inference_rules', {}))} rule categories")
    
    def _load_inference_rules(self) -> Dict[str, Any]:
        """Load inference rules from JSON configuration file."""
        try:
            with open(self.rules_file, 'r', encoding='utf-8') as f:
                rules = json.load(f)
            
            self.logger.info(f"Loaded inference rules from {self.rules_file}")
            return rules
            
        except Exception as e:
            self.logger.error(f"Failed to load inference rules from {self.rules_file}: {e}")
            # Return minimal rules structure to prevent crashes
            return {
                'inference_rules': {},
                'confidence_thresholds': {'minimum_confidence': self.DEFAULT_MIN_CONFIDENCE},
                'relation_case_mappings': {}
            }
    
    def infer_missing_relations(self, triples: List[Triple]) -> List[Triple]:
        """
        Apply inference rules to add missing relationships.
        
        Args:
            triples: List of existing triples
            
        Returns:
            List of inferred triples
        """
        inferred_triples = []
        
        # Convert to set for efficient lookups
        existing_triples = {t.to_tuple() for t in triples}
        
        # Apply rules in priority order
        rule_priorities = self.rules.get('inference_priorities', {}).get('order', [])
        
        for rule_category in rule_priorities:
            if rule_category not in self.rules.get('inference_rules', {}):
                continue
                
            category_rules = self.rules['inference_rules'][rule_category]['rules']
            
            for rule_data in category_rules:
                if rule_data.get('confidence', 0) < self.min_confidence:
                    continue
                    
                try:
                    new_triples = self._apply_inference_rule(rule_data, triples, existing_triples)
                    inferred_triples.extend(new_triples)
                    
                    if new_triples:
                        self.inference_stats['rules_applied'] += 1
                        self.inference_stats['triples_inferred'] += len(new_triples)
                        
                        # Update existing_triples set with new inferences
                        for triple in new_triples:
                            existing_triples.add(triple.to_tuple())
                
                except Exception as e:
                    self.logger.error(f"Error applying rule {rule_data.get('name', 'unknown')}: {e}")
                    continue
        
        self.logger.info(f"Inference complete: {len(inferred_triples)} new triples inferred")
        return inferred_triples
    
    def _apply_inference_rule(self, rule_data: Dict[str, Any], 
                             triples: List[Triple], 
                             existing_triples: Set[Tuple[str, str, str]]) -> List[Triple]:
        """Apply a single inference rule."""
        rule_name = rule_data.get('name', 'unknown')
        pattern = rule_data.get('pattern', {})
        consequent = rule_data.get('consequent', [])
        confidence = rule_data.get('confidence', 0.5)
        
        inferred = []
        
        # Handle different rule types
        if 'antecedent' in pattern:
            # Pattern-based inference
            matches = self._find_pattern_matches(pattern['antecedent'], triples)
            
            for match in matches:
                for consequence in consequent:
                    new_triple = self._generate_consequent_triple(consequence, match, confidence)
                    if new_triple and new_triple.to_tuple() not in existing_triples:
                        # Validate against schema if validator available
                        if self.schema_validator is None or self.schema_validator.is_valid_relation(new_triple.relation):
                            inferred.append(new_triple)
                            self.logger.debug(f"Rule {rule_name}: inferred {new_triple.to_tuple()}")
        
        elif 'source_type' in pattern:
            # Direct pattern matching (for corrections)
            inferred.extend(self._apply_direct_pattern(rule_data, triples, existing_triples))
        
        return inferred
    
    def _find_pattern_matches(self, antecedent: List[Dict[str, Any]], 
                             triples: List[Triple]) -> List[Dict[str, str]]:
        """Find matches for antecedent patterns in the triple set."""
        matches = []
        
        # Simple implementation: find triples that match each antecedent condition
        for triple in triples:
            match = {}
            pattern_matched = True
            
            for condition in antecedent:
                if self._triple_matches_condition(triple, condition):
                    # Extract variables from the match
                    if condition.get('source') == 'Event':
                        match['Event'] = triple.source
                    elif condition.get('source') == 'Person':
                        match['Person'] = triple.source
                    elif condition.get('source') == 'CaseFile':
                        match['CaseFile'] = triple.source
                    
                    if condition.get('target') == 'Person':
                        match['Person'] = triple.target
                    elif condition.get('target') == '*':
                        match['target_value'] = triple.target
                else:
                    pattern_matched = False
                    break
            
            if pattern_matched and match:
                # Check that we have all required bindings
                if self._has_required_bindings(match, antecedent):
                    matches.append(match)
        
        return matches
    
    def _triple_matches_condition(self, triple: Triple, condition: Dict[str, Any]) -> bool:
        """Check if a triple matches a pattern condition."""
        # Check source
        if 'source' in condition and condition['source'] != '*':
            if not self._matches_type_or_value(triple.source, condition['source']):
                return False
        
        # Check relation
        if 'relation' in condition:
            if triple.relation != condition['relation']:
                return False
        
        # Check relation pattern
        if 'relation_pattern' in condition:
            if not re.search(condition['relation_pattern'], triple.relation, re.IGNORECASE):
                return False
        
        # Check target
        if 'target' in condition and condition['target'] != '*':
            if not self._matches_type_or_value(triple.target, condition['target']):
                return False
        
        # Check target pattern
        if 'target_pattern' in condition:
            if not re.search(condition['target_pattern'], triple.target, re.IGNORECASE):
                return False
        
        return True
    
    def _matches_type_or_value(self, value: str, expected: str) -> bool:
        """Check if value matches expected type or literal value."""
        # For now, simple string matching - could be enhanced with type inference
        if expected == value:
            return True
        
        # Basic type matching heuristics
        if expected == 'Person' and any(word in value for word in ['Person', 'Suspect', 'Victim']):
            return True
        elif expected == 'Event' and 'Event' in value:
            return True
        elif expected == 'CaseFile' and 'Case' in value:
            return True
        
        return False
    
    def _has_required_bindings(self, match: Dict[str, str], antecedent: List[Dict[str, Any]]) -> bool:
        """Check if match has all required variable bindings."""
        # Extract required variables from antecedent
        required_vars = set()
        for condition in antecedent:
            if condition.get('source') != '*' and condition.get('source'):
                required_vars.add(condition['source'])
            if condition.get('target') != '*' and condition.get('target'):
                required_vars.add(condition['target'])
        
        # Check if all required variables are bound
        return all(var in match for var in required_vars if var not in ['*'])
    
    def _generate_consequent_triple(self, consequent: Dict[str, Any], 
                                   match: Dict[str, str], 
                                   confidence: float) -> Optional[Triple]:
        """Generate a new triple from a consequent template and variable bindings."""
        try:
            source = consequent.get('source', '')
            relation = consequent.get('relation', '')
            target = consequent.get('target', '')
            
            # Substitute variables
            if source in match:
                source = match[source]
            if target in match:
                target = match[target]
            
            # Handle CaseFile source specially
            if source == 'CaseFile':
                # Find actual CaseFile entity from triples
                source = self._find_casefile_entity(match)
            
            if source and relation and target:
                return Triple(source, relation, target, confidence)
        
        except Exception as e:
            self.logger.error(f"Error generating consequent triple: {e}")
        
        return None
    
    def _find_casefile_entity(self, match: Dict[str, str]) -> str:
        """Find the actual CaseFile entity name."""
        # Default heuristic - could be improved with better entity tracking
        if 'CaseFile' in match:
            return match['CaseFile']
        
        # Common case file patterns
        for value in match.values():
            if 'Case' in value and any(char.isdigit() for char in value):
                return value
        
        return 'CaseFile'  # Fallback
    
    def _apply_direct_pattern(self, rule_data: Dict[str, Any], 
                             triples: List[Triple], 
                             existing_triples: Set[Tuple[str, str, str]]) -> List[Triple]:
        """Apply direct pattern matching rules (for corrections)."""
        pattern = rule_data.get('pattern', {})
        correction = rule_data.get('correction', {})
        confidence = rule_data.get('confidence', 1.0)
        
        inferred = []
        
        # Check for direct schema violations that need correction
        for triple in triples:
            if self._matches_direct_pattern(triple, pattern):
                corrected_triple = self._apply_correction(triple, correction, confidence)
                if corrected_triple and corrected_triple.to_tuple() not in existing_triples:
                    inferred.append(corrected_triple)
                    self.inference_stats['violations_corrected'] += 1
        
        return inferred
    
    def _matches_direct_pattern(self, triple: Triple, pattern: Dict[str, Any]) -> bool:
        """Check if triple matches direct pattern."""
        if 'source_type' in pattern and pattern['source_type'] != '*':
            if triple.source != pattern['source_type']:
                return False
        
        if 'relation' in pattern:
            if triple.relation != pattern['relation']:
                return False
        
        if 'relation_pattern' in pattern:
            if not re.search(pattern['relation_pattern'], triple.relation):
                return False
        
        if 'target_type' in pattern and pattern['target_type'] != '*':
            if triple.target != pattern['target_type']:
                return False
        
        return True
    
    def _apply_correction(self, triple: Triple, correction: Dict[str, Any], confidence: float) -> Optional[Triple]:
        """Apply correction to a triple."""
        source = triple.source
        relation = triple.relation  
        target = triple.target
        
        # Apply relation correction
        if 'relation' in correction:
            relation = correction['relation']
            
        # Apply case correction
        if 'relation_case' in correction and correction['relation_case'] == 'camelCase':
            if relation.upper() == relation and relation in self.case_mappings:
                relation = self.case_mappings[relation]
                self.inference_stats['case_corrections'] += 1
        
        if (source, relation, target) != triple.to_tuple():
            return Triple(source, relation, target, confidence)
        
        return None
    
    def correct_schema_violations(self, triples: List[Triple]) -> List[Triple]:
        """
        Correct direct schema violations by redirecting invalid relations.
        
        Args:
            triples: List of triples to check and correct
            
        Returns:
            List of corrected triples
        """
        corrected = []
        
        for triple in triples:
            # First, try case correction
            corrected_triple = self._correct_relation_case(triple)
            
            # Then check for schema violations
            if self.schema_validator and not self.schema_validator.is_valid_relation(corrected_triple.relation):
                # Try to find a correction
                violation_correction = self._find_violation_correction(corrected_triple)
                if violation_correction:
                    corrected.append(violation_correction)
                    self.inference_stats['violations_corrected'] += 1
                else:
                    # If no correction found, log and skip (following precision-first approach)
                    self.logger.warning(f"Rejecting invalid triple (no correction found): {corrected_triple.to_tuple()}")
            else:
                corrected.append(corrected_triple)
        
        return corrected
    
    def _correct_relation_case(self, triple: Triple) -> Triple:
        """Correct relation case from uppercase to camelCase."""
        if triple.relation.upper() == triple.relation and triple.relation in self.case_mappings:
            corrected_relation = self.case_mappings[triple.relation]
            self.inference_stats['case_corrections'] += 1
            return Triple(triple.source, corrected_relation, triple.target, triple.confidence)
        
        return triple
    
    def _find_violation_correction(self, triple: Triple) -> Optional[Triple]:
        """Find a correction for a schema violation."""
        # Look for violation correction rules
        violation_rules = self.rules.get('inference_rules', {}).get('schema_violations', {}).get('rules', [])
        
        for rule in violation_rules:
            if rule.get('confidence', 0) < self.min_confidence:
                continue
                
            pattern = rule.get('pattern', {})
            if self._matches_direct_pattern(triple, pattern):
                correction = rule.get('correction', {})
                return self._apply_correction(triple, correction, rule.get('confidence', 1.0))
        
        return None
    
    def get_inference_stats(self) -> Dict[str, int]:
        """Get inference statistics."""
        return self.inference_stats.copy()
    
    def reset_stats(self):
        """Reset inference statistics."""
        self.inference_stats = {
            'rules_applied': 0,
            'triples_inferred': 0,
            'violations_corrected': 0,
            'case_corrections': 0
        }
    
    def _build_case_mappings_from_schema(self):
        """Build case mappings from schema relations when rules file is missing."""
        if not self.schema_validator:
            return
        
        # Get original relations directly from schema DataFrame to preserve original case
        if hasattr(self.schema_validator, 'schema_df'):
            original_relations = set(self.schema_validator.schema_df['relation_type'].unique())
        else:
            # Fallback: filter out the artificially added case variants
            all_relations = self.schema_validator.get_valid_relations()
            # Keep only relations that are either all uppercase or CamelCase (not all lowercase)
            original_relations = {rel for rel in all_relations 
                                if not (rel.islower() and any(r.upper() == rel.upper() and r != rel for r in all_relations))}
        
        # Only create mappings for non-conforming case (e.g., if schema has camelCase but we get UPPERCASE)
        # In this case, since our schema uses UPPERCASE, we shouldn't create any mappings
        # that would convert valid UPPERCASE relations to lowercase
        for relation in original_relations:
            # Don't create mappings that would change the original schema case
            pass
        
        self.logger.info(f"Built {len(self.case_mappings)} case mappings from schema (preserving original case)")
    
    def validate_inference_rules(self) -> Dict[str, Any]:
        """Validate loaded inference rules for consistency."""
        validation_report = {
            'valid': True,
            'errors': [],
            'warnings': [],
            'rule_count': 0
        }
        
        try:
            inference_rules = self.rules.get('inference_rules', {})
            
            for category, category_data in inference_rules.items():
                rules = category_data.get('rules', [])
                validation_report['rule_count'] += len(rules)
                
                for rule in rules:
                    # Check required fields
                    if 'name' not in rule:
                        validation_report['errors'].append(f"Rule in category {category} missing 'name'")
                        validation_report['valid'] = False
                    
                    if 'confidence' not in rule:
                        validation_report['warnings'].append(f"Rule {rule.get('name', 'unknown')} missing confidence score")
                    elif not 0 <= rule['confidence'] <= 1:
                        validation_report['errors'].append(f"Rule {rule.get('name', 'unknown')} has invalid confidence: {rule['confidence']}")
                        validation_report['valid'] = False
            
        except Exception as e:
            validation_report['valid'] = False
            validation_report['errors'].append(f"Rule validation failed: {e}")
        
        return validation_report