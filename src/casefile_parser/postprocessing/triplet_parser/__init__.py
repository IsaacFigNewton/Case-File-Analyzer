"""
Postprocessing module for case file analysis.

This module provides classes and functions for postprocessing graph data
including entity management, metrics collection, and quality validation.
"""

# Import core graph classes
from ...parsing_schemas.triplet_parser.types import GraphNode, GraphRelationship
from .EntityRegistry import EntityRegistry

# Import metrics collection
from .CrimeReportNormalizer import CrimeReportNormalizer

__all__ = [
    # Core graph classes
    'GraphNode',
    'GraphRelationship',
    'EntityRegistry',

    # Cleaning
    'CrimeReportNormalizer'
]