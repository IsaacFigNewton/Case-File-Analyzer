"""
Vectorize Lambda, plus the visualize Lambda on its output.

The unit tests swap VectorizationPipeline for a stub that returns the kinds
of values the real pipeline produces (nested Series, tuples, NaN, numpy
scalars). The slow test at the end runs the real pipeline on samples/parsed,
which isn't in git, so it skips where the samples are absent.
"""
import json
import math

import numpy as np
import pandas as pd
import pytest

from common import jobs
from common.ddb import SCHEMA_ID, all_ids, from_ddb, get_item, json_safe, scan_all, to_ddb

from .conftest import SAMPLES_PARSED, FakeContext, api_event


class StubPipeline:
    instances_seen = None

    def __init__(self, normalize, pca_components, verbose):
        assert (normalize, pca_components, verbose) == (True, None, False)
        self.binary_columns = ["is_case_cleared"]

    def fit_transform(self, instances):
        StubPipeline.instances_seen = instances
        rows = []
        for i, _ in enumerate(instances):
            rows.append({
                "crime_against": "Property" if i % 2 == 0 else "Person",
                "victim_person_count": np.float64(0.5 * i),
                "location_city": "Seattle",
                "dates_start_components": (1, 15, 2024),
                "dates_start_linear_t": np.float64(i - 1.0),
                "victim_persons": [pd.Series({"age": 30 + i, "gender": None})],
                "suspect_motives": {"greed": pd.Series({"score": np.int64(1), math.nan: 2.0})},
                "maybe_missing": math.nan,
                "is_case_cleared": np.bool_(i == 0),
            })
        return pd.DataFrame(rows)

    def get_pipeline_summary(self):
        return {"normalize": True, "pca_components": None, "num_features": 9,
                "num_binary_features": 1, "scaler_fitted": True, "scaler_mean": np.zeros(4)}


@pytest.fixture
def stub_pipeline(monkeypatch):
    import casefile_parser.vectorization.VectorizationPipeline as module
    monkeypatch.setattr(module, "VectorizationPipeline", StubPipeline)
    return StubPipeline


@pytest.fixture
def handler(load_handler, aws, monkeypatch):
    module = load_handler("vectorize")
    monkeypatch.setattr(module, "ensure_model", lambda: None)
    return module


def put_parsed(aws, casefile_id, casefile):
    aws.parsed.put_item(Item={"casefile_id": casefile_id, "casefile": to_ddb(casefile)})


def body(response):
    return json.loads(response["body"])


def run_vectorize(handler):
    started = []
    original = jobs.start_async
    jobs.start_async = lambda function_name, run_id: started.append(run_id)
    try:
        response = handler.lambda_handler(api_event("POST", "/vectorize"), FakeContext())
    finally:
        jobs.start_async = original
    assert response["statusCode"] == 202, response
    result = handler.lambda_handler({"action": "run", "run_id": started[0]}, FakeContext())
    return started[0], result


def status(handler):
    return body(handler.lambda_handler(api_event("GET", "/vectorize"), FakeContext()))


class TestVectorize:
    def test_writes_rows_schema_and_summary(self, handler, aws, stub_pipeline):
        for name in ("c-b", "c-a"):
            put_parsed(aws, name, {"crime_against": "Property"})
        aws.parsed.put_item(Item={"casefile_id": "_meta#last_run", "status": "succeeded"})

        run_id, result = run_vectorize(handler)
        assert result == {"run_id": run_id, "status": "succeeded"}
        assert len(stub_pipeline.instances_seen) == 2

        row = from_ddb(get_item(aws.vectorized, "c-a")["features"])  # id order: c-a is row 0
        assert row["crime_against"] == "Property"
        assert row["dates_start_components"] == [1, 15, 2024]
        assert row["victim_persons"] == [{"age": 30, "gender": None}]
        assert row["suspect_motives"] == {"greed": {"score": 1, "nan": 2}}
        assert row["maybe_missing"] is None
        assert row["is_case_cleared"] is True
        assert get_item(aws.vectorized, "c-b")["run_id"] == run_id

        schema = from_ddb(get_item(aws.vectorized, SCHEMA_ID))
        assert schema["run_id"] == run_id
        assert schema["feature_names"][:3] == ["crime_against", "victim_person_count", "location_city"]
        assert schema["binary_columns"] == ["is_case_cleared"]
        assert schema["pipeline_summary"]["num_normalized_features"] == 4
        assert "scaler_mean" not in schema["pipeline_summary"]

        state = status(handler)
        summary = state["summary"]
        assert state["status"] == "succeeded"
        assert summary["n_casefiles"] == 2 and summary["n_features"] == 9
        assert summary["parsed_items"] == 2 and summary["invalid"] == 0 and summary["written"] == 2
        assert summary["missing_values"] == 2  # maybe_missing in both rows
        assert summary["object_columns"] >= 1 and "victim_persons" in summary["object_column_names"]
        assert sum(summary["dtype_counts"].values()) == 9
        assert state["counts"] == {"parsed_total": 2, "vectorized_total": 2}

    def test_invalid_items_are_counted_and_skipped(self, handler, aws, stub_pipeline):
        put_parsed(aws, "good", {"crime_against": "Property"})
        put_parsed(aws, "bad", {"victim_person_count": "many"})
        run_vectorize(handler)
        summary = status(handler)["summary"]
        assert summary["invalid"] == 1 and summary["invalid_items"][0]["casefile_id"] == "bad"
        assert all_ids(aws.vectorized) == {"good"}

    def test_rows_for_deleted_casefiles_are_removed(self, handler, aws, stub_pipeline):
        for name in ("a", "b", "c"):
            put_parsed(aws, name, {})
        run_vectorize(handler)
        aws.parsed.delete_item(Key={"casefile_id": "b"})
        run_vectorize(handler)
        assert all_ids(aws.vectorized) == {"a", "c"}
        assert status(handler)["summary"]["deleted_stale"] == 1

    def test_empty_parsed_table_fails(self, handler, aws, stub_pipeline):
        _, result = run_vectorize(handler)
        assert result["status"] == "failed"
        assert status(handler)["error"] == "no valid parsed case files; run parse first"


