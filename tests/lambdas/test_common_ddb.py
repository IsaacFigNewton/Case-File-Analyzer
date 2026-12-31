"""common.ddb: value conversion for DynamoDB, scans that skip _meta# items."""
from datetime import date, datetime, timezone
from decimal import Decimal
import json
import math

import numpy as np
import pandas as pd
import pytest

from common import ddb
from common.api import json_response


class TestToDdb:
    def test_floats_become_exact_decimals(self):
        for value in (0.1, 1 / 3, -2.5e-7, 123456.789, 1e20):
            converted = ddb.to_ddb(value)
            assert isinstance(converted, Decimal)
            assert float(converted) == value

    @pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, np.float64("nan"), pd.NA, None])
    def test_missing_and_infinite_become_none(self, value):
        assert ddb.to_ddb(value) is None

    def test_out_of_range_numbers(self):
        assert ddb.to_ddb(1e-200) == Decimal(0)
        assert ddb.to_ddb(1e200) is None
        assert ddb.to_ddb(Decimal("1e-200")) == Decimal(0)
        assert ddb.to_ddb(Decimal("0.0")) == Decimal(0)
        assert ddb.to_ddb(Decimal("1." + "1" * 45)) == Decimal(repr(float(Decimal("1." + "1" * 45))))

    def test_numpy_scalars_and_bools(self):
        assert ddb.to_ddb(np.int64(3)) == 3 and type(ddb.to_ddb(np.int64(3))) is int
        assert ddb.to_ddb(np.float32(0.5)) == Decimal("0.5")
        assert ddb.to_ddb(np.bool_(True)) is True
        assert ddb.to_ddb(False) is False  # bool, not 0

    def test_containers(self):
        value = {
            "tuple": (1, 2.5),
            "array": np.array([1.0, np.nan]),
            "set": {"b", "a"},
            "series": pd.Series({"x": np.int64(1), math.nan: 2.0}),
            "": "empty key",
            "date": date(2024, 1, 2),
            "when": datetime(2024, 1, 2, 3, 4, tzinfo=timezone.utc),
        }
        assert ddb.to_ddb(value) == {
            "tuple": [1, Decimal("2.5")],
            "array": [Decimal("1.0"), None],
            "set": ["a", "b"],
            "series": {"x": 1, "nan": Decimal("2.0")},
            ddb.EMPTY_KEY: "empty key",
            "date": "2024-01-02",
            "when": "2024-01-02T03:04:00+00:00",
        }

    def test_round_trip(self):
        value = {"a": [1, 2.5, None, True, "s", {"b": (0.1, 3)}]}
        assert ddb.from_ddb(ddb.to_ddb(value)) == {"a": [1, 2.5, None, True, "s", {"b": [0.1, 3]}]}


class TestJsonSafe:
    def test_response_body_is_strict_json(self):
        body = {"n": np.int64(2), "x": Decimal("1.5"), "i": Decimal("4"), "bad": math.nan,
                "arr": np.array([1, 2]), "s": pd.Series({"k": 1.0})}
        response = json_response(200, body)
        assert response["statusCode"] == 200
        assert response["headers"]["Content-Type"] == "application/json"
        assert json.loads(response["body"]) == {"n": 2, "x": 1.5, "i": 4, "bad": None, "arr": [1, 2], "s": {"k": 1.0}}


class FakeTable:
    """Serves scan pages in order, like DynamoDB's LastEvaluatedKey pagination."""

    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def scan(self, **kwargs):
        self.calls.append(kwargs)
        index = kwargs.get("ExclusiveStartKey", {}).get("page", 0)
        page = dict(self.pages[index])
        if index + 1 < len(self.pages):
            page["LastEvaluatedKey"] = {"page": index + 1}
        return page


class TestScans:
    def test_scan_all_follows_pages_and_skips_meta(self):
        table = FakeTable([
            {"Items": [{"casefile_id": "a"}, {"casefile_id": "_meta#last_run"}]},
            {"Items": [{"casefile_id": "b"}]},
            {"Items": [{"casefile_id": "_meta#schema"}, {"casefile_id": "c"}]},
        ])
        assert [item["casefile_id"] for item in ddb.scan_all(table)] == ["a", "b", "c"]
        assert len(table.calls) == 3
        assert "ExclusiveStartKey" not in table.calls[0]

    def test_projection_uses_placeholders(self):
        table = FakeTable([{"Items": []}])
        list(ddb.scan_all(table, attributes=["casefile", "status"]))
        call = table.calls[0]
        assert call["ProjectionExpression"] == "#a0, #a1, #a2"
        assert call["ExpressionAttributeNames"] == {"#a0": "casefile_id", "#a1": "casefile", "#a2": "status"}

    def test_against_dynamodb(self, aws):
        aws.parsed.put_item(Item={"casefile_id": "_meta#last_run", "status": "succeeded"})
        for i in range(3):
            aws.parsed.put_item(Item={"casefile_id": f"case-{i}", "casefile": {"x": Decimal(i)}})
        assert ddb.all_ids(aws.parsed) == {"case-0", "case-1", "case-2"}
        assert ddb.count_items(aws.parsed) == 3
        assert ddb.delete_ids(aws.parsed, ["case-0", "case-1"]) == 2
        assert ddb.all_ids(aws.parsed) == {"case-2"}
        assert ddb.get_item(aws.parsed, "_meta#last_run")["status"] == "succeeded"
