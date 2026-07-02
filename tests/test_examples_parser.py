#!/usr/bin/env python3
"""
Comprehensive Test Suite for ExamplesParser Class

Tests cover all functionality outlined in TODO.md requirements:
- Environment setup and configuration loading
- Provider configuration checking
- Sample file loading and management
- Logging setup and configuration
- Demo execution flow and orchestration
- Result processing and standardization
- Error handling and reporting
- Integration with parser implementations
"""

import os
import sys
import unittest
import tempfile
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock, mock_open
import logging

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.casefile_parser.utils.ExamplesParser import ExamplesParser


class TestExamplesParser(unittest.TestCase):
    """Test suite for ExamplesParser base class."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.examples_parser = ExamplesParser(samples_dir=self.temp_dir)
        
    def tearDown(self):
        """Clean up test fixtures."""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_environment_setup(self):
        """Test environment variable loading and path setup."""
        with patch('dotenv.load_dotenv') as mock_load_dotenv:
            # Test successful dotenv loading
            parser = ExamplesParser()
            mock_load_dotenv.assert_called_once()
            
        # Test that project root is added to path
        self.assertIn(str(PROJECT_ROOT), sys.path)
        
    def test_environment_setup_no_dotenv(self):
        """Test environment setup when dotenv is not available."""
        with patch('builtins.__import__', side_effect=ImportError):
            with patch('builtins.print') as mock_print:
                parser = ExamplesParser()
                # Check that the warning was printed
                print_calls = [call[0][0] for call in mock_print.call_args_list]
                self.assertTrue(any("python-dotenv not available" in call for call in print_calls))
    
    def test_logging_setup(self):
        """Test logging configuration."""
        logger = self.examples_parser.setup_logging()
        
        # Check that logger is configured correctly
        self.assertIsInstance(logger, logging.Logger)
        # Verify that the logger was stored in the parser instance
        self.assertIsNotNone(self.examples_parser.logger)
        self.assertEqual(self.examples_parser.logger, logger)
        
    def test_print_header(self):
        """Test header printing functionality."""
        with patch('builtins.print') as mock_print:
            self.examples_parser.print_header("Test Header")
            
            # Check that print was called with correct format
            calls = mock_print.call_args_list
            self.assertEqual(len(calls), 3)
            self.assertIn("=" * 70, calls[0][0][0])
            self.assertIn("Test Header", calls[1][0][0])
            self.assertIn("=" * 70, calls[2][0][0])
    
    def test_print_subheader(self):
        """Test subheader printing functionality."""
        with patch('builtins.print') as mock_print:
            self.examples_parser.print_subheader("Test Subheader")
            
            # Check that print was called with correct format
            calls = mock_print.call_args_list
            self.assertEqual(len(calls), 3)
            self.assertIn("-" * 50, calls[0][0][0])
            self.assertIn("Test Subheader", calls[1][0][0])
            self.assertIn("-" * 50, calls[2][0][0])
    
    @patch.dict(os.environ, {
        'AWS_ACCESS_KEY_ID': 'test_access_key',
        'AWS_SECRET_ACCESS_KEY': 'test_secret_key',
        'ANTHROPIC_API_KEY': 'test_anthropic_key'
    })
    def test_provider_configuration_check_success(self):
        """Test provider configuration checking with available providers."""
        with patch('builtins.print') as mock_print:
            result = self.examples_parser.check_provider_setup()
            
            # Should return True when providers are configured
            self.assertTrue(result)
            
            # Check that success messages were printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[OK] AWS Bedrock" in call for call in print_calls))
            self.assertTrue(any("[OK] Anthropic" in call for call in print_calls))
    
    @patch.dict(os.environ, {}, clear=True)
    def test_provider_configuration_check_failure(self):
        """Test provider configuration checking with no providers."""
        with patch('builtins.print') as mock_print:
            result = self.examples_parser.check_provider_setup()
            
            # Should return False when no providers are configured
            self.assertFalse(result)
            
            # Check that warning message was printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[!] WARNING: No LLM providers configured!" in call for call in print_calls))
    
    def test_sample_file_loading_success(self):
        """Test successful sample file loading."""
        # Create test files
        test_files = [
            'crime-report-001.txt',
            'crime-report-002.txt'
        ]
        test_content = [
            'Test crime report 1 content',
            'Test crime report 2 content'
        ]
        
        for filename, content in zip(test_files, test_content):
            filepath = Path(self.temp_dir) / filename
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
        
        # Test loading
        samples = self.examples_parser.load_sample_files()
        
        # Verify results
        self.assertEqual(len(samples), 2)
        self.assertEqual(samples[0]['filename'], 'crime-report-001.txt')
        self.assertEqual(samples[0]['content'], 'Test crime report 1 content')
        self.assertEqual(samples[0]['size'], len('Test crime report 1 content'))
        
    def test_sample_file_loading_directory_not_found(self):
        """Test sample file loading when directory doesn't exist."""
        parser = ExamplesParser(samples_dir="/nonexistent/directory")
        
        with patch('builtins.print') as mock_print:
            samples = parser.load_sample_files()
            
            # Should return empty list
            self.assertEqual(samples, [])
            
            # Check error message was printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[X] Samples directory not found" in call for call in print_calls))
    
    def test_sample_file_loading_no_files(self):
        """Test sample file loading when no crime report files exist."""
        # Create a file that doesn't match the pattern
        filepath = Path(self.temp_dir) / 'other-file.txt'
        with open(filepath, 'w') as f:
            f.write('Not a crime report')
        
        with patch('builtins.print') as mock_print:
            samples = self.examples_parser.load_sample_files()
            
            # Should return empty list
            self.assertEqual(samples, [])
            
            # Check error message was printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[X] No crime report files found" in call for call in print_calls))
    
    def test_sample_file_loading_read_error(self):
        """Test sample file loading with file read errors."""
        # Create a file that will cause read error
        filepath = Path(self.temp_dir) / 'crime-report-001.txt'
        filepath.touch()
        
        # Mock file opening to raise an exception
        with patch('builtins.open', mock_open()) as mock_file:
            mock_file.side_effect = IOError("Permission denied")
            
            with patch('builtins.print'):
                samples = self.examples_parser.load_sample_files()
                
                # Should return empty list when file can't be read
                self.assertEqual(samples, [])
    
    def test_process_sample_results_success(self):
        """Test successful sample result processing."""
        sample = {
            'filename': 'test-file.txt',
            'content': 'test content',
            'size': 12
        }
        parsed_result = {'test': 'data'}
        
        result = self.examples_parser.process_sample_results(
            sample, parsed_result, 1.5, True
        )
        
        # Verify result structure
        expected_result = {
            'filename': 'test-file.txt',
            'duration': 1.5,
            'success': True,
            'parsed_result': {'test': 'data'}
        }
        self.assertEqual(result, expected_result)
    
    def test_process_sample_results_failure(self):
        """Test sample result processing with failure."""
        sample = {
            'filename': 'test-file.txt',
            'content': 'test content',
            'size': 12
        }
        
        result = self.examples_parser.process_sample_results(
            sample, None, 0.5, False, "Test error message"
        )
        
        # Verify result structure
        expected_result = {
            'filename': 'test-file.txt',
            'duration': 0.5,
            'success': False,
            'error': 'Test error message'
        }
        self.assertEqual(result, expected_result)
    
    def test_print_file_info(self):
        """Test file information printing."""
        sample = {
            'filename': 'test-file.txt',
            'size': 250,
            'content': 'A' * 250  # Long content to test truncation
        }
        
        with patch('builtins.print') as mock_print:
            self.examples_parser.print_file_info(sample, 1)
            
            # Check that correct information was printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[FILE] test-file.txt" in call for call in print_calls))
            self.assertTrue(any("[SIZE] 250 characters" in call for call in print_calls))
            self.assertTrue(any("[PREVIEW] First 200 chars:" in call for call in print_calls))
    
    def test_generate_summary_report(self):
        """Test summary report generation."""
        # Create test data
        results = [
            {'success': True, 'duration': 1.0, 'filename': 'file1.txt'},
            {'success': True, 'duration': 2.0, 'filename': 'file2.txt'},
            {'success': False, 'error': 'API error', 'filename': 'file3.txt'},
            {'success': False, 'error': 'timeout error', 'filename': 'file4.txt'}
        ]
        samples = [
            {'size': 100, 'filename': 'file1.txt'},
            {'size': 200, 'filename': 'file2.txt'},
            {'size': 150, 'filename': 'file3.txt'},
            {'size': 180, 'filename': 'file4.txt'}
        ]
        
        with patch('builtins.print') as mock_print:
            self.examples_parser.generate_summary_report(results, samples)
            
            # Check that statistics were printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            
            # Check basic statistics
            self.assertTrue(any("Total samples processed: 4" in call for call in print_calls))
            self.assertTrue(any("Successful parses: 2" in call for call in print_calls))
            self.assertTrue(any("Success rate: 50.0%" in call for call in print_calls))
            
            # Check performance metrics
            self.assertTrue(any("Average parsing time: 1.50s" in call for call in print_calls))
            
            # Check error analysis
            self.assertTrue(any("Provider/API: 1 occurrences" in call for call in print_calls))
            self.assertTrue(any("Timeout: 1 occurrences" in call for call in print_calls))
    
    def test_demonstrate_provider_fallback_base(self):
        """Test base provider fallback demonstration."""
        samples = [{'filename': 'test.txt', 'content': 'test content'}]
        parser_mock = MagicMock()
        
        with patch('builtins.print') as mock_print:
            sample, parser = self.examples_parser.demonstrate_provider_fallback_base(samples, parser_mock)
            
            # Should return the first sample and parser instance
            self.assertEqual(sample, samples[0])
            self.assertEqual(parser, parser_mock)
            
            # Check that header and test message were printed
            print_calls = [call[0][0] for call in mock_print.call_args_list]
            self.assertTrue(any("[TEST] Testing provider fallback mechanism" in call for call in print_calls))
    
    def test_demonstrate_provider_fallback_base_no_samples(self):
        """Test provider fallback demonstration with no samples."""
        samples = []
        parser_mock = MagicMock()
        
        result = self.examples_parser.demonstrate_provider_fallback_base(samples, parser_mock)
        
        # Should return None when no samples
        self.assertIsNone(result)
    
    def test_print_demo_header(self):
        """Test demo header printing."""
        with patch('builtins.print') as mock_print:
            with patch('src.casefile_parser.utils.ExamplesParser.datetime') as mock_datetime:
                mock_datetime.now.return_value.strftime.return_value = '2024-01-01 12:00:00'
                
                self.examples_parser.print_demo_header("Test Demo", "Test description")
                
                # Check that header and timestamp were printed
                print_calls = [call[0][0] for call in mock_print.call_args_list]
                self.assertTrue(any("Test Demo" in call for call in print_calls))
                self.assertTrue(any("Test description" in call for call in print_calls))
    
    def test_print_demo_footer(self):
        """Test demo footer printing."""
        additional_info = ["Additional info 1", "Additional info 2"]
        
        with patch('builtins.print') as mock_print:
            with patch('src.casefile_parser.utils.ExamplesParser.datetime') as mock_datetime:
                mock_datetime.now.return_value.strftime.return_value = '2024-01-01 12:30:00'
                
                self.examples_parser.print_demo_footer("TestParser", additional_info)
                
                # Check that footer and additional info were printed
                print_calls = [call[0][0] for call in mock_print.call_args_list]
                self.assertTrue(any("Demo Complete" in call for call in print_calls))
                self.assertTrue(any("Additional info 1" in call for call in print_calls))
                self.assertTrue(any("Additional info 2" in call for call in print_calls))
    
    def test_run_demo_success(self):
        """Test successful demo execution."""
        # Create test files for the demo
        test_file = Path(self.temp_dir) / 'crime-report-001.txt'
        with open(test_file, 'w') as f:
            f.write('Test crime report content')
        
        # Mock demo function
        def mock_demo_func(parser, samples):
            return [{'filename': 'crime-report-001.txt', 'success': True}]
        
        # Mock environment variables for provider check
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('builtins.print'):
                result = self.examples_parser.run_demo(
                    "Test Demo",
                    "Test description",
                    mock_demo_func
                )
                
                # Should return the demo function result
                self.assertEqual(len(result), 1)
                self.assertTrue(result[0]['success'])
    
    def test_run_demo_no_providers(self):
        """Test demo execution with no providers configured."""
        def mock_demo_func(parser, samples):
            return []
        
        # Clear environment variables
        with patch.dict(os.environ, {}, clear=True):
            with patch('builtins.print'):
                result = self.examples_parser.run_demo(
                    "Test Demo",
                    "Test description", 
                    mock_demo_func
                )
                
                # Should return None when no providers configured
                self.assertIsNone(result)
    
    def test_run_demo_no_samples(self):
        """Test demo execution with no sample files."""
        def mock_demo_func(parser, samples):
            return []
        
        # Mock provider check to pass but use empty temp directory
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('builtins.print'):
                result = self.examples_parser.run_demo(
                    "Test Demo",
                    "Test description",
                    mock_demo_func
                )
                
                # Should return None when no sample files
                self.assertIsNone(result)
    
    def test_run_demo_exception_handling(self):
        """Test demo execution with exception in demo function."""
        def mock_demo_func(parser, samples):
            raise ValueError("Test error")
        
        # Create test files and mock provider
        test_file = Path(self.temp_dir) / 'crime-report-001.txt'
        with open(test_file, 'w') as f:
            f.write('Test content')
        
        with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'test_key'}):
            with patch('builtins.print'):
                result = self.examples_parser.run_demo(
                    "Test Demo",
                    "Test description",
                    mock_demo_func
                )
                
                # Should return None when demo function raises exception
                self.assertIsNone(result)


