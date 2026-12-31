#!/usr/bin/env python3
"""
Unit tests for JSONParser class.

NOTE: Provider management tests are currently skipped as JSONParser now delegates
all provider management to LLMProviderManager, which has its own comprehensive test suite.
"""

import unittest
import sys
import os
from unittest.mock import patch, MagicMock, Mock
import pandas as pd
import pytest

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'src'))

from casefile_parser.parsers.json_parser.JSONParser import *
from casefile_parser.LLMProviderManager import LLMProviderManager

class TestJSONParser(unittest.TestCase):
    """Test cases for JSONParser functionality."""

    def setUp(self):
        """Set up test fixtures before each test method."""
        # Mock LLMProviderManager to avoid requiring actual provider setup
        mock_llm_manager = Mock(spec=LLMProviderManager)
        mock_llm = Mock()
        mock_llm_manager.get_provider.return_value = mock_llm
        mock_llm_manager.get_available_providers.return_value = ['bedrock']
        mock_llm_manager.max_attempts.return_value = 3
        mock_llm_manager.is_retryable_error.return_value = False
        mock_llm_manager.backoff_seconds.return_value = 0.0
        mock_llm_manager.model_config = {
            'model_id': 'global.anthropic.claude-haiku-5-5',
            'temperature': 0.0,
            'max_tokens': 4096
        }

        # Mock CaseFileManager and Text Preprocessor
        with patch('casefile_parser.parsers.json_parser.JSONParser.CaseFileManager'), \
             patch('casefile_parser.parsers.json_parser.JSONParser.TextPreprocessor'), \
             patch('casefile_parser.parsers.json_parser.JSONParser.LANGCHAIN_AVAILABLE', True):

            self.parser = JSONParser(
                llm_provider_manager=mock_llm_manager,
                dataset_path="test-path",
                model_config={'model_id': 'global.anthropic.claude-haiku-5-5', 'temperature': 0.0, 'max_tokens': 4096}
            )
            self.parser.model_id = "global.anthropic.claude-haiku-5-5"
            self.parser.temperature = 0.0
            self.parser.max_tokens = 4096

    def test_extract_case_file_from_reply_with_thinking_block(self):
        """A Claude reply with a thinking block before the text parses from its text block."""
        from langchain_core.messages import AIMessage

        self.parser.llm_provider_manager.current_provider = "anthropic"
        self.parser.llm_provider_manager.get_provider.return_value.invoke.return_value = AIMessage(content=[
            {"type": "thinking", "thinking": "", "signature": "sig"},
            {"type": "text", "text": '```json\n{"incident_case_id": "2023-001"}\n```'},
        ])

        case_file = self.parser._extract_case_file("Report text")

        self.assertIsNotNone(case_file)
        self.assertEqual(case_file.incident_case_id, "2023-001")

    def test_extract_case_file_from_string_reply(self):
        """A reply whose content is a plain string (OpenAI, Cohere) still parses."""
        from langchain_core.messages import AIMessage

        self.parser.llm_provider_manager.current_provider = "anthropic"
        self.parser.llm_provider_manager.get_provider.return_value.invoke.return_value = AIMessage(
            content='{"incident_case_id": "2023-002"}'
        )

        case_file = self.parser._extract_case_file("Report text")

        self.assertIsNotNone(case_file)
        self.assertEqual(case_file.incident_case_id, "2023-002")

    def test_extract_case_file_uses_fallback_provider_on_retry(self):
        """After a retryable error, the next attempt uses the provider fallback switched to."""
        from langchain_core.messages import AIMessage

        manager = self.parser.llm_provider_manager
        manager.current_provider = "bedrock"
        manager.get_provider.return_value.invoke.side_effect = Exception("429 rate limit")
        fallback_llm = Mock()
        fallback_llm.invoke.return_value = AIMessage(content='{"incident_case_id": "2023-003"}')
        manager.fallback_to_next_provider.return_value = fallback_llm
        manager.is_retryable_error.return_value = True
        manager.backoff_seconds.return_value = 0.5
        manager.get_provider.reset_mock(return_value=False, side_effect=False)  # __init__ calls it too

        with patch('casefile_parser.parsers.json_parser.JSONParser.time.sleep') as mock_sleep:
            case_file = self.parser._extract_case_file("Report text")

        self.assertEqual(case_file.incident_case_id, "2023-003")
        manager.get_provider.assert_called_once()
        manager.backoff_seconds.assert_called_once_with(1)
        mock_sleep.assert_called_once_with(0.5)

    def test_extract_case_file_attempts_follow_max_attempts(self):
        """With no max_retries, the number of attempts comes from the manager's max_attempts()."""
        manager = self.parser.llm_provider_manager
        manager.current_provider = "bedrock"
        failing_llm = manager.get_provider.return_value
        failing_llm.invoke.side_effect = Exception("503 service unavailable")
        manager.fallback_to_next_provider.return_value = failing_llm
        manager.is_retryable_error.return_value = True
        manager.max_attempts.return_value = 2

        self.assertIsNone(self.parser._extract_case_file("Report text"))
        self.assertEqual(failing_llm.invoke.call_count, 2)

    def test_extract_case_file_stops_on_non_retryable_error(self):
        manager = self.parser.llm_provider_manager
        manager.current_provider = "bedrock"
        manager.get_provider.return_value.invoke.side_effect = Exception("schema error")
        manager.is_retryable_error.return_value = False

        self.assertIsNone(self.parser._extract_case_file("Report text"))
        manager.fallback_to_next_provider.assert_not_called()

    def test_parser_initialization(self):
        """Test that JSONParser initializes correctly."""
        self.assertIsNotNone(self.parser)
        self.assertEqual(self.parser.model_id, "global.anthropic.claude-haiku-5-5")
        self.assertEqual(self.parser.max_tokens, 4096)
        self.assertEqual(self.parser.temperature, 0.0)
        self.assertIsNotNone(self.parser.logger)

    def test_get_parsing_statistics(self):
        """Test parsing statistics calculation."""
        # Test with successful files
        parsed_files = [
            {"filename": "file1", "incident_case_id": "123"},
            {"filename": "file2", "incident_case_id": "456"},
            {"filename": "file3", "parsing_error": "Failed"}
        ]
        
        stats = self.parser.get_parsing_statistics(parsed_files)
        
        self.assertEqual(stats["total_files"], 3)
        self.assertEqual(stats["successful_files"], 2)
        self.assertEqual(stats["failed_files"], 1)
        self.assertAlmostEqual(stats["success_rate"], 2/3, places=2)
        self.assertEqual(stats["success_percentage"], "66.7%")

    def test_get_parsing_statistics_empty(self):
        """Test parsing statistics with empty list."""
        stats = self.parser.get_parsing_statistics([])
        
        self.assertEqual(stats["total_files"], 0)
        self.assertEqual(stats["successful_files"], 0)
        self.assertEqual(stats["failed_files"], 0)
        self.assertEqual(stats["success_rate"], 0)

    def test_clean_parsed_files(self):
        """Test cleaning and normalization of parsed files."""
        parsed_files = [
            {
                "filename": "test1",
                "incident_case_id": "123",
                "victims_individuals": [{"name": "John Doe"}],
                "complex_field": {"nested": "data"}
            },
            {
                "filename": "test2",
                "parsing_error": "Failed to parse"
            }
        ]
        
        cleaned_df = self.parser.clean_parsed_files(parsed_files)
        
        self.assertIsInstance(cleaned_df, pd.DataFrame)
        self.assertEqual(len(cleaned_df), 2)
        self.assertIn("filename", cleaned_df.columns)
        
        # Check that complex fields were converted to JSON strings
        if "victims_individuals" in cleaned_df.columns:
            victims_value = cleaned_df.iloc[0]["victims_individuals"]
            self.assertIsInstance(victims_value, str)

    @pytest.mark.skip(reason="update_model_config method no longer exists - model config handled by LLMProviderManager")
    def test_update_model_config(self):
        """Test updating model configuration."""
        pass

    @pytest.mark.skip(reason="Legacy chain architecture changed - call_llm now uses LangGraph workflow")
    def test_call_llm_success(self):
        """Test successful LLM call."""
        pass

    @pytest.mark.skip(reason="Legacy chain architecture changed - call_llm now uses LangGraph workflow")
    def test_call_llm_failure(self):
        """Test LLM call with exception handling."""
        pass

    def test_parse_case_files(self):
        """Test parsing multiple case files."""
        # Create test DataFrame
        test_df = pd.DataFrame({
            "filename": ["file1.txt", "file2.txt"],
            "contents": ["Case content 1", "Case content 2"]
        })
        
        # Mock dependencies - use side_effect to return new dictionary each time
        mock_parsed_file = Mock()
        mock_parsed_file.model_dump.side_effect = lambda **kwargs: {
            "incident_case_id": "123",
            "crime_types": ["theft"]
        }
        
        with patch.object(self.parser, 'call_llm', return_value=mock_parsed_file):
            results = self.parser.parse_case_files(test_df, max_files=2)
        
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["filename"], "file1.txt")
        self.assertEqual(results[1]["filename"], "file2.txt")
        self.assertIn("incident_case_id", results[0])

    def test_parse_case_files_with_failures(self):
        """Test parsing case files with some failures."""
        test_df = pd.DataFrame({
            "filename": ["file1.txt", "file2.txt"],
            "contents": ["Case content 1", "Case content 2"]
        })
        
        # Mock call_llm to return None for first file, success for second
        call_count = 0
        def mock_call_llm(content):
            nonlocal call_count
            call_count += 1
            if call_count == 1:  # First call fails
                return None
            else:  # Second call succeeds
                mock_file = Mock()
                mock_file.model_dump.side_effect = lambda **kwargs: {"incident_case_id": "456"}
                return mock_file
        
        with patch.object(self.parser, 'call_llm', side_effect=mock_call_llm):
            results = self.parser.parse_case_files(test_df)
        
        self.assertEqual(len(results), 2)
        
        # First file should have parsing error, second should succeed
        has_error = any("parsing_error" in result for result in results)
        has_success = any("incident_case_id" in result for result in results)
        
        self.assertTrue(has_error, f"Expected at least one file to have parsing error, got: {results}")
        self.assertTrue(has_success, f"Expected at least one file to parse successfully, got: {results}")

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_import_error_handling(self):
        """Test comprehensive import error handling for all providers."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_partial_import_failures(self):
        """Test behavior when only some providers are available."""
        pass


class TestJSONParserIntegration(unittest.TestCase):
    """Integration tests for JSONParser (without actual AWS calls)."""

    @pytest.mark.skip(reason="Test needs update for new LLMProviderManager architecture")
    def test_complete_workflow_mock(self):
        """Test the complete workflow with mocked dependencies."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_provider_fallback(self):
        """Test fallback from Bedrock to API key provider."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_no_provider_available(self):
        """Test error when no provider is available."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_provider_retry_on_failure(self):
        """Test retry logic with provider switching."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_get_provider_status(self):
        """Test get_provider_status method returns comprehensive information."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_environment_configuration_loading(self):
        """Test environment configuration loading and API key detection."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_preferred_provider_selection(self):
        """Test that preferred provider is selected when specified and available."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_model_mapping_functionality(self):
        """Test model ID mapping between providers."""
        pass

    @pytest.mark.skip(reason="Provider management moved to LLMProviderManager - see test_llm_provider_manager.py")
    def test_fallback_disabled(self):
        """Test behavior when fallback is disabled."""
        pass




if __name__ == '__main__':
    unittest.main()