"""stage_embedding_model.py: finding the model in fastembed's cache and copying it flat (offline)."""
import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "infrastructure" / "scripts" / "stage_embedding_model.py"
spec = importlib.util.spec_from_file_location("stage_embedding_model", SCRIPT)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


def make_snapshot(cache: Path, names) -> Path:
    snapshot = cache / "models--x" / "snapshots" / "abc123"
    snapshot.mkdir(parents=True)
    for name in names:
        (snapshot / name).write_bytes(name.encode())
    return snapshot


def test_copies_the_model_files_flat(tmp_path):
    snapshot = make_snapshot(tmp_path / "cache", stage.REQUIRED + stage.OPTIONAL + ("README.md",))
    assert stage.find_model_dir(tmp_path / "cache") == snapshot
    files = stage.copy_flat(snapshot, tmp_path / "out")
    assert set(files) == set(stage.REQUIRED + stage.OPTIONAL)  # README.md isn't model data
    assert (tmp_path / "out" / "model.onnx").read_bytes() == b"model.onnx"


def test_optional_files_may_be_missing(tmp_path):
    snapshot = make_snapshot(tmp_path / "cache", stage.REQUIRED)
    assert set(stage.copy_flat(snapshot, tmp_path / "out")) == set(stage.REQUIRED)


def test_missing_required_file_fails(tmp_path):
    snapshot = make_snapshot(tmp_path / "cache", ("model.onnx", "config.json"))
    with pytest.raises(SystemExit, match="tokenizer.json"):
        stage.copy_flat(snapshot, tmp_path / "out")


def test_ambiguous_cache_fails(tmp_path):
    make_snapshot(tmp_path / "cache", ("model.onnx",))
    other = tmp_path / "cache" / "models--y" / "snapshots" / "def"
    other.mkdir(parents=True)
    (other / "model.onnx").write_bytes(b"")
    with pytest.raises(SystemExit, match="expected one model.onnx"):
        stage.find_model_dir(tmp_path / "cache")
