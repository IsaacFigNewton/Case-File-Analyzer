#!/usr/bin/env python3
"""
MetricsCollector - Simplified metrics collection.

Reduced from 492 lines to ~60 lines by removing advanced monitoring,
provider performance tracking, and statistical analysis features.
Maintains essential success/failure counting and basic processing metrics.
"""

from typing import Dict, List, Any, Optional
import time
import logging


class MetricsCollector:
    """
    Simplified metrics collection focused on core functionality.
    
    Maintains essential processing counts and success rates while removing
    enterprise-level monitoring overhead that provided minimal value.
    """
    
    def __init__(self, max_quality_samples: int = 100, 
                 logger: Optional[logging.Logger] = None):
        """
        Initialize simplified MetricsCollector.
        
        Args:
            max_quality_samples: Keep for compatibility (not used)
            logger: Optional logger instance
        """
        self.logger = logger or logging.getLogger(__name__)
        self._initialize_metrics()
    
    def _initialize_metrics(self) -> None:
        """Initialize basic metrics collection."""
        self.metrics = {
            # Essential counters
            'total_documents_processed': 0,
            'successful_processing': 0,
            'failed_processing': 0,
            
            # Basic success rates
            'success_rate': 0.0,
            'error_rate': 0.0,
            
            # Basic timing
            'total_processing_time': 0.0,
            'avg_processing_time': 0.0
        }
    
    def record_processing(self, result: Dict[str, Any]) -> None:
        """
        Record processing result and update basic metrics.
        
        Args:
            result: Dictionary containing processing result information
        """
        self.metrics['total_documents_processed'] += 1
        
        # Track success/failure
        is_successful = result.get('error_type') is None
        if is_successful:
            self.metrics['successful_processing'] += 1
        else:
            self.metrics['failed_processing'] += 1
        
        # Update rates
        total = self.metrics['total_documents_processed']
        self.metrics['success_rate'] = self.metrics['successful_processing'] / total
        self.metrics['error_rate'] = self.metrics['failed_processing'] / total
        
        # Update timing with error handling
        processing_time = result.get('processing_time', 0.0)
        try:
            processing_time = float(processing_time)
        except (ValueError, TypeError):
            processing_time = 0.0
        
        self.metrics['total_processing_time'] += processing_time
        self.metrics['avg_processing_time'] = self.metrics['total_processing_time'] / total
    
    def get_current_metrics(self) -> Dict[str, Any]:
        """Get current metrics snapshot."""
        return self.metrics.copy()
    
    def get_health_status(self) -> Dict[str, Any]:
        """Get simplified health status."""
        error_rate = self.metrics.get('error_rate', 0.0)
        
        if error_rate > 0.2:
            status = 'unhealthy'
        elif error_rate > 0.1:
            status = 'warning'
        else:
            status = 'healthy'
        
        return {
            'status': status,
            'error_rate': error_rate,
            'success_rate': self.metrics.get('success_rate', 0.0),
            'total_processed': self.metrics.get('total_documents_processed', 0)
        }