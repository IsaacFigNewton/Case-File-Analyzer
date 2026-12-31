"""
Fixtures for the Lambda handler tests (infrastructure/backend/lambdas).

AWS is mocked with moto: the fixtures set fake credentials and point the AWS
config files at nothing, so no test can reach a real account. The three
handlers are all named handler.py, so each test loads them fresh under unique
module names (which also resets their cached clients).
"""
import importlib.util
from pathlib import Path
import sys

import boto3
import pytest

moto = pytest.importorskip("moto")
from moto import mock_aws  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
LAMBDAS_DIR = REPO_ROOT / "infrastructure" / "backend" / "lambdas"
SAMPLES_PARSED = REPO_ROOT / "samples" / "parsed"

if str(LAMBDAS_DIR) not in sys.path:
    sys.path.insert(0, str(LAMBDAS_DIR))

REGION = "us-east-2"
PARSED_TABLE = "test-parsed"
VECTORIZED_TABLE = "test-vectorized"
CASEFILE_BUCKET = "test-casefiles"
CODE_BUCKET = "test-artifacts"


@pytest.fixture(autouse=True)
def aws_env(monkeypatch, tmp_path):
    for name in ("AWS_PROFILE", "AWS_DEFAULT_PROFILE", "AWS_SESSION_TOKEN", "AWS_SECURITY_TOKEN",
                 "EMBEDDING_MODEL_PATH", "EMBEDDING_MODEL_BUCKET", "EMBEDDING_MODEL_PREFIX",
                 "RUN_TIMEOUT_SECONDS", "RUN_QUEUE_TIMEOUT_SECONDS", "PARSE_TIME_RESERVE_SECONDS"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "no-aws-config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "no-aws-credentials"))
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", REGION)
    monkeypatch.setenv("AWS_REGION", REGION)
    monkeypatch.setenv("PARSED_TABLE_NAME", PARSED_TABLE)
    monkeypatch.setenv("VECTORIZED_TABLE_NAME", VECTORIZED_TABLE)
    monkeypatch.setenv("CASEFILE_BUCKET_NAME", CASEFILE_BUCKET)
    monkeypatch.setenv("UNPARSED_PREFIX", "unparsed/")
    monkeypatch.setenv("UNPARSED_FILE_EXT", "txt")
    monkeypatch.setenv("PARSE_BATCH_SIZE", "10")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "global.anthropic.claude-sonnet-5-6")


def _create_table(dynamodb, name):
    return dynamodb.create_table(
        TableName=name,
        KeySchema=[{"AttributeName": "casefile_id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "casefile_id", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )


class Aws:
    """Handles on the mocked resources."""

    def __init__(self):
        self.dynamodb = boto3.resource("dynamodb", region_name=REGION)
        self.s3 = boto3.client("s3", region_name=REGION)
        self.parsed = _create_table(self.dynamodb, PARSED_TABLE)
        self.vectorized = _create_table(self.dynamodb, VECTORIZED_TABLE)
        for bucket in (CASEFILE_BUCKET, CODE_BUCKET):
            self.s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})

    def put_unparsed(self, casefile_id, text="Report text.", prefix="unparsed/", ext="txt"):
        key = f"{prefix}{casefile_id}.{ext}"
        self.s3.put_object(Bucket=CASEFILE_BUCKET, Key=key, Body=text.encode("utf-8"))
        return key


@pytest.fixture
def aws():
    with mock_aws():
        yield Aws()


class FakeContext:
    def __init__(self, function_name="case-file-analyzer-test", remaining_ms=900_000):
        self.function_name = function_name
        self.remaining_ms = remaining_ms

    def get_remaining_time_in_millis(self):
        return self.remaining_ms


@pytest.fixture
def context():
    return FakeContext()


def api_event(method, path):
    return {
        "version": "2.0",
        "routeKey": f"{method} {path}",
        "rawPath": path,
        "requestContext": {"http": {"method": method, "path": path}},
    }


@pytest.fixture
def started_runs(monkeypatch):
    """Replaces the async self-invoke; records (function_name, run_id)."""
    from common import jobs

    calls = []
    monkeypatch.setattr(jobs, "start_async", lambda function_name, run_id: calls.append((function_name, run_id)))
    return calls


def _load_handler(function):
    path = LAMBDAS_DIR / function / "handler.py"
    spec = importlib.util.spec_from_file_location(f"{function}_handler_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def load_handler():
    return _load_handler
