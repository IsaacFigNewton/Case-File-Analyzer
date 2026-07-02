"""
Crime Report Triple Normalizer - Python Implementation
Normalizes compound terms in knowledge graph triples to atomic types
"""

import pandas as pd
import re
from typing import List, Tuple, Dict, Set, Optional
from dataclasses import dataclass
import logging

from .SchemaValidator import SchemaValidator
from .EntityPreserver import EntityPreserver

@dataclass
class Triple:
    """Represents a knowledge graph triple"""
    source_node: str
    relation_type: str
    target_node: str
    
    def to_tuple(self) -> Tuple[str, str, str]:
        return (self.source_node, self.relation_type, self.target_node)

class CrimeReportNormalizer:
    """
    Normalizes crime report triples to atomic types based on schema with precision-first approach.
    
    Implements strict schema validation and entity preservation to eliminate false positives
    and maintain entity integrity during normalization.
    """
    
    def __init__(self, 
                 schema_df: pd.DataFrame,
                 logger: Optional[logging.Logger] = None):
        """
        Initialize with schema dataframe and precision-first validation.
        
        Args:
            schema_df: DataFrame with columns [source_node_type, relation_type, target_node_type]
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self.schema = schema_df
        self.atomic_types = self._extract_atomic_types()
        
        # Initialize strict validation components
        self.schema_validator = SchemaValidator(schema_df=schema_df, logger=self.logger)
        self.entity_preserver = EntityPreserver(logger=self.logger)
        
        # Statistics tracking
        self.normalization_stats = {
            'triples_processed': 0,
            'triples_normalized': 0,
            'entities_preserved': 0,
            'invalid_relations_rejected': 0
        }
        
        self.logger.info(f"CrimeReportNormalizer initialized with precision-first approach")
        self.logger.info(f"Schema validation: {len(self.schema_validator.get_valid_relations())} valid relations")
        self.logger.info(f"Entity preservation: {self.entity_preserver.get_preservation_stats()}")
        
        # Define relation-specific normalization strategies
        self.normalization_rules = {
            'hasFrame': self._normalize_frame,
            'hasEnvironmentType': self._normalize_location,
            'hasLandmark': self._normalize_location,
            'hasStreet': self._normalize_street,
            'hasAddress': self._normalize_street,
            'hasSuspect': self._normalize_entity,
            'hasVictim': self._normalize_entity,
            'hasAgent': self._normalize_entity,
            'hasPatient': self._normalize_entity,
            'hasTool': self._normalize_object,
            'hasWeapon': self._normalize_object,
            'hasEvidence': self._normalize_object,
            'hasDamagedObject': self._normalize_object,
            'hasStolenObject': self._normalize_object,
            'hasPhysicalHarm': self._normalize_harm,
            'hasPsychologicalHarm': self._normalize_harm,
            'hasPhysicalForce': self._normalize_force,
            'hasEvent': self._normalize_event
        }
    
    def split_words(self, text:str):
        return text.replace("_", " ")\
                        .replace("-", " ")\
                        .split()

    def _extract_atomic_types(self) -> Set[str]:
        """Extract single-word node types from schema"""
        types = set()
        for col in ['source_node_type', 'target_node_type']:
            for val in self.schema[col].dropna():
                if '_' not in val and ' ' not in val:
                    types.add(val)
        return types
    
    def normalize_triple(self, source: str, relation: str, target: str) -> List[Triple]:
        """
        Normalize a single triple with precision-first approach.
        
        Args:
            source: Source node
            relation: Relation type
            target: Target node
            
        Returns:
            List of normalized triples (empty list if rejected)
        """
        self.normalization_stats['triples_processed'] += 1
        
        # Step 1: Strict schema validation - reject invalid relations immediately
        if not self.schema_validator.is_valid_relation(relation):
            self.logger.warning(f"Rejecting triple with invalid relation: ({source}, {relation}, {target})")
            self.normalization_stats['invalid_relations_rejected'] += 1
            return []  # Hard rejection - no fallback relations
        
        normalized = []
        
        # Step 2: Entity preservation for source
        source_base = source
        if self.entity_preserver.should_preserve_entity(source):
            # Preserve source intact
            source_base = source
            preservation_reason = self.entity_preserver.get_preservation_reason(source)
            self.logger.debug(f"Preserved source entity '{source}' (reason: {preservation_reason})")
            self.normalization_stats['entities_preserved'] += 1
        else:
            # Only decompose if explicitly safe
            if ' ' in source and not self.entity_preserver.should_preserve_entity(source):
                source_parts = self._decompose_compound_safe(source)
                source_base = source_parts['primary']
                # Note: No hasDescription relations created - not in schema
        
        # Step 3: Entity preservation for target
        if self.entity_preserver.should_preserve_entity(target):
            # Preserve target intact - no decomposition
            normalized.append(Triple(source_base, relation, target))
            preservation_reason = self.entity_preserver.get_preservation_reason(target)
            self.logger.debug(f"Preserved target entity '{target}' (reason: {preservation_reason})")
            self.normalization_stats['entities_preserved'] += 1
            self.normalization_stats['triples_normalized'] += 1
            return normalized
        
        # Step 4: Safe normalization only if target is not preserved
        if ' ' not in target:
            # Already atomic
            normalized.append(Triple(source_base, relation, target))
        else:
            # Apply conservative normalization only if safe
            if self._is_safe_to_normalize(relation, target):
                normalized_result = self._normalize_conservatively(source_base, relation, target)
                normalized.extend(normalized_result)
            else:
                # Default to preservation when uncertain
                normalized.append(Triple(source_base, relation, target))
                self.logger.debug(f"Preserved compound target (uncertain normalization): '{target}'")
        
        self.normalization_stats['triples_normalized'] += len(normalized)
        return normalized
    
    def _normalize_frame(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize hasFrame relationships with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if len(words) >= 2:
            action = words[0]  # First word is action
            theme = ' '.join(words[1:])  # Rest is theme
            
            triples = [Triple(source, 'hasFrame', action)]
            
            # Only add hasTheme if it's a valid schema relation and theme should not be preserved
            if (self.schema_validator.is_valid_relation('hasTheme') and 
                not self.entity_preserver.should_preserve_entity(theme)):
                triples.append(Triple(source, 'hasTheme', theme))
                # Note: No hasDescription - not in schema
            
            return triples
        return [Triple(source, relation, target)]
    
    def _normalize_location(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize location types with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if len(words) > 1:
            primary = words[0]
            location_type = words[-1]
            # Only normalize if both components are safe and subClassOf is valid
            if (not self.entity_preserver.should_preserve_entity(primary) and
                not self.entity_preserver.should_preserve_entity(location_type) and
                self.schema_validator.is_valid_relation('subClassOf')):
                return [
                    Triple(source, relation, primary),
                    Triple(primary, 'subClassOf', location_type)
                ]
        return [Triple(source, relation, target)]
    
    def _normalize_street(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize street/address with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if len(words) > 1:
            name = words[0]
            street_type = words[-1]
            # Only normalize if components are safe and subClassOf is valid
            if (not self.entity_preserver.should_preserve_entity(name) and
                not self.entity_preserver.should_preserve_entity(street_type) and
                self.schema_validator.is_valid_relation('subClassOf')):
                return [
                    Triple(source, relation, name),
                    Triple(name, 'subClassOf', street_type)
                ]
        return [Triple(source, relation, target)]
    
    def _normalize_entity(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize person/entity references with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if len(words) > 1:
            base_entity = words[-1]  # Last word is base type
            # Only decompose if safe and base entity should not be preserved
            if not self.entity_preserver.should_preserve_entity(base_entity):
                return [Triple(source, relation, base_entity)]
                # Note: No hasDescription - not in schema
        
        return [Triple(source, relation, target)]
    
    def _normalize_object(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize objects with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        parts = self._decompose_compound_safe(target)
        return [Triple(source, relation, parts['primary'])]
        # Note: No hasDescription relations - not in schema
    
    def _normalize_harm(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize harm types with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if len(words) > 1:
            harm_type = words[-1]
            if not self.entity_preserver.should_preserve_entity(harm_type):
                return [Triple(source, relation, harm_type)]
                # Note: No hasDescription - not in schema
        
        return [Triple(source, relation, target)]
    
    def _normalize_force(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize force types with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        words = self.split_words(target)
        if 'Force' in words and len(words) == 2:
            # Only normalize very simple cases
            return [Triple(source, relation, 'Force')]
            # Note: No hasDescription - not in schema
        
        return [Triple(source, relation, target)]
    
    def _normalize_event(self, source: str, relation: str, target: str) -> List[Triple]:
        """Normalize event names with entity preservation."""
        # Check preservation first
        if self.entity_preserver.should_preserve_entity(target):
            return [Triple(source, relation, target)]
        
        # Conservative event normalization - only very clear patterns
        if 'Investigation' in target and len(target.split()) == 2:
            return [Triple(source, relation, 'Investigation')]
        elif 'Event' in target and target.endswith(' Event'):
            # Simple "X Event" pattern
            event_type = target.replace(' Event', '').strip()
            if not self.entity_preserver.should_preserve_entity(event_type):
                return [Triple(source, relation, 'Event')]
        
        # Default: preserve as-is
        return [Triple(source, relation, target)]
    
    def _is_safe_to_normalize(self, relation: str, target: str) -> bool:
        """Check if it's safe to normalize this relation-target combination."""
        # Only normalize if we have specific rules for this relation type
        # and the target doesn't match preservation criteria
        return (relation in self.normalization_rules and 
                not self.entity_preserver.should_preserve_entity(target))
    
    def _normalize_conservatively(self, source: str, relation: str, target: str) -> List[Triple]:
        """Conservative normalization that only applies when explicitly safe."""
        if relation in self.normalization_rules:
            try:
                result = self.normalization_rules[relation](source, relation, target)
                # Validate all resulting triples have valid relations
                validated_result = []
                for triple in result:
                    if self.schema_validator.is_valid_relation(triple.relation_type):
                        validated_result.append(triple)
                    else:
                        self.logger.warning(f"Rejected normalized triple with invalid relation: {triple.to_tuple()}")
                        self.normalization_stats['invalid_relations_rejected'] += 1
                return validated_result
            except Exception as e:
                self.logger.error(f"Error in conservative normalization: {e}")
                # Return original triple if normalization fails
                return [Triple(source, relation, target)]
        
        # No specific rule - preserve as-is
        return [Triple(source, relation, target)]
    
    def _decompose_compound_safe(self, compound: str) -> Dict[str, str]:
        """Safely decompose compound term only when preservation rules allow it."""
        # Validate decomposition is safe
        components = compound.split()
        if not self.entity_preserver.validate_decomposition(compound, components):
            # Return as single component if decomposition would violate preservation rules
            return {'primary': compound, 'descriptor': None}
        
        words = compound.split()
        
        # Conservative decomposition - only very clear cases
        if 'Tool' in words and len(words) == 2:
            other_word = [w for w in words if w != 'Tool'][0]
            if not self.entity_preserver.should_preserve_entity(other_word):
                return {
                    'primary': 'Tool',
                    'descriptor': other_word
                }
        
        # Default: preserve as single entity when uncertain
        return {'primary': compound, 'descriptor': None}
    
    def normalize_dataset(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize entire dataset of triples
        
        Args:
            df: DataFrame with columns [source_node, relation_type, target_node]
            
        Returns:
            DataFrame with normalized triples
        """
        normalized_data = []
        seen = set()
        
        for _, row in df.iterrows():
            normalized_triples = self.normalize_triple(
                row['source_node'],
                row['relation_type'],
                row['target_node']
            )
            
            for triple in normalized_triples:
                # Avoid duplicates
                triple_key = triple.to_tuple()
                if triple_key not in seen:
                    seen.add(triple_key)
                    normalized_data.append({
                        'source_node': triple.source_node,
                        'relation_type': triple.relation_type,
                        'target_node': triple.target_node
                    })
        
        result_df = pd.DataFrame(normalized_data)
        
        # Log normalization statistics
        self.logger.info(f"Normalization complete: {self.normalization_stats}")
        
        return result_df
    
    def get_normalization_stats(self) -> Dict[str, int]:
        """Get normalization statistics."""
        return self.normalization_stats.copy()
    
    def reset_stats(self):
        """Reset normalization statistics."""
        self.normalization_stats = {
            'triples_processed': 0,
            'triples_normalized': 0,
            'entities_preserved': 0,
            'invalid_relations_rejected': 0
        }