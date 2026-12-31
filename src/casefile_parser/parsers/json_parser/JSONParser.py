#!/usr/bin/env python3
"""
JSONParser implementation using LangGraph workflow for iterative case file extraction.

This parser extends IJSONParser to provide both legacy compatibility and modern
iterative extraction capabilities for case file JSON parsing.
"""

import time
import json
import logging
from typing import List, Dict, Optional, Any, Union
import pandas as pd

from langgraph.graph import StateGraph

# Import schemas and types
from ...parsing_schemas.json_parser import CaseFileParsed, JSONPromptTemplate
from ...parsing_schemas.json_parser.types.JSONEnrichmentState import JSONEnrichmentState
from ...parsing_schemas.types.ParseDocument import ParseDocument
from ...parsing_schemas.types.EnrichmentState import EnrichmentState

# Import interfaces
from ...interfaces.json_parser.IJSONParser import IJSONParser

# Import utility classes
from ...storage.CaseFileManager import CaseFileManager
from ...preprocessing.TextPreprocessor import TextPreprocessor
from ...LLMProviderManager import LLMProviderManager

# Optional LangChain imports for legacy mode
try:
    from langchain_core.output_parsers import JsonOutputParser
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False


class JSONParser(IJSONParser):
    """
    JSON case file parser with LangGraph workflow and legacy compatibility.

    This parser supports two modes:
    1. Legacy mode: Single-pass extraction compatible with existing code
    2. Iterative mode: Multi-pass extraction with field discovery and validation

    Key Features:
        - Backward compatibility with existing call_llm and parse_case_files methods
        - Iterative JSON extraction through LangGraph workflow
        - Automatic fallback between extraction modes
        - Field confidence scoring and validation
        - Provider-agnostic LLM management through LLMProviderManager
    """

    def __init__(self,
                 llm_provider_manager: Optional[LLMProviderManager] = None,
                 schema_path: Optional[Union[pd.DataFrame, str]] = None,
                 text_preprocessor: Optional[TextPreprocessor] = None,
                 model_config: Optional[Dict[str, Any]] = None,
                 max_enrichment_steps: int = 3,
                 extraction_mode: str = "legacy",
                 dataset_path: str = "dxhub-spd-hackathon",
                 s3_client: Optional[Any] = None,
                 **kwargs):
        """
        Initialize the JSONParser with both legacy and iterative capabilities.

        Args:
            llm_provider_manager: LLM provider manager instance
            schema_path: Not used for JSON parsing, maintained for compatibility
            text_preprocessor: Text preprocessing instance
            model_config: Model configuration dictionary
            max_enrichment_steps: Maximum iterations for iterative mode
            extraction_mode: "legacy" or "iterative"
            dataset_path: Path for case file management (legacy compatibility)
            s3_client: S3 client for case file management (legacy compatibility)
            **kwargs: Additional arguments for legacy compatibility
        """
        # Initialize parent with empty schema (JSON doesn't use graph schema)
        empty_schema = pd.DataFrame(columns=['source_node_type', 'relation_type', 'target_node_type'])
        super().__init__(
            llm_provider_manager=llm_provider_manager,
            schema_path=empty_schema,  # JSON doesn't use graph schema
            text_preprocessor=text_preprocessor,
            model_config=model_config,
            max_enrichment_steps=max_enrichment_steps
        )

        # JSON-specific configuration
        self.extraction_mode = extraction_mode

        # Legacy compatibility components
        self.case_file_manager = CaseFileManager(dataset_path, s3_client)

        # Legacy mode setup for backward compatibility
        self._legacy_chain = None
        self._legacy_parser = None
        if extraction_mode == "legacy" and LANGCHAIN_AVAILABLE:
            self._setup_legacy_mode()

        self.logger.info(f"JSONParser initialized in {extraction_mode} mode")

    def _setup_legacy_mode(self):
        """
        Set up legacy parsing chain for backward compatibility.
        """
        try:
            # Get LLM from provider manager
            llm = self.llm_provider_manager.get_provider()

            # Configure structured output - this handles both prompting and parsing
            structured_llm = llm.with_structured_output(
                CaseFileParsed,
                method="function_calling",
                include_raw=False
            )

            # Simple prompt template for structured output
            from langchain_core.prompts import PromptTemplate
            prompt = PromptTemplate(
                template="""Parse the following police report into structured data:

{query}

Extract all relevant information about the incident, including case ID, crime types, location, dates, times, victims, suspects, and any other details.""",
                input_variables=["query"]
            )

            # Create the processing chain
            self._legacy_chain = prompt | structured_llm

            self.logger.info("Legacy mode chain configured successfully")

        except Exception as e:
            self.logger.error(f"Failed to setup legacy mode: {e}")
            self._legacy_chain = None

    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow for iterative JSON extraction.

        Returns:
            StateGraph: Configured workflow for JSON extraction
        """
        workflow = StateGraph(JSONEnrichmentState)

        # Add nodes for JSON extraction workflow
        workflow.add_node("preprocess", self._preprocess_document)
        workflow.add_node("initial_extraction", self._initial_extraction)
        workflow.add_node("extract_json", self._extract_json_fields)
        workflow.add_node("validate_schema", self._validate_against_schema)
        workflow.add_node("iterative_discovery", self._iterative_field_discovery)
        workflow.add_node("finalize", self._finalize_json)

        # Define workflow edges
        workflow.add_edge("preprocess", "initial_extraction")
        workflow.add_edge("initial_extraction", "extract_json")
        workflow.add_edge("extract_json", "validate_schema")
        workflow.add_conditional_edges(
            "validate_schema",
            self._should_continue_extraction,
            {"continue": "iterative_discovery", "finish": "finalize"}
        )
        workflow.add_edge("iterative_discovery", "extract_json")
        workflow.add_edge("finalize", "__end__")

        # Set entry and finish points
        workflow.set_entry_point("preprocess")

        return workflow

    def _preprocess_document(self, state: Union[EnrichmentState, JSONEnrichmentState]) -> JSONEnrichmentState:
        """
        Preprocess document and initialize JSON extraction state.
        """
        try:
            # Convert to JSON state if needed - check if JSON-specific fields exist
            if 'discovered_fields' not in state:
                # Convert from base EnrichmentState to JSONEnrichmentState
                json_state = {
                    # Copy base fields
                    "document": state.get("document", ""),
                    "graphs": state.get("graphs", []),
                    "accumulated_triplets": state.get("accumulated_triplets", []),
                    "current_step": 0,
                    "max_steps": state.get("max_steps", self.max_enrichment_steps),
                    "combined_nodes": state.get("combined_nodes", {}),
                    "combined_relationships": state.get("combined_relationships", {}),
                    "enriched_prompt": None,
                    "error": None,
                    # Add JSON-specific fields
                    "discovered_fields": {},
                    "schema_violations": [],
                    "extraction_mode": self.extraction_mode,
                    "case_file": None,
                    "field_confidence": {},
                    "iteration_improvements": {}
                }
            else:
                json_state = dict(state)  # Create a copy

            # Preprocess the document text
            if json_state.get('document'):
                processed_text = self.text_preprocessor.remove_headers(json_state['document'])
                json_state['document'] = processed_text

            # Initialize extraction state
            json_state['current_step'] = 0
            json_state['discovered_fields'] = {}
            json_state['schema_violations'] = []
            json_state['field_confidence'] = {}
            json_state['iteration_improvements'] = {}
            json_state['error'] = None

            self.logger.debug("Document preprocessing completed")
            return json_state

        except Exception as e:
            self.logger.error(f"Error in document preprocessing: {e}")
            if isinstance(state, dict):
                state['error'] = str(e)
            return state

    def _initial_extraction(self, state: Union[EnrichmentState, JSONEnrichmentState]) -> JSONEnrichmentState:
        """
        Perform initial JSON extraction to establish baseline.
        """
        try:
            # Perform initial extraction using legacy chain or LLM
            document = state.get('document', '')
            case_file = self._extract_case_file(document)

            if case_file:
                # Convert to JSON state and store result
                state['case_file'] = case_file
                state['discovered_fields'] = case_file.model_dump(exclude_unset=True, exclude_none=True)

                # Initialize confidence scores (medium confidence for initial extraction)
                for field_name in state['discovered_fields'].keys():
                    state['field_confidence'][field_name] = 0.7

                self.logger.debug(f"Initial extraction found {len(state['discovered_fields'])} fields")
            else:
                state['error'] = "Initial extraction failed"

            return state

        except Exception as e:
            self.logger.error(f"Error in initial extraction: {e}")
            state['error'] = str(e)
            return state

    def _extract_case_file(self, document: str, max_retries: Optional[int] = None) -> Optional[CaseFileParsed]:
        """
        Extract CaseFileParsed using available LLM chain with automatic fallback.

        Args:
            document: Document text to parse
            max_retries: Total attempts, each after the first on the next available
                provider. None uses the provider config's fallback_strategy
                (1 + retry_attempts, or 1 if fallback is disabled)

        Returns:
            Parsed CaseFileParsed object or None if all providers fail
        """
        if max_retries is None:
            max_retries = self.llm_provider_manager.max_attempts()
        last_error = None
        llm = None

        for attempt in range(max_retries):
            try:
                # First attempt: best available provider. Later attempts reuse the
                # provider fallback_to_next_provider() switched to.
                if llm is None:
                    llm = self.llm_provider_manager.get_provider()
                current_provider = self.llm_provider_manager.current_provider

                if attempt > 0:
                    self.logger.info(f"Retry attempt {attempt + 1}/{max_retries} using provider: {current_provider}")

                # Use json_mode to get structured output as dict, then construct without validators
                from langchain_core.output_parsers import JsonOutputParser
                parser = JsonOutputParser(pydantic_object=CaseFileParsed)

                # Create prompt
                prompt_text = f"""Parse the following police report into structured JSON data according to the schema below.

