#!/usr/bin/env python3
"""
Unit tests for MetricsCollector class (Simplified Interface).

Tests simplified metrics collection focused on core functionality.
Removed advanced monitoring, provider performance tracking, and statistical
analysis tests that were testing removed functionality.

Test Coverage:
- Basic initialization
- Success/failure counting  
- Processing time tracking
- Error rate calculation
- Health status monitoring
- Metrics retrieval
"""

import pytest
import logging
import time
from unittest.mock import Mock, patch
from typing import Dict, List, Any

from casefile_parser.utils.MetricsCollector import MetricsCollector


class TestMetricsCollector:
    """Test suite for simplified MetricsCollector class."""
    
    def setup_method(self):
        """Set up test fixtures."""
        self.mock_logger = Mock(spec=logging.Logger)
        self.collector = MetricsCollector(logger=self.mock_logger)
        
        # Sample processing results for testing
        self.successful_result = {
            'error_type': None,
            'processing_time': 1.5
        }
        
        self.failed_result = {
            'error_type': 'ParseError',
            'processing_time': 0.8
        }

    def test_initialization(self):
        """Test MetricsCollector initialization."""
        collector = MetricsCollector()
        assert collector.logger is not None
        
        # Test with custom logger
        custom_logger = Mock()
        collector_with_logger = MetricsCollector(logger=custom_logger)
        assert collector_with_logger.logger == custom_logger
        
        # Check initial metrics
        metrics = collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 0
        assert metrics['successful_processing'] == 0
        assert metrics['failed_processing'] == 0
        assert metrics['success_rate'] == 0.0
        assert metrics['error_rate'] == 0.0

    def test_record_successful_processing(self):
        """Test recording successful processing results."""
        self.collector.record_processing(self.successful_result)
        
        metrics = self.collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 1
        assert metrics['successful_processing'] == 1
        assert metrics['failed_processing'] == 0
        assert metrics['success_rate'] == 1.0
        assert metrics['error_rate'] == 0.0
        assert metrics['total_processing_time'] == 1.5
        assert metrics['avg_processing_time'] == 1.5

    def test_record_failed_processing(self):
        """Test recording failed processing results."""
        self.collector.record_processing(self.failed_result)
        
        metrics = self.collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 1
        assert metrics['successful_processing'] == 0
        assert metrics['failed_processing'] == 1
        assert metrics['success_rate'] == 0.0
        assert metrics['error_rate'] == 1.0
        assert metrics['total_processing_time'] == 0.8
        assert metrics['avg_processing_time'] == 0.8

    def test_record_mixed_processing_results(self):
        """Test recording multiple processing results."""
        # Record 2 successes and 1 failure
        self.collector.record_processing(self.successful_result)
        self.collector.record_processing({'error_type': None, 'processing_time': 2.0})
        self.collector.record_processing(self.failed_result)
        
        metrics = self.collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 3
        assert metrics['successful_processing'] == 2
        assert metrics['failed_processing'] == 1
        assert abs(metrics['success_rate'] - (2/3)) < 0.01
        assert abs(metrics['error_rate'] - (1/3)) < 0.01
        
        # Check average processing time: (1.5 + 2.0 + 0.8) / 3 = 1.433...
        expected_avg = (1.5 + 2.0 + 0.8) / 3
        assert abs(metrics['avg_processing_time'] - expected_avg) < 0.01

    def test_processing_time_tracking(self):
        """Test processing time accumulation and averaging."""
        processing_times = [1.0, 1.5, 2.0, 0.5, 3.0]
        
        for time_val in processing_times:
            result = {'error_type': None, 'processing_time': time_val}
            self.collector.record_processing(result)
        
        metrics = self.collector.get_current_metrics()
        assert metrics['total_processing_time'] == sum(processing_times)
        assert abs(metrics['avg_processing_time'] - (sum(processing_times) / len(processing_times))) < 0.01

    def test_processing_without_time(self):
        """Test processing records without timing information."""
        result = {'error_type': None}  # No processing_time
        self.collector.record_processing(result)
        
        metrics = self.collector.get_current_metrics()
        assert metrics['total_processing_time'] == 0.0
        assert metrics['avg_processing_time'] == 0.0
        assert metrics['successful_processing'] == 1

    def test_error_rate_calculation(self):
        """Test error rate calculation with various scenarios."""
        # All successful
        for i in range(10):
            self.collector.record_processing({'error_type': None, 'processing_time': 1.0})
        
        metrics = self.collector.get_current_metrics()
        assert metrics['error_rate'] == 0.0
        assert metrics['success_rate'] == 1.0
        
        # Add some failures
        for i in range(5):
            self.collector.record_processing({'error_type': 'TestError', 'processing_time': 1.0})
        
        metrics = self.collector.get_current_metrics()
        # 10 successful, 5 failed out of 15 total
        assert abs(metrics['error_rate'] - (5/15)) < 0.01
        assert abs(metrics['success_rate'] - (10/15)) < 0.01

    def test_get_current_metrics(self):
        """Test metrics snapshot retrieval."""
        # Record some processing
        self.collector.record_processing(self.successful_result)
        self.collector.record_processing(self.failed_result)
        
        metrics = self.collector.get_current_metrics()
        
        # Should be a copy, not the original
        metrics['total_documents_processed'] = 999
        actual_metrics = self.collector.get_current_metrics()
        assert actual_metrics['total_documents_processed'] == 2  # unchanged

    def test_get_health_status_healthy(self):
        """Test health status calculation for healthy state."""
        # Record mostly successful processing (error rate < 10%)
        for i in range(20):
            self.collector.record_processing({'error_type': None})
        # Add 1 failure (5% error rate)
        self.collector.record_processing({'error_type': 'TestError'})
        
        health = self.collector.get_health_status()
        assert health['status'] == 'healthy'
        assert abs(health['error_rate'] - (1/21)) < 0.01
        assert abs(health['success_rate'] - (20/21)) < 0.01
        assert health['total_processed'] == 21

    def test_get_health_status_warning(self):
        """Test health status calculation for warning state."""
        # Error rate between 10% and 20% should be 'warning'
        for i in range(7):
            self.collector.record_processing({'error_type': None})
        for i in range(1):
            self.collector.record_processing({'error_type': 'TestError'})
        
        # 1 error out of 8 = 12.5% error rate
        health = self.collector.get_health_status()
        assert health['status'] == 'warning'
        assert abs(health['error_rate'] - 0.125) < 0.01

    def test_get_health_status_unhealthy(self):
        """Test health status calculation for unhealthy state."""
        # Error rate > 20% should be 'unhealthy'
        for i in range(3):
            self.collector.record_processing({'error_type': None})
        for i in range(2):
            self.collector.record_processing({'error_type': 'TestError'})
        
        # 2 errors out of 5 = 40% error rate
        health = self.collector.get_health_status()
        assert health['status'] == 'unhealthy'
        assert abs(health['error_rate'] - 0.4) < 0.01

    def test_edge_case_no_processing(self):
        """Test metrics and health status with no processing recorded."""
        metrics = self.collector.get_current_metrics()
        health = self.collector.get_health_status()
        
        assert metrics['total_documents_processed'] == 0
        assert health['status'] == 'healthy'  # 0 error rate is healthy
        assert health['error_rate'] == 0.0


