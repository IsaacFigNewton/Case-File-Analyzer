"""
Background runs for the parse and vectorize Lambdas.

An HTTP API waits at most 30 seconds, and a run takes minutes, so each run is
split across two invocations of the same function:

1. ``POST`` claims the run with a conditional write to the table's
   ``_meta#last_run`` item (409 if a run is already queued or running),
   invokes the function again with ``InvocationType=Event`` and
   ``{"action": "run", "run_id": ...}``, and returns 202.
2. The async invocation marks the run ``running``, does the work, and records
   ``succeeded`` or ``failed`` with a summary, which it also logs as JSON.
3. ``GET`` returns the item. A run still ``running`` after the function
   timeout, or still ``queued`` after the async event could have expired, is
   reported as ``timed_out``: the function was killed (timeout, out of memory)
   before it could record anything. A new POST may then replace it.

Every write after the claim is conditional on the run_id, so a run that has
been replaced can't overwrite its successor's status.
"""
import json
import os
import time
import uuid
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any, Callable, Dict, Optional, Tuple

import boto3
from botocore.exceptions import ClientError

from . import api
from .ddb import KEY, LAST_RUN_ID, from_ddb, get_item, to_ddb
from .log import get_logger, log_summary

QUEUED = "queued"
RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"
TIMED_OUT = "timed_out"
NEVER_RUN = "never_run"
FINAL_STATUSES = (SUCCEEDED, FAILED, TIMED_OUT)

MAX_ERROR_CHARS = 1000

logger = get_logger(__name__)