class TestVisualize:
    @pytest.fixture
    def visualize(self, load_handler, aws):
        return load_handler("visualize")

    def test_404_before_vectorize(self, visualize, aws):
        response = visualize.lambda_handler(api_event("GET", "/visualize"), FakeContext())
        assert response["statusCode"] == 404
        assert "run vectorize first" in body(response)["message"]

    def test_405_for_other_methods(self, visualize, aws):
        assert visualize.lambda_handler(api_event("POST", "/visualize"), FakeContext())["statusCode"] == 405

    def test_payload_from_vectorized_table(self, visualize, handler, aws, stub_pipeline):
        for name in ("c-1", "c-2", "c-3"):
            put_parsed(aws, name, {})
        run_id, _ = run_vectorize(handler)

        response = visualize.lambda_handler(api_event("GET", "/visualize"), FakeContext())
        assert response["statusCode"] == 200
        payload = json.loads(response["body"])
        assert payload["run_id"] == run_id and payload["vectorized_at"]
        assert payload["n_casefiles"] == 3
        assert payload["crime_against"] == {"Property": 2, "Person": 1}
        assert payload["locations"]["city"] == {"Seattle": 3}
        assert payload["agent_counts"]["victim_person_count"] == [0, 0.5, 1]
        assert [p["casefile_id"] for p in payload["pca"]["points"]] == ["c-1", "c-2", "c-3"]

    def test_internal_error_is_500(self, visualize, aws, monkeypatch):
        def broken():
            raise RuntimeError("scan failed")
        monkeypatch.setattr(visualize, "build_payload", broken)
        assert visualize.lambda_handler(api_event("GET", "/visualize"), FakeContext())["statusCode"] == 500


def _strip_ids(points):
    return sorted(points, key=lambda p: p["casefile_id"])


@pytest.mark.slow
def test_real_pipeline_on_samples_round_trips_through_dynamodb(load_handler, aws, monkeypatch):
    """Parse output (samples/parsed) -> vectorize Lambda -> visualize Lambda == direct notebook path."""
    files = sorted(SAMPLES_PARSED.glob("*.json"))
    if not files:
        pytest.skip("samples/parsed not present")
    pytest.importorskip("fastembed")

    from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed
    from casefile_parser.vectorization.VectorizationPipeline import VectorizationPipeline
    from casefile_parser.vectorization.VisualizationData import build_visualization_payload

    ids = [f.stem for f in files]
    casefiles = [json.loads(f.read_text(encoding="utf-8")) for f in files]
    try:
        direct = VectorizationPipeline(normalize=True, pca_components=None, verbose=False).fit_transform(
            [CaseFileParsed(**c) for c in casefiles])
    except Exception as exc:  # no embedding model available offline
        pytest.skip(f"vectorization pipeline unavailable: {exc}")
    direct.index = ids

    for casefile_id, casefile in zip(ids, casefiles):
        put_parsed(aws, casefile_id, casefile)
    vectorize = load_handler("vectorize")
    monkeypatch.setattr(vectorize, "ensure_model", lambda: None)
    _, result = run_vectorize(vectorize)
    assert result["status"] == "succeeded", status(vectorize)

    stored = {item["casefile_id"]: from_ddb(item["features"]) for item in scan_all(aws.vectorized)}
    assert sorted(stored) == ids
    for casefile_id in ids:
        expected = json_safe(direct.loc[casefile_id].to_dict())
        actual = json_safe(stored[casefile_id])
        assert actual.keys() == expected.keys()
        for column in expected:
            e, a = expected[column], actual[column]
            if isinstance(e, float) and isinstance(a, (int, float)):
                assert a == pytest.approx(e, rel=1e-12, abs=1e-12), column
            else:
                assert a == e, column

    summary = status(vectorize)["summary"]
    assert (summary["n_casefiles"], summary["n_features"]) == direct.shape

    visualize = load_handler("visualize")
    response = visualize.lambda_handler(api_event("GET", "/visualize"), FakeContext())
    assert response["statusCode"] == 200
    payload = json.loads(response["body"])
    expected_payload = build_visualization_payload(direct)
    for key in ("run_id", "vectorized_at"):
        payload.pop(key)
    payload["pca"]["points"] = _strip_ids(payload["pca"]["points"])
    expected_payload["pca"]["points"] = _strip_ids(expected_payload["pca"]["points"])
    assert payload.keys() == expected_payload.keys()
    for key in expected_payload:
        if key != "pca":
            assert payload[key] == expected_payload[key], key
    np.testing.assert_allclose(payload["pca"]["explained_variance_ratio"],
                               expected_payload["pca"]["explained_variance_ratio"], rtol=1e-9)
    for got, want in zip(payload["pca"]["points"], expected_payload["pca"]["points"]):
        assert got["casefile_id"] == want["casefile_id"] and got["crime_against"] == want["crime_against"]
        assert got["pc1"] == pytest.approx(want["pc1"], abs=1e-9)
        assert got["pc2"] == pytest.approx(want["pc2"], abs=1e-9)
