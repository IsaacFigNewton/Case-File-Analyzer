"""Parse Lambda: S3 listing, batching, DynamoDB writes, summaries (JSONParser stubbed)."""
from decimal import Decimal
import json

import pytest

from common import jobs
from common.ddb import LAST_RUN_ID, all_ids, from_ddb, get_item

from .conftest import FakeContext, api_event


class FakeCaseFile:
    def __init__(self, data):
        self.data = data

    def model_dump(self, **kwargs):
        assert kwargs == {"exclude_unset": True, "exclude_defaults": True, "exclude_none": True}
        return self.data


class FakeParser:
    """Returns a case file built from the text; 'FAIL' raises, 'EMPTY' returns nothing."""

    def __init__(self):
        self.texts = []

    def parse(self, text):
        self.texts.append(text)
        if "FAIL" in text:
            raise RuntimeError("ThrottlingException")
        if "EMPTY" in text:
            return None
        return {"case_file": FakeCaseFile({"case_id": text, "score": 0.25, "offense_types": ["Burglary"]})}


@pytest.fixture
def handler(load_handler, aws, monkeypatch):
    module = load_handler("parse")
    parser = FakeParser()
    monkeypatch.setattr(module, "_parser", lambda: parser)
    module.fake_parser = parser
    return module


def body(response):
    return json.loads(response["body"])


def post_and_run(handler, context=None):
    """POST /parse, then deliver the async run event the POST would have sent."""
    started = []
    original = jobs.start_async
    jobs.start_async = lambda function_name, run_id: started.append(run_id)
    try:
        response = handler.lambda_handler(api_event("POST", "/parse"), context or FakeContext())
    finally:
        jobs.start_async = original
    assert response["statusCode"] == 202, response
    run_id = started[0]
    result = handler.lambda_handler({"action": "run", "run_id": run_id}, context or FakeContext())
    return run_id, result


def status(handler):
    return body(handler.lambda_handler(api_event("GET", "/parse"), FakeContext()))


def test_lists_all_pages_of_the_prefix(handler, aws, monkeypatch):
    for i in range(5):
        aws.put_unparsed(f"case-{i}")
    aws.put_unparsed("ignored", ext="pdf")
    aws.s3.put_object(Bucket="test-casefiles", Key="elsewhere/x.txt", Body=b"")

    # two keys per page instead of 1,000, to exercise pagination
    client = handler._storage().s3_client
    real_get_paginator = client.get_paginator
    pages = []

    class SmallPages:
        def __init__(self, paginator):
            self.paginator = paginator

        def paginate(self, **kwargs):
            for page in self.paginator.paginate(PaginationConfig={"PageSize": 2}, **kwargs):
                pages.append(page)
                yield page

    monkeypatch.setattr(client, "get_paginator", lambda name: SmallPages(real_get_paginator(name)))
    unparsed = handler.list_unparsed()
    assert len(pages) == 3
    assert sorted(unparsed) == [f"case-{i}" for i in range(5)]
    assert unparsed["case-0"] == "unparsed/case-0.txt"


def test_run_parses_pending_files_and_records_them(handler, aws):
    for name in ("c-3", "c-1", "c-2"):
        aws.put_unparsed(name, text=f"text of {name}")
    run_id, result = post_and_run(handler)
    assert result == {"run_id": run_id, "status": "succeeded"}

    item = get_item(aws.parsed, "c-1")
    assert item["casefile"] == {"case_id": "text of c-1", "score": Decimal("0.25"), "offense_types": ["Burglary"]}
    assert item["source_key"] == "unparsed/c-1.txt"
    assert item["run_id"] == run_id
    assert item["model_id"] == "global.anthropic.claude-sonnet-5-6"
    assert handler.fake_parser.texts == ["text of c-1", "text of c-2", "text of c-3"]  # id order

    state = status(handler)
    assert state["status"] == "succeeded"
    summary = state["summary"]
    assert {k: summary[k] for k in ("found", "skipped_existing", "pending_before", "attempted",
                                     "parsed", "failed", "pending_after", "stopped_early")} == {
        "found": 3, "skipped_existing": 0, "pending_before": 3, "attempted": 3,
        "parsed": 3, "failed": 0, "pending_after": 0, "stopped_early": False,
    }
    assert summary["success_rate"] == 1
    assert state["counts"] == {"parsed_total": 3, "unparsed_total": 3, "pending": 0}