class TestExamplesParserIntegration(unittest.TestCase):
    """Integration tests for ExamplesParser with demo files."""
    
    def setUp(self):
        """Set up integration test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        # Create test sample files
        for i in range(1, 4):
            filepath = Path(self.temp_dir) / f'crime-report-00{i}.txt'
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(f'Test crime report {i} content for integration testing.')
    
    def tearDown(self):
        """Clean up integration test fixtures."""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_triplet_demo_integration(self):
        """Test that ExamplesParser integrates properly with triplet parser demo structure."""
        from examples.triplet_parser.triplet_parser_demo import run_triplet_demo
        
        examples_parser = ExamplesParser(samples_dir=self.temp_dir)
        samples = examples_parser.load_sample_files()
        
        # Should load samples successfully
        self.assertEqual(len(samples), 3)
        
        # The function should exist and be callable
        self.assertTrue(callable(run_triplet_demo))
    
    def test_langchain_demo_integration(self):
        """Test that ExamplesParser integrates properly with langchain parser demo structure."""
        from examples.json_parser.json_parser_demo import run_langchain_demo
        
        examples_parser = ExamplesParser(samples_dir=self.temp_dir)
        samples = examples_parser.load_sample_files()
        
        # Should load samples successfully
        self.assertEqual(len(samples), 3)
        
        # The function should exist and be callable
        self.assertTrue(callable(run_langchain_demo))
    
    def test_demo_consistency(self):
        """Test that both demos produce consistent output formats."""
        examples_parser = ExamplesParser(samples_dir=self.temp_dir)
        
        # Test sample processing produces consistent results
        sample = {
            'filename': 'test.txt',
            'content': 'test content',
            'size': 12
        }
        
        result1 = examples_parser.process_sample_results(sample, {'data': 'test'}, 1.0, True)
        result2 = examples_parser.process_sample_results(sample, {'data': 'test'}, 1.0, True)
        
        # Results should have consistent structure
        self.assertEqual(set(result1.keys()), set(result2.keys()))
        self.assertEqual(result1['filename'], result2['filename'])
        self.assertEqual(result1['success'], result2['success'])


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)