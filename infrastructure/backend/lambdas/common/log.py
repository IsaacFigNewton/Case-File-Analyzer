"""
Logging for the Lambdas.

The functions use Lambda's JSON log format (LoggingConfig in
complete-stack.yaml), which writes each record as one JSON object and adds the
record's ``extra`` fields as top-level keys. log_summary() relies on that, so
a run's summary is a JSON object in CloudWatch that Logs Insights can query
directly, e.g. ``filter event = "parse_run" | fields summary.parsed``.
"""
import logging
import os
from typing import Any, Dict

from .ddb import json_safe


def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO"))
    return logger


_logger = get_logger("casefile_pipeline")


def log_summary(event_name: str, summary: Dict[str, Any], **fields: Any) -> Dict[str, Any]:
    """
    Log a run summary as one JSON record: ``{"message": event_name, "event":
    event_name, "summary": {...}, ...fields}``. Returns the JSON-safe summary.
    """
    safe = json_safe(summary)
    _logger.info(event_name, extra={"event": event_name, "summary": safe, **json_safe(fields)})
    return safe