class TestMetricsCollectorIntegration:
    """Integration tests for MetricsCollector."""
    
    def test_realistic_processing_scenario(self):
        """Test a realistic document processing scenario."""
        collector = MetricsCollector()
        
        # Simulate processing 50 documents with 90% success rate
        for i in range(45):
            collector.record_processing({
                'error_type': None,
                'processing_time': 1.0 + (i * 0.1)  # Varying processing times
            })
        
        for i in range(5):
            collector.record_processing({
                'error_type': 'ProcessingError',
                'processing_time': 0.5  # Failed processing is usually faster
            })
        
        metrics = collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 50
        assert metrics['successful_processing'] == 45
        assert metrics['failed_processing'] == 5
        assert abs(metrics['success_rate'] - 0.9) < 0.01
        assert abs(metrics['error_rate'] - 0.1) < 0.01
        
        health = collector.get_health_status()
        assert health['status'] == 'healthy'  # 10% error rate is exactly at boundary (not > 0.1)
        
    def test_performance_with_large_dataset(self):
        """Test collector performance with large number of processing records."""
        collector = MetricsCollector()
        
        # Process 1000 records quickly
        start_time = time.time()
        for i in range(1000):
            collector.record_processing({
                'error_type': None if i % 10 != 0 else 'TestError',
                'processing_time': 1.0
            })
        end_time = time.time()
        
        # Should complete quickly
        assert end_time - start_time < 1.0
        
        metrics = collector.get_current_metrics()
        assert metrics['total_documents_processed'] == 1000
        assert metrics['successful_processing'] == 900  # 90% success
        assert metrics['failed_processing'] == 100  # 10% failure