def test_batch_size_and_skipping_existing(handler, aws, monkeypatch):
    monkeypatch.setenv("PARSE_BATCH_SIZE", "2")
    for i in range(5):
        aws.put_unparsed(f"c-{i}")
    post_and_run(handler)
    assert all_ids(aws.parsed) == {"c-0", "c-1"}

    post_and_run(handler)
    assert all_ids(aws.parsed) == {"c-0", "c-1", "c-2", "c-3"}
    summary = status(handler)["summary"]
    assert summary["skipped_existing"] == 2 and summary["parsed"] == 2 and summary["pending_after"] == 1


def test_failures_are_listed_and_retried_next_run(handler, aws):
    aws.put_unparsed("good", text="fine")
    aws.put_unparsed("bad", text="FAIL please")
    aws.put_unparsed("empty", text="EMPTY")
    _, result = post_and_run(handler)
    assert result["status"] == "succeeded"  # some files parsed
    summary = status(handler)["summary"]
    assert summary["parsed"] == 1 and summary["failed"] == 2
    errors = {f["casefile_id"]: f["error"] for f in summary["failures"]}
    assert errors["bad"] == "RuntimeError: ThrottlingException"
    assert errors["empty"].startswith("ValueError: the parser returned no case file")
    assert all_ids(aws.parsed) == {"good"}
    assert status(handler)["counts"]["pending"] == 2


def test_all_failing_is_a_failed_run(handler, aws):
    aws.put_unparsed("bad", text="FAIL")
    _, result = post_and_run(handler)
    assert result["status"] == "failed"
    state = status(handler)
    assert state["error"] == "all 1 attempted case files failed to parse"
    assert state["summary"]["failed"] == 1


def test_nothing_pending_succeeds_without_parsing(handler, aws):
    _, result = post_and_run(handler)
    assert result["status"] == "succeeded"
    assert status(handler)["summary"]["attempted"] == 0
    assert handler.fake_parser.texts == []


def test_stops_starting_files_near_the_timeout(handler, aws):
    for i in range(3):
        aws.put_unparsed(f"c-{i}")
    _, result = post_and_run(handler, context=FakeContext(remaining_ms=60_000))
    assert result["status"] == "succeeded"
    summary = status(handler)["summary"]
    assert summary["stopped_early"] and summary["attempted"] == 0 and summary["pending_after"] == 3


def test_loads_embedding_model_before_parsing(handler, aws, monkeypatch):
    calls = []
    monkeypatch.setattr(handler, "ensure_model", lambda: calls.append("model"))
    aws.put_unparsed("c-1")
    post_and_run(handler)
    assert calls == ["model"]


def test_meta_item_is_not_a_casefile(handler, aws):
    aws.put_unparsed("c-1")
    post_and_run(handler)
    assert get_item(aws.parsed, LAST_RUN_ID)["status"] == "succeeded"
    assert all_ids(aws.parsed) == {"c-1"}


def test_parser_is_bedrock_only(load_handler, aws):
    pytest.importorskip("langchain_aws")
    module = load_handler("parse")
    parser = module._parser()
    manager = parser.llm_provider_manager
    assert list(manager.providers) == ["bedrock"]
    assert manager.get_available_providers() == ["bedrock"]
    assert manager.current_provider == "bedrock"
    assert manager.get_mapped_model_id("bedrock") == "global.anthropic.claude-sonnet-5-6"
    assert manager.fallback_to_next_provider() is None
