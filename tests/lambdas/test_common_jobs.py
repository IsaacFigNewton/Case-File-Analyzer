"""common.jobs: claiming runs, status transitions, timed_out detection, dispatch."""
import json
import logging

import pytest

from common import jobs
from common.ddb import LAST_RUN_ID, get_item

from .conftest import FakeContext, api_event

T0 = 1_800_000_000  # a fixed "now"


def body(response):
    return json.loads(response["body"])


class TestClaim:
    def test_first_claim_queues(self, aws):
        claimed, item = jobs.claim_run(aws.parsed, now=T0)
        assert claimed
        stored = get_item(aws.parsed, LAST_RUN_ID)
        assert stored["status"] == "queued" and stored["run_id"] == item["run_id"]
        assert stored["queued_at"] == "2027-01-15T08:00:00Z"

    @pytest.mark.parametrize("status", ["queued", "running"])
    def test_active_run_blocks_a_second_claim(self, aws, status):
        _, first = jobs.claim_run(aws.parsed, now=T0)
        if status == "running":
            assert jobs.mark_running(aws.parsed, first["run_id"], now=T0 + 1)
        claimed, current = jobs.claim_run(aws.parsed, now=T0 + 60)
        assert not claimed
        assert current["run_id"] == first["run_id"] and current["status"] == status

    @pytest.mark.parametrize("status", ["succeeded", "failed"])
    def test_finished_run_can_be_replaced(self, aws, status):
        _, first = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, first["run_id"], now=T0)
        jobs.finish_run(aws.parsed, first["run_id"], status, {"n": 1}, now=T0 + 5)
        claimed, second = jobs.claim_run(aws.parsed, now=T0 + 10)
        assert claimed and second["run_id"] != first["run_id"]

    def test_crashed_running_run_can_be_replaced_after_the_timeout(self, aws):
        _, first = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, first["run_id"], now=T0)
        assert not jobs.claim_run(aws.parsed, now=T0 + 899)[0]
        assert jobs.claim_run(aws.parsed, now=T0 + 901)[0]

    def test_never_started_run_can_be_replaced_after_event_expiry(self, aws):
        jobs.claim_run(aws.parsed, now=T0)
        assert not jobs.claim_run(aws.parsed, now=T0 + 3600 + 899)[0]
        assert jobs.claim_run(aws.parsed, now=T0 + 3600 + 901)[0]


class TestTransitions:
    def test_mark_running_only_once(self, aws):
        _, item = jobs.claim_run(aws.parsed, now=T0)
        assert jobs.mark_running(aws.parsed, item["run_id"], now=T0)
        assert not jobs.mark_running(aws.parsed, item["run_id"], now=T0)  # duplicate delivery

    def test_mark_running_rejects_other_run_id(self, aws):
        jobs.claim_run(aws.parsed, now=T0)
        assert not jobs.mark_running(aws.parsed, "someone-else", now=T0)

    def test_replaced_run_cannot_overwrite_its_successor(self, aws):
        _, old = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, old["run_id"], now=T0)
        _, new = jobs.claim_run(aws.parsed, now=T0 + 1000)  # old one timed out
        assert not jobs.finish_run(aws.parsed, old["run_id"], "succeeded", {}, now=T0 + 1001)
        stored = get_item(aws.parsed, LAST_RUN_ID)
        assert stored["run_id"] == new["run_id"] and stored["status"] == "queued"

    def test_long_errors_are_truncated(self, aws):
        _, item = jobs.claim_run(aws.parsed, now=T0)
        jobs.finish_run(aws.parsed, item["run_id"], "failed", {}, error="x" * 5000, now=T0)
        assert len(get_item(aws.parsed, LAST_RUN_ID)["error"]) == jobs.MAX_ERROR_CHARS + 3


class TestReadStatus:
    def test_never_run(self, aws):
        status = jobs.read_status(aws.parsed, now=T0)
        assert status["status"] == "never_run" and status["run_id"] is None

    def test_finished_run(self, aws):
        _, item = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, item["run_id"], now=T0 + 1)
        jobs.finish_run(aws.parsed, item["run_id"], "succeeded", {"parsed": 3, "rate": 0.5}, now=T0 + 2)
        status = jobs.read_status(aws.parsed, now=T0 + 3)
        assert status == {
            "run_id": item["run_id"], "status": "succeeded",
            "queued_at": "2027-01-15T08:00:00Z", "started_at": "2027-01-15T08:00:01Z",
            "finished_at": "2027-01-15T08:00:02Z", "summary": {"parsed": 3, "rate": 0.5}, "error": None,
        }
        assert "started_epoch" not in status

    def test_running_past_timeout_is_timed_out(self, aws):
        _, item = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, item["run_id"], now=T0)
        assert jobs.read_status(aws.parsed, now=T0 + 900)["status"] == "running"
        status = jobs.read_status(aws.parsed, now=T0 + 901)
        assert status["status"] == "timed_out" and "900 s" in status["error"]

    def test_queued_past_event_expiry_is_timed_out(self, aws):
        jobs.claim_run(aws.parsed, now=T0)
        assert jobs.read_status(aws.parsed, now=T0 + 4500)["status"] == "queued"
        assert jobs.read_status(aws.parsed, now=T0 + 4501)["status"] == "timed_out"

    def test_timeout_is_configurable(self, aws, monkeypatch):
        monkeypatch.setenv("RUN_TIMEOUT_SECONDS", "60")
        _, item = jobs.claim_run(aws.parsed, now=T0)
        jobs.mark_running(aws.parsed, item["run_id"], now=T0)
        assert jobs.read_status(aws.parsed, now=T0 + 61)["status"] == "timed_out"


