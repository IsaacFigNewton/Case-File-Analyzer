#!/usr/bin/env python3
"""
Unit tests for StructuredLogger class (Simplified Interface).

Tests the simplified logging operations focused on core functionality.
Removed excessive formatting, analysis, and verbose output tests that 
were testing removed functionality.

Test Coverage:
- Basic logging methods (info, warning, error)
- Parsing result logging
- Processing error logging with context
- Metrics logging
- Logger initialization
"""

import pytest
import logging
import io
import sys
import os
from unittest.mock import Mock, patch, MagicMock
from typing import Dict, List, Any

# Add src to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from casefile_parser.StructuredLogger import StructuredLogger


class TestStructuredLogger:
    """Test suite for simplified StructuredLogger class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        # Create a logger that captures output
        self.test_logger = logging.getLogger("test_logger")
        self.test_logger.setLevel(logging.DEBUG)
        
        # Create string buffer to capture log output
        self.log_capture = io.StringIO()
        self.handler = logging.StreamHandler(self.log_capture)
        self.handler.setLevel(logging.DEBUG)
        
        # Set format to include log level names
        formatter = logging.Formatter('%(levelname)s: %(message)s')
        self.handler.setFormatter(formatter)
        
        # Clear any existing handlers
        self.test_logger.handlers = []
        self.test_logger.addHandler(self.handler)
        
        # Create StructuredLogger instance
        self.structured_logger = StructuredLogger(self.test_logger)

    def teardown_method(self):
        """Clean up test fixtures."""
        self.handler.close()
        self.log_capture.close()

    def test_initialization(self):
        """Test StructuredLogger initialization."""
        # Test with explicit logger
        logger = StructuredLogger(self.test_logger)
        assert logger.logger == self.test_logger
        
        # Test with default logger
        default_logger = StructuredLogger()
        assert default_logger.logger is not None

    def test_log_info_message(self):
        """Test basic info logging."""
        message = "This is an info message"
        self.structured_logger.log_info(message)
        
        output = self.log_capture.getvalue()
        assert message in output
        assert "INFO" in output

    def test_log_warning_message(self):
        """Test basic warning logging."""
        message = "This is a warning message"
        self.structured_logger.log_warning(message)
        
        output = self.log_capture.getvalue()
        assert message in output
        assert "WARNING" in output

    def test_log_error_message(self):
        """Test basic error logging."""
        message = "This is an error message"
        self.structured_logger.log_error(message)
        
        output = self.log_capture.getvalue()
        assert message in output
        assert "ERROR" in output

    def test_log_parsing_result_basic(self):
        """Test parsing result logging with basic data."""
        path = "JSON"
        nodes = [{"id": "node1"}, {"id": "node2"}]
        relationships = [{"source": "node1", "target": "node2", "type": "CONNECTS"}]
        
        self.structured_logger.log_parsing_result(path, nodes, relationships)
        
        output = self.log_capture.getvalue()
        assert f"Parsing completed via {path}" in output
        assert "2 nodes" in output
        assert "1 relationships" in output

    def test_log_parsing_result_with_timing(self):
        """Test parsing result logging with processing time."""
        path = "GRAPH"
        nodes = [{"id": "node1"}]
        relationships = []
        processing_time = 1.234
        
        self.structured_logger.log_parsing_result(path, nodes, relationships, processing_time)
        
        output = self.log_capture.getvalue()
        assert f"Parsing completed via {path}" in output
        assert "1 nodes" in output
        assert "0 relationships" in output
        assert "1.234s" in output

    def test_log_processing_error_basic(self):
        """Test processing error logging."""
        error = ValueError("Test error")
        context = "document_processing"
        
        self.structured_logger.log_processing_error(error, context)
        
        output = self.log_capture.getvalue()
        assert "Processing error in document_processing" in output
        assert "Test error" in output
        assert "ERROR" in output

    def test_log_processing_error_with_traceback(self):
        """Test processing error logging with traceback info."""
        error = RuntimeError("Runtime error")
        context = "chain_building"
        traceback_info = "Traceback (most recent call last):\n  File..."
        
        self.structured_logger.log_processing_error(error, context, traceback_info)
        
        output = self.log_capture.getvalue()
        assert "Processing error in chain_building" in output
        assert "Runtime error" in output
        assert "Traceback:" in output
        assert "File..." in output

    def test_log_metrics_basic(self):
        """Test basic metrics logging."""
        metrics = {
            "nodes_processed": 50,
            "relationships_found": 25,
            "processing_time": 3.45,
            "success_rate": 0.95
        }
        
        self.structured_logger.log_metrics(metrics)
        
        output = self.log_capture.getvalue()
        assert "Metrics:" in output
        assert "nodes_processed" in output
        assert "50" in output
        assert "relationships_found" in output
        assert "25" in output


class TestStructuredLoggerIntegration:
    """Integration tests for StructuredLogger."""
    
    def test_real_world_logging_scenario(self):
        """Test a realistic logging scenario."""
        logger = StructuredLogger()
        
        # Simulate a parsing workflow
        with patch.object(logger.logger, 'info') as mock_info, \
             patch.object(logger.logger, 'error') as mock_error:
            
            # Log processing start
            logger.log_info("Starting document processing")
            
            # Log parsing results
            nodes = [{"type": "Person", "name": "John"}, {"type": "Location", "name": "NYC"}]
            relationships = [{"source": "John", "target": "NYC", "type": "LIVES_IN"}]
            logger.log_parsing_result("GRAPH", nodes, relationships, 2.1)
            
            # Log metrics
            metrics = {"total_entities": 2, "unique_relationships": 1}
            logger.log_metrics(metrics)
            
            # Log error
            error = Exception("Processing failed")
            logger.log_processing_error(error, "entity_extraction")
            
            # Verify calls were made
            # info: 1 (start) + 2 (parsing result + timing) + 1 (metrics) = 4
            assert mock_info.call_count == 4  # info, parsing result, processing time, metrics
            assert mock_error.call_count == 1