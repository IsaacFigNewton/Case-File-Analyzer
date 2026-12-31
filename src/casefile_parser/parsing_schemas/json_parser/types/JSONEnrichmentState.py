"""
JSONEnrichmentState: EnrichmentState extended for the JSON parser's
workflow.

Adds the fields the iterative JSON extraction tracks: fields discovered per
pass, schema violations, the extraction mode ("legacy" or "iterative"), the
CaseFileParsed being built, per-field confidence scores, and which fields
improved at each step.
"""
from typing import List, Dict, Optional, Any, Union, TypedDict
from ...types.EnrichmentState import EnrichmentState

class JSONEnrichmentState(EnrichmentState):
    """
    State schema for JSON extraction workflow extending base EnrichmentState.

    This state extends the base EnrichmentState with JSON-specific fields
    to support iterative JSON field discovery and validation.

    Additional JSON-specific attributes:
        discovered_fields: Dictionary tracking discovered JSON fields by extraction pass
        schema_violations: List of validation errors found during extraction
        extraction_mode: Mode of extraction ('legacy' for backward compatibility or 'iterative')
        case_file: Current CaseFileParsed object being built during extraction
        field_confidence: Confidence scores for extracted fields
        iteration_improvements: Track which fields were improved in each iteration
    """
    # JSON-specific state extensions
    discovered_fields: Dict[str, Any]
    schema_violations: List[str]
    extraction_mode: str  # "legacy" or "iterative"
    case_file: Optional[Any]  # CaseFileParsed object, using Any to avoid circular import
    field_confidence: Dict[str, float]
    iteration_improvements: Dict[int, List[str]]  # step -> list of improved field names