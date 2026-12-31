"""common.embedding_model: copying the model folder from S3 into /tmp once."""
import pytest

from common import embedding_model

from .conftest import CODE_BUCKET

PREFIX = "models/all-MiniLM-L6-v2/"
FILES = {
    "config.json": b"{}",
    "model.onnx": b"onnx-bytes",
    "special_tokens_map.json": b"{}",
    "tokenizer.json": b"{}",
    "tokenizer_config.json": b"{}",
}


@pytest.fixture
def model_env(monkeypatch, tmp_path):
    target = tmp_path / "embedding_model"
    monkeypatch.setenv("EMBEDDING_MODEL_PATH", str(target))
    monkeypatch.setenv("EMBEDDING_MODEL_BUCKET", CODE_BUCKET)
    monkeypatch.setenv("EMBEDDING_MODEL_PREFIX", PREFIX)
    return target


def upload(aws, files=FILES):
    for name, data in files.items():
        aws.s3.put_object(Bucket=CODE_BUCKET, Key=PREFIX + name, Body=data)


def test_not_configured_returns_none(aws):
    assert embedding_model.ensure_model() is None


def test_copies_flat_folder_once(aws, model_env):
    upload(aws)
    assert embedding_model.ensure_model() == model_env
    assert {p.name for p in model_env.iterdir()} == set(FILES) | {".complete"}
    assert (model_env / "model.onnx").read_bytes() == b"onnx-bytes"
    assert not [p for p in model_env.parent.iterdir() if ".partial-" in p.name]

    # a warm container doesn't touch S3 again
    for name in FILES:
        aws.s3.delete_object(Bucket=CODE_BUCKET, Key=PREFIX + name)
    assert embedding_model.ensure_model() == model_env


def test_incomplete_upload_is_an_error(aws, model_env):
    upload(aws, {"config.json": b"{}"})
    with pytest.raises(RuntimeError, match="missing model.onnx, tokenizer.json"):
        embedding_model.ensure_model()
    assert not model_env.exists()


def test_replaces_folder_left_by_an_interrupted_copy(aws, model_env):
    model_env.mkdir()
    (model_env / "model.onnx").write_bytes(b"truncated")
    upload(aws)
    embedding_model.ensure_model()
    assert (model_env / "model.onnx").read_bytes() == b"onnx-bytes"
    assert (model_env / ".complete").exists()


def test_failed_download_leaves_nothing(aws, model_env, monkeypatch):
    upload(aws)

    class FailingS3:
        def __init__(self, real):
            self.real = real

        def get_paginator(self, name):
            return self.real.get_paginator(name)

        def download_file(self, bucket, key, filename):
            raise ConnectionError("network")

    with pytest.raises(ConnectionError):
        embedding_model.ensure_model(s3_client=FailingS3(aws.s3))
    assert not model_env.exists()
    assert list(model_env.parent.iterdir()) == []