{parser.get_format_instructions()}

Police Report:
{document}

Return only valid JSON, no additional text."""

                # Invoke LLM
                result = llm.invoke(prompt_text)

                # Parse the result. With thinking on, a Claude reply's content is a
                # list of blocks (thinking, then text); text() joins the text blocks.
                if hasattr(result, 'text') and callable(result.text):
                    result_text = result.text()
                elif hasattr(result, 'content'):
                    result_text = result.content
                else:
                    result_text = str(result)

                self.logger.debug(f"Raw LLM result: {result_text[:500]}")

                # Extract JSON from markdown code blocks if present
                import re
                json_match = re.search(r'```json\s*(\{.*?\})\s*```', result_text, re.DOTALL)
                if json_match:
                    result_text = json_match.group(1)

                # Parse JSON and construct model without running validators
                import json
                data = json.loads(result_text)
                casefile = CaseFileParsed.model_construct(**data)

                return casefile

            except Exception as e:
                last_error = e
                error_str = str(e)
                self.logger.error(f"Error extracting case file with {self.llm_provider_manager.current_provider}: {error_str}")

                # Retryable errors (rate limits, credits, timeouts, ...) are listed in the
                # provider config's fallback_strategy.retryable_errors
                is_retryable = self.llm_provider_manager.is_retryable_error(e)

                if is_retryable and attempt < max_retries - 1:
                    delay = self.llm_provider_manager.backoff_seconds(attempt + 1)
                    if delay > 0:
                        self.logger.info(f"Waiting {delay:.1f}s before retrying...")
                        time.sleep(delay)

                    # Try to fallback to next provider
                    self.logger.info(f"Attempting fallback to next provider...")
                    next_llm = self.llm_provider_manager.fallback_to_next_provider()

                    if next_llm is None:
                        self.logger.warning("No more providers available for fallback")
                        import traceback
                        self.logger.error(traceback.format_exc())
                        break
                    else:
                        llm = next_llm
                        self.logger.info(f"Falling back to provider: {self.llm_provider_manager.current_provider}")
                        continue
                else:
                    # Non-retryable error or max retries reached
                    import traceback
                    self.logger.error(traceback.format_exc())
                    break

        # All attempts failed
        if last_error:
            self.logger.error(f"All {max_retries} attempts failed. Last error: {last_error}")

        return None

    def _extract_json_fields(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Extract JSON fields with validation and confidence scoring.
        """
        try:
            # Get current case file or create new one
            current_case_file = state.get('case_file')
            if not current_case_file:
                current_case_file = self._extract_case_file(state.get('document', ''))
                if not current_case_file:
                    state['error'] = "Failed to extract case file"
                    return state

            # Update discovered fields
            new_fields = current_case_file.model_dump(exclude_unset=True, exclude_none=True)

            # Track improvements from this iteration
            current_step = state.get('current_step', 0)
            improved_fields = []

            for field_name, field_value in new_fields.items():
                if field_name not in state['discovered_fields']:
                    # New field discovered
                    state['discovered_fields'][field_name] = field_value
                    state['field_confidence'][field_name] = 0.8  # Higher confidence for iterative discovery
                    improved_fields.append(field_name)
                elif state['discovered_fields'][field_name] != field_value:
                    # Field value improved
                    state['discovered_fields'][field_name] = field_value
                    state['field_confidence'][field_name] = min(state['field_confidence'].get(field_name, 0.5) + 0.2, 1.0)
                    improved_fields.append(field_name)

            # Track improvements for this iteration
            if improved_fields:
                state['iteration_improvements'][current_step] = improved_fields
                self.logger.debug(f"Step {current_step}: Improved {len(improved_fields)} fields")

            state['case_file'] = current_case_file
            return state

        except Exception as e:
            self.logger.error(f"Error in JSON field extraction: {e}")
            state['error'] = str(e)
            return state

    def _validate_against_schema(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Validate extracted fields against CaseFileParsed schema.
        """
        try:
            violations = []
            case_file = state.get('case_file')

            if case_file:
                try:
                    # Validate using Pydantic model
                    case_file.model_validate(case_file.model_dump())
                except Exception as validation_error:
                    violations.append(f"Schema validation error: {validation_error}")

            state['schema_violations'] = violations

            if violations:
                self.logger.debug(f"Found {len(violations)} schema violations")

            return state

        except Exception as e:
            self.logger.error(f"Error in schema validation: {e}")
            state['error'] = str(e)
            return state

    def _should_continue_extraction(self, state: JSONEnrichmentState) -> str:
        """
        Determine whether to continue iterative extraction.
        """
        try:
            current_step = state.get('current_step', 0)
            max_steps = state.get('max_steps', self.max_enrichment_steps)
            error = state.get('error')

            # Stop if error occurred
            if error:
                return "finish"

            # Stop if max steps reached
            if current_step >= max_steps:
                return "finish"

            # Stop if no improvements in last iteration
            improvements = state.get('iteration_improvements', {})
            if current_step > 0 and current_step not in improvements:
                self.logger.debug("No improvements in last iteration, finishing")
                return "finish"

            # Continue if we're making progress
            state['current_step'] = current_step + 1
            return "continue"

        except Exception as e:
            self.logger.error(f"Error in continuation check: {e}")
            return "finish"

    def _iterative_field_discovery(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Perform context-enriched field discovery.
        """
        try:
            # Create context from previously discovered fields
            discovered = state.get('discovered_fields', {})
            document = state.get('document', '')

            if discovered:
                # Create enriched prompt with context
                context = f"Previously extracted: {json.dumps(discovered, indent=2)}"
                enriched_document = f"{context}\n\nDocument to analyze:\n{document}"

                # Extract with enriched context
                enriched_case_file = self._extract_case_file(enriched_document)
                if enriched_case_file:
                    state['case_file'] = enriched_case_file

            return state

        except Exception as e:
            self.logger.error(f"Error in iterative field discovery: {e}")
            state['error'] = str(e)
            return state

    def _finalize_json(self, state: JSONEnrichmentState) -> JSONEnrichmentState:
        """
        Create final CaseFileParsed with all discovered data.
        """
        try:
            final_case_file = state.get('case_file')
            if final_case_file:
                # Add metadata about extraction process
                discovered_count = len(state.get('discovered_fields', {}))
                steps_taken = state.get('current_step', 0)

                self.logger.info(f"Extraction completed: {discovered_count} fields in {steps_taken} steps")

            return state

        except Exception as e:
            self.logger.error(f"Error in JSON finalization: {e}")
            state['error'] = str(e)
            return state

    # Legacy compatibility methods

    def call_llm(self, document: str) -> Optional[CaseFileParsed]:
        """
        Legacy method for backward compatibility.

        This method provides the same interface as the original JSONParser
        while leveraging the new architecture.
        """
        try:
            if self.extraction_mode == "legacy":
                # Use legacy single-pass extraction
                return self._extract_case_file(document)
            else:
                # Use iterative workflow
                result = self.parse(document)
                return result.case_file if result and hasattr(result, 'case_file') else None

        except Exception as e:
            self.logger.error(f"Error in call_llm: {e}")
            return None

    def parse_case_files(self, case_files_df: pd.DataFrame,
                        max_files: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Legacy batch processing method for backward compatibility.
        """
        parsed_files = []
        files_to_process = case_files_df.iloc[:max_files] if max_files else case_files_df

        self.logger.info(f"Processing {len(files_to_process)} case files...")

        for idx, row in files_to_process.iterrows():
            self.logger.info(f"Processing file {idx + 1}/{len(files_to_process)}: {row.get('filename', 'unknown')}")

            # Preprocess the document content
            content = self.text_preprocessor.remove_headers(row["contents"])

            # Call the LLM
            parsed_file = self.call_llm(content)

            try:
                if parsed_file is not None:
                    # Convert to dictionary
                    parsed_file_json = parsed_file.model_dump(
                        exclude_unset=True,
                        exclude_defaults=True,
                        exclude_none=True,
                    )

                    # Add filename to the result
                    parsed_file_json["filename"] = row.get('filename', f'file_{idx}')
                    parsed_files.append(parsed_file_json)

                else:
                    # Handle parsing failure
                    self.logger.warning(f"Failed to parse file: {row.get('filename', f'file_{idx}')}")
                    parsed_files.append({
                        "filename": row.get('filename', f'file_{idx}'),
                        "parsing_error": "LLM returned None"
                    })

            except Exception as e:
                self.logger.error(f"Error processing parsed result: {e}")
                parsed_files.append({
                    "filename": row.get('filename', f'file_{idx}'),
                    "parsing_error": str(e)
                })

        success_count = sum(1 for f in parsed_files if "parsing_error" not in f)
        success_rate = success_count / len(parsed_files) if parsed_files else 0

        self.logger.info(f"Parsing completed. Success rate: {success_rate:.2%} ({success_count}/{len(parsed_files)})")

        return parsed_files

    # Abstract method implementations (inherited from parent)

    def _convert_to_json_state(self, case_file: CaseFileParsed) -> JSONEnrichmentState:
        """Convert CaseFileParsed to JSONEnrichmentState format."""
        return {
            "document": "",
            "graphs": [],
            "accumulated_triplets": [],
            "current_step": 0,
            "max_steps": self.max_enrichment_steps,
            "combined_nodes": {},
            "combined_relationships": {},
            "enriched_prompt": None,
            "error": None,
            "discovered_fields": case_file.model_dump(exclude_unset=True, exclude_none=True),
            "schema_violations": [],
            "extraction_mode": self.extraction_mode,
            "case_file": case_file,
            "field_confidence": {},
            "iteration_improvements": {}
        }

    def parse(self, document: str, max_steps: Optional[int] = None, thread_id: str = "default") -> Optional[JSONEnrichmentState]:
        """
        Parse document using iterative workflow or legacy mode.
        """
        try:
            if self.extraction_mode == "legacy":
                # Legacy single-pass extraction
                case_file = self._extract_case_file(document)
                if case_file:
                    return self._convert_to_json_state(case_file)
                return None
            else:
                # Use iterative workflow
                initial_state = {
                    "document": document,
                    "graphs": [],
                    "accumulated_triplets": [],
                    "current_step": 0,
                    "max_steps": max_steps or self.max_enrichment_steps,
                    "combined_nodes": {},
                    "combined_relationships": {},
                    "enriched_prompt": None,
                    "error": None,
                    "discovered_fields": {},
                    "schema_violations": [],
                    "extraction_mode": self.extraction_mode,
                    "case_file": None,
                    "field_confidence": {},
                    "iteration_improvements": {}
                }

                # Execute workflow
                result = self.app.invoke(initial_state, config={"thread_id": thread_id})
                return result

        except Exception as e:
            self.logger.error(f"Error in parse: {e}")
            return None

    def parse_batch(self, documents: List[str], max_steps: Optional[int] = None) -> List[Optional[JSONEnrichmentState]]:
        """Parse multiple documents using the workflow."""
        results = []
        for i, document in enumerate(documents):
            thread_id = f"batch_{i}"
            result = self.parse(document, max_steps, thread_id)
            results.append(result)
        return results

    def get_workflow_visualization(self) -> str:
        """Get Mermaid diagram of the JSON extraction workflow."""
        return """
        graph TD
            A[preprocess] --> B[initial_extraction]
            B --> C[extract_json]
            C --> D[validate_schema]
            D -->|continue| E[iterative_discovery]
            D -->|finish| F[finalize]
            E --> C
            F --> G[End]
        """

    def get_parsing_capabilities(self) -> Dict[str, Any]:
        """Get parser capabilities and configuration."""
        return {
            "available_providers": self.llm_provider_manager.get_available_providers() if hasattr(self.llm_provider_manager, 'get_available_providers') else ["llm_provider_manager"],
            "max_enrichment_steps": self.max_enrichment_steps,
            "extraction_mode": self.extraction_mode,
            "schema_loaded": False,  # JSON doesn't use graph schema
            "allowed_nodes": [],
            "allowed_relationships": [],
            "model_config": self.model_config,
            "supports_iterative": True,
            "supports_legacy": True
        }

    # Additional utility methods for legacy compatibility

    def clean_parsed_files(self, parsed_files: List[Dict[str, Any]]) -> pd.DataFrame:
        """Clean and normalize parsed case files for analysis."""
        # Get all possible fields from the CaseFileParsed schema
        all_fields = set(CaseFileParsed.model_fields.keys())

        cleaned_files = []
        for parsed_file in parsed_files:
            cleaned_file = parsed_file.copy()

            # Add missing main fields with None values
            for field in all_fields:
                if field not in cleaned_file:
                    cleaned_file[field] = None

            # Convert complex nested structures to JSON strings for DataFrame compatibility
            for field, field_value in cleaned_file.items():
                if isinstance(field_value, (dict, list)):
                    cleaned_file[field] = json.dumps(field_value, default=str)

            cleaned_files.append(cleaned_file)

        return pd.json_normalize(cleaned_files)

    def load_and_parse_case_files(self, **kwargs) -> tuple:
        """Legacy method for complete workflow compatibility."""
        return self.case_file_manager.load_casefiles(**kwargs)

    def store_parsed_files(self, parsed_df: pd.DataFrame, **kwargs) -> None:
        """Legacy method for storing parsed files."""
        self.case_file_manager.store_casefiles(parsed_files_df=parsed_df, **kwargs)

    def get_parsing_statistics(self, parsed_files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Legacy method for parsing statistics."""
        total_files = len(parsed_files)
        successful_files = len([f for f in parsed_files if "parsing_error" not in f])
        failed_files = total_files - successful_files

        success_rate = successful_files / total_files if total_files > 0 else 0

        return {
            "total_files": total_files,
            "successful_files": successful_files,
            "failed_files": failed_files,
            "success_rate": success_rate,
            "success_percentage": f"{success_rate:.1%}"
        }

    # Required abstract method implementations from ILangGraphParser
    # (These are not used for JSON parsing but required for interface compliance)

    def _convert_to_graph_document(self, langchain_graph) -> ParseDocument:
        """Convert LangChain graph document to ParseDocument format (not used for JSON)."""
        # JSON parser doesn't use graph documents, return empty ParseDocument
        return ParseDocument(
            data={"nodes": [], "relationships": []},
            source_text="",
            metadata={"conversion_method": "json_parser_placeholder"}
        )

    def _iterative_extraction(self, state: EnrichmentState) -> EnrichmentState:
        """Perform iterative extraction (JSON uses _extract_json_fields instead)."""
        # For JSON parser, delegate to JSON-specific method
        if 'discovered_fields' in state:
            return self._extract_json_fields(state)
        else:
            # Convert to JSON state and process
            json_state = self._preprocess_document(state)
            return self._extract_json_fields(json_state)

    def _merge_graphs(self, state: EnrichmentState) -> EnrichmentState:
        """Merge graphs (not applicable for JSON extraction)."""
        # JSON parser doesn't merge graphs, just return state unchanged
        return state

    def _should_continue(self, state: EnrichmentState) -> str:
        """Determine continuation (delegates to JSON-specific method)."""
        if 'discovered_fields' in state:
            return self._should_continue_extraction(state)
        else:
            return "finish"  # Default to finish for non-JSON states

    def _finalize_graph(self, state: EnrichmentState) -> EnrichmentState:
        """Finalize graph (delegates to JSON-specific method)."""
        if 'discovered_fields' in state:
            return self._finalize_json(state)
        else:
            return state