"""
API Gateway HTTP API events (payload format 2.0) and JSON responses.

CORS is configured on the API itself (complete-stack.yaml), so responses
carry no CORS headers and OPTIONS preflights never reach the functions.
"""
import json
from typing import Any, Dict, Optional

from .ddb import json_safe


def is_api_event(event: Any) -> bool:
    """True for an API Gateway request, False for the function's own async invocations."""
    return isinstance(event, dict) and "requestContext" in event


def method(event: Dict[str, Any]) -> Optional[str]:
    """The request's HTTP method, upper case."""
    http = event.get("requestContext", {}).get("http", {})
    value = http.get("method")
    if value is None and isinstance(event.get("routeKey"), str):
        value = event["routeKey"].split(" ", 1)[0]
    return value.upper() if value else None


def json_response(status: int, body: Any) -> Dict[str, Any]:
    """A payload-2.0 response with a JSON body (numpy, Decimal and NaN made JSON-safe)."""
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(json_safe(body), allow_nan=False, separators=(",", ":")),
    }


def method_not_allowed(event: Dict[str, Any]) -> Dict[str, Any]:
    return json_response(405, {"message": f"{method(event)} is not supported on this route"})
