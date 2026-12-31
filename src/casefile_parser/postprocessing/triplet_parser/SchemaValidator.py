"""
Schema Validator - Strict schema compliance enforcement for knowledge graph triples.

This module provides strict validation against the CaseFile schema to prevent
non-schema relations from being created during normalization.
"""

import pandas as pd
from typing import Set, Dict, List, Tuple, Optional
from pathlib import Path
import logging


class SchemaValidator:
    """
    Validates knowledge graph triples against a strict schema definition.
    
    Enforces zero-tolerance policy for non-schema relations to prevent
    false positives during normalization.
    """
    
    def __init__(self, schema_file: Optional[str] = None, 
                 schema_df: Optional[pd.DataFrame] = None,
                 logger: Optional[logging.Logger] = None):
        """
        Initialize schema validator.
        
        Args:
            schema_file: Path to CSV schema file
            schema_df: Pre-loaded schema DataFrame
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        
        # Load schema
        if schema_df is not None:
            self.schema_df = schema_df
        elif schema_file is not None:
            self.schema_df = self._load_schema_file(schema_file)
        else:
            # Try default schema location
            default_schema = Path(__file__).parent.parent.parent / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
            if not default_schema.exists():
                raise FileNotFoundError(
                    f"Default schema file not found at {default_schema}. "
                    f"Please ensure the CaseFileSchema.csv exists in the parsing_schemas/triplet_parser/ directory."
                )
            self.schema_df = self._load_schema_file(str(default_schema))
        
        # Extract validation sets for O(1) lookup performance
        self.valid_relations = self._extract_valid_relations()
        self.valid_relation_patterns = self._extract_valid_patterns()
        self.node_types = self._extract_node_types()
        
        self.logger.info(f"SchemaValidator initialized with {len(self.valid_relations)} valid relations")
    
    def _load_schema_file(self, schema_file: str) -> pd.DataFrame:
        """Load and validate schema file."""
        schema_path = Path(schema_file)
        if not schema_path.exists():
            raise FileNotFoundError(f"Schema file not found: {schema_path}")
        
        try:
            df = pd.read_csv(schema_path)
            required_columns = ['source_node_type', 'relation_type', 'target_node_type']
            if not all(col in df.columns for col in required_columns):
                raise ValueError(f"Schema must contain columns: {required_columns}")
            
            self.logger.info(f"Loaded schema from {schema_path} with {len(df)} definitions")
            return df
            
        except Exception as e:
            raise ValueError(f"Failed to load schema from {schema_path}: {e}")
    
    def _extract_valid_relations(self) -> Set[str]:
        """Extract all valid relation types from schema for O(1) validation."""
        base_relations = set(self.schema_df['relation_type'].unique())
        
        # Filter out None values before processing to prevent AttributeError
        valid_base_relations = {rel for rel in base_relations if rel is not None}
        
        # Create all case variations for case-insensitive validation
        relations = set(valid_base_relations)  # Start with originals
        relations.update(rel.upper() for rel in valid_base_relations)  # Add uppercase
        relations.update(rel.lower() for rel in valid_base_relations)  # Add lowercase
        
        return relations
    
    def _extract_valid_patterns(self) -> List[Tuple[str, str, str]]:
        """Extract valid (source, relation, target) patterns from schema."""
        patterns = []
        for _, row in self.schema_df.iterrows():
            patterns.append((
                row['source_node_type'],
                row['relation_type'],
                row['target_node_type']
            ))
        return patterns
    
    def _extract_node_types(self) -> Set[str]:
        """Extract all valid node types from schema."""
        node_types = set()
        for _, row in self.schema_df.iterrows():
            node_types.add(row['source_node_type'])
            target = row['target_node_type']
            # Only add target if it looks like a node type (starts with uppercase)
            if target and len(target) > 0 and target[0].isupper():
                node_types.add(target)
        return node_types
    
    def is_valid_relation(self, relation: str) -> bool:
        """
        Check if relation is valid according to schema.
        
        Args:
            relation: Relation type to validate
            
        Returns:
            True if relation exists in schema, False otherwise
        """
        # Case-insensitive validation by checking lowercase version
        return relation.lower() in {r.lower() for r in self.valid_relations if r}
    
    def is_valid_triple_pattern(self, source_type: str, relation: str, target_type: str) -> bool:
        """
        Check if the complete triple pattern is valid according to schema.
        
        Args:
            source_type: Source node type
            relation: Relation type
            target_type: Target node type
            
        Returns:
            True if pattern exists in schema, False otherwise
        """
        # Normalize relation case for comparison
        normalized_patterns = []
        for s, r, t in self.valid_relation_patterns:
            normalized_patterns.extend([
                (s, r, t),
                (s, r.upper(), t),
                (s, r.lower(), t)
            ])
        
        return (source_type, relation, target_type) in normalized_patterns
    
    def validate_triple(self, source: str, relation: str, target: str) -> Dict[str, any]:
        """
        Comprehensive validation of a single triple.
        
        Args:
            source: Source node
            relation: Relation type
            target: Target node
            
        Returns:
            Validation result with status and details
        """
        result = {
            'is_valid': True,
            'errors': [],
            'warnings': [],
            'corrections': {}
        }
        
        # Check relation validity
        if not self.is_valid_relation(relation):
            result['is_valid'] = False
            result['errors'].append(f"Invalid relation: '{relation}' not in schema")
            
            # Suggest correction if possible
            suggested_correction = self._suggest_relation_correction(relation)
            if suggested_correction:
                result['corrections']['relation'] = suggested_correction
        
        return result
    
    def _suggest_relation_correction(self, invalid_relation: str) -> Optional[str]:
        """Suggest a valid relation that might be intended."""
        # Check for case mismatches first
        for valid_rel in self.valid_relations:
            if invalid_relation.lower() == valid_rel.lower():
                return valid_rel
        
        # Check for common patterns
        common_corrections = {
            'hasDescription': None,  # This should be rejected, not corrected
            'HASDESCRIPTION': None,  # This should be rejected, not corrected
        }
        
        return common_corrections.get(invalid_relation)
    
    def filter_valid_triples(self, triples: List[Tuple[str, str, str]]) -> Tuple[List[Tuple[str, str, str]], List[Tuple[str, str, str]]]:
        """
        Filter triples into valid and invalid based on schema.
        
        Args:
            triples: List of (source, relation, target) tuples
            
        Returns:
            Tuple of (valid_triples, invalid_triples)
        """
        valid_triples = []
        invalid_triples = []
        
        for source, relation, target in triples:
            if self.is_valid_relation(relation):
                valid_triples.append((source, relation, target))
            else:
                invalid_triples.append((source, relation, target))
                self.logger.warning(f"Filtered invalid triple: ({source}, {relation}, {target})")
        
        self.logger.info(f"Validation complete: {len(valid_triples)} valid, {len(invalid_triples)} invalid")
        return valid_triples, invalid_triples
    
    def get_valid_relations(self) -> Set[str]:
        """Get all valid relation types."""
        return self.valid_relations.copy()
    
    def get_node_types(self) -> Set[str]:
        """Get all valid node types."""
        return self.node_types.copy()
    
    def get_schema_summary(self) -> Dict[str, any]:
        """Get summary of loaded schema."""
        return {
            'total_patterns': len(self.valid_relation_patterns),
            'unique_relations': len(set(r for _, r, _ in self.valid_relation_patterns)),
            'unique_source_types': len(set(s for s, _, _ in self.valid_relation_patterns)),
            'unique_target_types': len(set(t for _, _, t in self.valid_relation_patterns)),
            'node_types': list(self.node_types),
            'sample_relations': list(set(r for _, r, _ in self.valid_relation_patterns))[:10]
        }