class TestDispatch:
    def dispatch(self, aws, event, run=None, counts=None, context=None):
        return jobs.dispatch(
            event, context or FakeContext(function_name="stack-parse"),
            name="parse", table=aws.parsed,
            run=run or (lambda run_id, ctx: {"parsed": 1}),
            counts=counts or (lambda: {"parsed_total": 0}),
        )

    def test_post_queues_and_invokes_itself(self, aws, started_runs):
        response = self.dispatch(aws, api_event("POST", "/parse"))
        assert response["statusCode"] == 202
        payload = body(response)
        assert payload["status"] == "queued"
        assert started_runs == [("stack-parse", payload["run_id"])]

    def test_second_post_is_409(self, aws, started_runs):
        first = body(self.dispatch(aws, api_event("POST", "/parse")))
        response = self.dispatch(aws, api_event("POST", "/parse"))
        assert response["statusCode"] == 409
        assert body(response)["run_id"] == first["run_id"] and body(response)["status"] == "queued"
        assert len(started_runs) == 1

    def test_failed_self_invoke_marks_run_failed(self, aws, monkeypatch):
        def broken(function_name, run_id):
            raise RuntimeError("AccessDenied")
        monkeypatch.setattr(jobs, "start_async", broken)
        response = self.dispatch(aws, api_event("POST", "/parse"))
        assert response["statusCode"] == 500
        status = jobs.read_status(aws.parsed)
        assert status["status"] == "failed" and "AccessDenied" in status["error"]
        # and the failed run doesn't block the next POST
        monkeypatch.setattr(jobs, "start_async", lambda f, r: None)
        assert self.dispatch(aws, api_event("POST", "/parse"))["statusCode"] == 202

    def test_background_run_records_summary(self, aws, started_runs, caplog):
        run_id = body(self.dispatch(aws, api_event("POST", "/parse")))["run_id"]
        with caplog.at_level(logging.INFO):
            result = self.dispatch(aws, {"action": "run", "run_id": run_id},
                                   run=lambda rid, ctx: {"parsed": 4, "run_seen": rid})
        assert result == {"run_id": run_id, "status": "succeeded"}
        status = body(self.dispatch(aws, api_event("GET", "/parse"), counts=lambda: {"parsed_total": 4}))
        assert status["status"] == "succeeded"
        assert status["summary"]["parsed"] == 4 and status["summary"]["run_seen"] == run_id
        assert "duration_seconds" in status["summary"]
        assert status["counts"] == {"parsed_total": 4}
        record = next(r for r in caplog.records if getattr(r, "event", None) == "parse_run")
        assert record.summary["parsed"] == 4 and record.status == "succeeded" and record.run_id == run_id
        json.dumps(record.summary)  # JSON-ready for Lambda's JSON log format

    def test_run_failed_keeps_partial_summary(self, aws, started_runs):
        run_id = body(self.dispatch(aws, api_event("POST", "/parse")))["run_id"]

        def run(rid, ctx):
            raise jobs.RunFailed("all 2 failed", {"attempted": 2, "parsed": 0})

        assert self.dispatch(aws, {"action": "run", "run_id": run_id}, run=run)["status"] == "failed"
        status = jobs.read_status(aws.parsed)
        assert status["error"] == "all 2 failed" and status["summary"]["attempted"] == 2

    def test_crash_is_recorded(self, aws, started_runs):
        run_id = body(self.dispatch(aws, api_event("POST", "/parse")))["run_id"]

        def run(rid, ctx):
            raise KeyError("boom")

        assert self.dispatch(aws, {"action": "run", "run_id": run_id}, run=run)["status"] == "failed"
        assert jobs.read_status(aws.parsed)["error"] == "KeyError: 'boom'"

    def test_duplicate_delivery_is_skipped(self, aws, started_runs):
        run_id = body(self.dispatch(aws, api_event("POST", "/parse")))["run_id"]
        calls = []
        run = lambda rid, ctx: calls.append(rid) or {}
        self.dispatch(aws, {"action": "run", "run_id": run_id}, run=run)
        assert self.dispatch(aws, {"action": "run", "run_id": run_id}, run=run)["status"] == "skipped"
        assert calls == [run_id]

    def test_counts_failure_still_returns_status(self, aws):
        def counts():
            raise RuntimeError("no list permission")
        response = self.dispatch(aws, api_event("GET", "/parse"), counts=counts)
        assert response["statusCode"] == 200 and body(response)["counts"] is None

    def test_other_methods_and_events(self, aws):
        assert self.dispatch(aws, api_event("DELETE", "/parse"))["statusCode"] == 405
        with pytest.raises(ValueError, match="unrecognized parse event"):
            self.dispatch(aws, {"hello": "world"})
