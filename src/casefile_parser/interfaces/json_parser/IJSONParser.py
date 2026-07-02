"""Interface for JSON-specific parser extending LangGraph capabilities.

This interface defines the contract for JSON parsers that use LangGraph to orchestrate
iterative enrichment workflows for structured JSON extraction from case files.
"""

import pandas as pd
from typing import List, Dict, Optional, Any, Tuple
from abc import abstractmethod

from ..ILangGraphParser import ILangGraphParser
from ...parsing_schemas.json_parser.types.JSONEnrichmentState import JSONEnrichmentState
from ...parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed


class IJSONParser(ILangGraphParser):
    """
    Interface for JSON parsers using LangGraph for iterative case file enrichment.

    This interface extends ILangGraphParser with JSON-specific functionality
    for structured case file extraction. It supports both legacy single-pass
    extraction and modern iterative field discovery.

    Key Features:
        - Legacy compatibility with existing call_llm and parse_case_files methods
        - Iterative JSON field discovery through multiple extraction passes
        - Schema validation and error tracking
        - Confidence scoring for extracted fields
        - Batch processing support
    """

    @staticmethod
    def _parse_schema(schema_df: pd.DataFrame) -> Tuple[List[str], List[Tuple[str, str, str]]]:
        """
        Parse schema for JSON parser (returns empty as JSON doesn't use graph schema).

        JSON parsers don't use graph-based schemas like triplet parsers.
        This method returns empty lists for compatibility with the parent interface.

        Args:
            schema_df: DataFrame (ignored for JSON parsing)

        Returns:
            Tuple of (empty list, empty list) for compatibility
        """
        return [], []

    @abstractmethod
    def call_llm(self, document: str) -> Optional[CaseFileParsed]:
        """
        Legacy method for backward compatibility with existing code.

        This method provides a simple interface for single-pass JSON extraction
        that matches the existing JSONParser API.

        Args:
            document: Raw text content of the case file

        Returns:
            Parsed CaseFileParsed object or None if parsing failed
        """
        pass

    @abstractmethod
    def parse_case_files(self, case_files_df: pd.DataFrame,
                        max_files: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Batch processing method for multiple case files.

        This method provides legacy compatibility for processing multiple
        case files in DataFrame format.

        Args:
            case_files_df: DataFrame containing case file content with 'contents' column
            max_files: Maximum number of files to process (None for all)

        Returns:
            List of parsed case file dictionaries with metadata
        """
        pass

    @abstractmethod
    def _convert_to_json_state(self, case_file: CaseFileParsed) -> JSONEnrichmentState:
        """
        Convert CaseFileParsed to JSONEnrichmentState format for workflow.

        This method transforms a CaseFileParsed object into the state format
        used by the LangGraph workflow for iterative enrichment.

        Args:
            case_file: CaseFileParsed object from initial extraction

        Returns:
            JSONEnrichmentState: Workflow state with initial field values
        """
        pass

    @abstractmethod
    def _extract_json_fields(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Extract JSON fields with schema validation and confidence scoring.

        This workflow node performs field extraction, validates against the
        CaseFileParsed schema, and assigns confidence scores to extracted values.

        Args:
            state: Current workflow state

        Returns:
            JSONEnrichmentState: Updated state with extracted fields and validation results
        """
        pass

    @abstractmethod
    def _validate_against_schema(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Validate extracted fields against CaseFileParsed schema.

        This workflow node checks field types, formats, and constraints
        defined in the CaseFileParsed schema.

        Args:
            state: Current workflow state with extracted fields

        Returns:
            JSONEnrichmentState: Updated state with validation results and violations
        """
        pass

    @abstractmethod
    def _should_continue_extraction(self, state: JSONEnrichmentState) -> str:
        """
        Determine whether to continue iterative extraction or finalize.

        This conditional edge evaluates stopping criteria including:
        - Maximum iteration count reached
        - No new fields discovered in last iteration
        - Critical validation errors encountered
        - High confidence achieved on all fields

        Args:
            state: Current workflow state

        Returns:
            str: Either "continue" for more iterations or "finish" to finalize
        """
        pass

    @abstractmethod
    def _iterative_field_discovery(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Perform context-enriched field discovery.

        This workflow node uses previously extracted fields as context
        to discover additional or improve existing field values through
        targeted prompting.

        Args:
            state: Current workflow state with partial extraction

        Returns:
            JSONEnrichmentState: Updated state with newly discovered or improved fields
        """
        pass

    @abstractmethod
    def _finalize_json(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Create final CaseFileParsed with extracted and validated data.

        This terminal node consolidates all extracted fields into a final
        CaseFileParsed object with complete metadata about the extraction process.

        Args:
            state: Final workflow state with all extracted fields

        Returns:
            JSONEnrichmentState: Final state with completed CaseFileParsed object
        """
        pass