class RunFailed(Exception):
    """Raised by a run function that finished but failed, to keep its partial summary."""

    def __init__(self, message: str, summary: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.summary = summary or {}


def run_timeout_seconds() -> int:
    """The function timeout (Timeout in complete-stack.yaml)."""
    return int(os.environ.get("RUN_TIMEOUT_SECONDS", "900"))


def queue_timeout_seconds() -> int:
    """How long an async event can wait (MaximumEventAgeInSeconds in complete-stack.yaml)."""
    return int(os.environ.get("RUN_QUEUE_TIMEOUT_SECONDS", "3600"))


def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def new_run_id(now: float) -> str:
    return f"{datetime.fromtimestamp(now, timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:8]}"


def _truncate_error(error: Optional[str]) -> Optional[str]:
    if error is None:
        return None
    return error if len(error) <= MAX_ERROR_CHARS else error[:MAX_ERROR_CHARS] + "..."


# ----------------------------------------------------------------------------
# the _meta#last_run item
# ----------------------------------------------------------------------------

def claim_run(table: Any, now: Optional[float] = None) -> Tuple[bool, Dict[str, Any]]:
    """
    Start a new run unless one is queued or running.

    Returns (True, new item) if claimed, else (False, the current item).
    """
    now = time.time() if now is None else now
    item = {
        KEY: LAST_RUN_ID,
        "run_id": new_run_id(now),
        "status": QUEUED,
        "queued_at": _iso(now),
        "queued_epoch": int(now),
    }
    try:
        table.put_item(
            Item=item,
            ConditionExpression=(
                "attribute_not_exists(#k)"
                " OR #s = :succeeded OR #s = :failed"
                " OR (#s = :running AND #started < :running_cutoff)"
                " OR (#s = :queued AND #queued < :queued_cutoff)"
            ),
            ExpressionAttributeNames={
                "#k": KEY, "#s": "status", "#started": "started_epoch", "#queued": "queued_epoch",
            },
            ExpressionAttributeValues={
                ":succeeded": SUCCEEDED,
                ":failed": FAILED,
                ":running": RUNNING,
                ":queued": QUEUED,
                ":running_cutoff": int(now - run_timeout_seconds()),
                ":queued_cutoff": int(now - queue_timeout_seconds() - run_timeout_seconds()),
            },
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") != "ConditionalCheckFailedException":
            raise
        return False, get_item(table, LAST_RUN_ID) or {}
    return True, item


def _conditional_update(table: Any, run_id: str, updates: Dict[str, Any],
                        require_status: Optional[str] = None) -> bool:
    names = {"#k": KEY, "#run": "run_id"}
    values: Dict[str, Any] = {":run": run_id}
    assignments = []
    for i, (name, value) in enumerate(updates.items()):
        names[f"#u{i}"] = name
        values[f":u{i}"] = value
        assignments.append(f"#u{i} = :u{i}")
    condition = "attribute_exists(#k) AND #run = :run"
    if require_status is not None:
        names["#s"] = "status"
        values[":required"] = require_status
        condition += " AND #s = :required"
    try:
        table.update_item(
            Key={KEY: LAST_RUN_ID},
            UpdateExpression="SET " + ", ".join(assignments),
            ConditionExpression=condition,
            ExpressionAttributeNames=names,
            ExpressionAttributeValues=values,
        )
    except ClientError as error:
        if error.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            return False
        raise
    return True


def mark_running(table: Any, run_id: str, now: Optional[float] = None) -> bool:
    """queued -> running. False if the run was replaced or already started (duplicate delivery)."""
    now = time.time() if now is None else now
    return _conditional_update(
        table, run_id,
        {"status": RUNNING, "started_at": _iso(now), "started_epoch": int(now)},
        require_status=QUEUED,
    )


def finish_run(table: Any, run_id: str, status: str, summary: Dict[str, Any],
               error: Optional[str] = None, now: Optional[float] = None) -> bool:
    """Record the outcome. False if the run was replaced in the meantime."""
    now = time.time() if now is None else now
    return _conditional_update(table, run_id, {
        "status": status,
        "finished_at": _iso(now),
        "summary": to_ddb(summary),
        "error": _truncate_error(error),
    })


def read_status(table: Any, now: Optional[float] = None) -> Dict[str, Any]:
    """The last run's public status, with crashed runs reported as timed_out."""
    now = time.time() if now is None else now
    item = get_item(table, LAST_RUN_ID)
    if item is None:
        return {"run_id": None, "status": NEVER_RUN, "queued_at": None, "started_at": None,
                "finished_at": None, "summary": None, "error": None}
    item = from_ddb(item)
    status = item.get("status")
    error = item.get("error")
    if status == RUNNING and now - item.get("started_epoch", now) > run_timeout_seconds():
        status = TIMED_OUT
        error = error or f"still running after the {run_timeout_seconds()} s function timeout"
    elif status == QUEUED and now - item.get("queued_epoch", now) > queue_timeout_seconds() + run_timeout_seconds():
        status = TIMED_OUT
        error = error or "the background run never started"
    return {
        "run_id": item.get("run_id"),
        "status": status,
        "queued_at": item.get("queued_at"),
        "started_at": item.get("started_at"),
        "finished_at": item.get("finished_at"),
        "summary": item.get("summary"),
        "error": error,
    }


# ----------------------------------------------------------------------------
# invocation
# ----------------------------------------------------------------------------

@lru_cache(maxsize=None)
def _lambda_client() -> Any:
    return boto3.client("lambda")


def start_async(function_name: str, run_id: str) -> None:
    """Invoke this function again in the background for the run."""
    _lambda_client().invoke(
        FunctionName=function_name,
        InvocationType="Event",
        Payload=json.dumps({"action": "run", "run_id": run_id}).encode("utf-8"),
    )


RunFunction = Callable[[str, Any], Dict[str, Any]]
CountsFunction = Callable[[], Dict[str, Any]]


def execute(name: str, table: Any, run_id: str, run: RunFunction, context: Any) -> Dict[str, Any]:
    """The async half: mark running, call run(run_id, context), record and log the outcome."""
    if not mark_running(table, run_id):
        logger.warning("%s run %s is no longer queued; skipping", name, run_id)
        return {"run_id": run_id, "status": "skipped"}

    started = time.monotonic()
    error: Optional[str] = None
    try:
        summary = run(run_id, context)
        status = SUCCEEDED
    except RunFailed as failure:
        summary, status, error = failure.summary, FAILED, str(failure)
    except Exception as failure:  # record any crash the function survives
        logger.exception("%s run %s failed", name, run_id)
        summary, status, error = {}, FAILED, f"{type(failure).__name__}: {failure}"

    summary = {**summary, "duration_seconds": round(time.monotonic() - started, 1)}
    if not finish_run(table, run_id, status, summary, error):
        logger.warning("%s run %s was replaced before it finished; status not recorded", name, run_id)
    log_summary(f"{name}_run", summary, run_id=run_id, status=status, error=_truncate_error(error))
    return {"run_id": run_id, "status": status}


def _post(name: str, table: Any, context: Any) -> Dict[str, Any]:
    claimed, item = claim_run(table)
    if not claimed:
        return api.json_response(409, {
            "message": f"a {name} run is already in progress",
            "run_id": item.get("run_id"),
            "status": item.get("status"),
        })
    run_id = item["run_id"]
    try:
        start_async(context.function_name, run_id)
    except Exception as failure:
        logger.exception("could not start %s run %s", name, run_id)
        finish_run(table, run_id, FAILED, {}, error=f"could not start the background run: {failure}")
        return api.json_response(500, {"message": "could not start the background run", "run_id": run_id})
    return api.json_response(202, {"run_id": run_id, "status": QUEUED})


def _get(name: str, table: Any, counts: CountsFunction) -> Dict[str, Any]:
    status = read_status(table)
    try:
        status["counts"] = counts()
    except Exception:
        logger.exception("could not count %s items", name)
        status["counts"] = None
    return api.json_response(200, status)


def dispatch(event: Any, context: Any, *, name: str, table: Any,
             run: RunFunction, counts: CountsFunction) -> Dict[str, Any]:
    """
    Route an invocation: POST starts a run, GET reports status,
    ``{"action": "run"}`` is the background run itself.
    """
    if api.is_api_event(event):
        try:
            http_method = api.method(event)
            if http_method == "POST":
                return _post(name, table, context)
            if http_method == "GET":
                return _get(name, table, counts)
            return api.method_not_allowed(event)
        except Exception:
            logger.exception("%s request failed", name)
            return api.json_response(500, {"message": "internal error; see the function's logs"})

    if isinstance(event, dict) and event.get("action") == "run" and event.get("run_id"):
        return execute(name, table, event["run_id"], run, context)

    keys = sorted(event) if isinstance(event, dict) else type(event).__name__
    raise ValueError(f"unrecognized {name} event: {keys}")
