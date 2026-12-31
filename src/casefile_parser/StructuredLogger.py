#!/usr/bin/env python3
"""
StructuredLogger: a thin wrapper around a standard logging.Logger.

Provides info/warning/error helpers plus a few structured messages used by
the parsers: parse results (node and relationship counts, timing),
processing errors with optional tracebacks, and metrics summaries.
"""
import logging
from typing import Dict, List, Any, Optional


class StructuredLogger:
    """
    Simplified logging operations focused on core functionality.
    
    Maintains essential logging while removing excessive formatting, 
    detailed analysis, and verbose output that added minimal value.
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize StructuredLogger with optional logger instance."""
        self.logger = logger or logging.getLogger(__name__)
    
    def log_info(self, message: str) -> None:
        """Log info message."""
        self.logger.info(message)
    
    def log_warning(self, message: str) -> None:
        """Log warning message."""
        self.logger.warning(message)
    
    def log_error(self, message: str) -> None:
        """Log error message."""
        self.logger.error(message)
    
    def log_parsing_result(self, path: str, nodes: List[Any], 
                          relationships: List[Any], 
                          processing_time: float = 0.0) -> None:
        """Log basic parsing results."""
        self.logger.info(f"Parsing completed via {path}: {len(nodes)} nodes, {len(relationships)} relationships")
        if processing_time > 0:
            self.logger.info(f"Processing time: {processing_time:.3f}s")
    
    def log_processing_error(self, error: Exception, context: str, 
                           traceback_info: Optional[str] = None) -> None:
        """Log processing errors."""
        self.logger.error(f"Processing error in {context}: {error}")
        if traceback_info:
            self.logger.error(f"Traceback: {traceback_info}")
    
    def log_metrics(self, metrics: Dict[str, Any]) -> None:
        """Log basic metrics summary."""
        self.logger.info(f"Metrics: {metrics}")