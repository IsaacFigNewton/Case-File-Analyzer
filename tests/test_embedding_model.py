"""
Unit tests for utils.EmbeddingModel (the lazy fastembed wrapper) and for the
lazy imports that keep the AWS Lambda packages small.

fastembed is replaced by a fake module, so these tests never download a
model. The one test that loads the real model is marked slow and skips when
the model cannot be fetched.
"""
import subprocess
import sys
import types

import numpy as np
import pytest

from casefile_parser.utils.EmbeddingModel import EmbeddingModel

DIM = 8


class FakeTextEmbedding:
    """Stands in for fastembed.TextEmbedding: deterministic unit vectors per text."""
    instances = []

    def __init__(self, model_name, **kwargs):
        self.model_name = model_name
        self.kwargs = kwargs
        self.embed_calls = 0
        FakeTextEmbedding.instances.append(self)

    def embed(self, texts, batch_size=256):
        self.embed_calls += 1
        for text in texts:
            rng = np.random.default_rng(abs(hash(text)) % (2 ** 32))
            v = rng.normal(size=DIM).astype(np.float32)
            yield v / np.linalg.norm(v)


@pytest.fixture
def fake_fastembed(monkeypatch):
    FakeTextEmbedding.instances = []
    module = types.ModuleType("fastembed")
    module.TextEmbedding = FakeTextEmbedding
    monkeypatch.setitem(sys.modules, "fastembed", module)
    monkeypatch.delenv("EMBEDDING_MODEL_PATH", raising=False)
    monkeypatch.delenv("FASTEMBED_CACHE_PATH", raising=False)
    return module


class TestEmbeddingModel:
    def test_bare_name_gets_sentence_transformers_namespace(self):
        assert EmbeddingModel("all-MiniLM-L6-v2").model_name == "sentence-transformers/all-MiniLM-L6-v2"

    def test_namespaced_name_is_kept(self):
        assert EmbeddingModel("BAAI/bge-small-en-v1.5").model_name == "BAAI/bge-small-en-v1.5"

    def test_construction_does_not_load(self, fake_fastembed):
        model = EmbeddingModel("all-MiniLM-L6-v2")
        assert not model.is_loaded
        assert FakeTextEmbedding.instances == []
        assert "not loaded" in repr(model)

    def test_single_string_returns_1d(self, fake_fastembed):
        vector = EmbeddingModel("m").encode("burglary")
        assert vector.shape == (DIM,)
        assert vector.dtype == np.float32

    def test_list_returns_2d(self, fake_fastembed):
        vectors = EmbeddingModel("m").encode(["a", "b", "c"], show_progress_bar=False)
        assert vectors.shape == (3, DIM)

    def test_single_matches_list_row(self, fake_fastembed):
        model = EmbeddingModel("m")
        np.testing.assert_allclose(model.encode("x"), model.encode(["x"])[0])

    def test_empty_list_returns_empty_2d(self, fake_fastembed):
        assert EmbeddingModel("m").encode([]).shape == (0, DIM)

    def test_dimension(self, fake_fastembed):
        assert EmbeddingModel("m").dimension == DIM

    def test_model_loaded_once(self, fake_fastembed):
        model = EmbeddingModel("m")
        model.encode("a")
        model.encode(["b", "c"])
        assert len(FakeTextEmbedding.instances) == 1
        assert model.is_loaded

    def test_ignores_sentence_transformer_kwargs(self, fake_fastembed):
        EmbeddingModel("m").encode("a", show_progress_bar=True, convert_to_numpy=True, normalize_embeddings=True)

    def test_env_model_path_and_cache_dir(self, fake_fastembed, monkeypatch):
        monkeypatch.setenv("EMBEDDING_MODEL_PATH", "/tmp/model")
        monkeypatch.setenv("FASTEMBED_CACHE_PATH", "/tmp/cache")
        EmbeddingModel("m").load()
        assert FakeTextEmbedding.instances[0].kwargs == {
            "specific_model_path": "/tmp/model",
            "cache_dir": "/tmp/cache",
        }

    def test_arguments_override_env(self, fake_fastembed, monkeypatch):
        monkeypatch.setenv("EMBEDDING_MODEL_PATH", "/tmp/model")
        EmbeddingModel("m", model_path="/opt/model", cache_dir="/opt/cache", threads=2).load()
        assert FakeTextEmbedding.instances[0].kwargs == {
            "specific_model_path": "/opt/model",
            "cache_dir": "/opt/cache",
            "threads": 2,
        }

    def test_no_location_passes_no_kwargs(self, fake_fastembed):
        EmbeddingModel("m").load()
        assert FakeTextEmbedding.instances[0].kwargs == {}


@pytest.mark.slow
def test_real_model_vectors_are_normalized_384d():
    pytest.importorskip("fastembed")
    model = EmbeddingModel("all-MiniLM-L6-v2")
    try:
        vectors = model.encode(["burglary of a residence", "Handgun"])
    except Exception as exc:  # no network / model unavailable
        pytest.skip(f"embedding model unavailable: {exc}")
    assert vectors.shape == (2, 384)
    np.testing.assert_allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-5)


HEAVY_MODULES = [
    "fastembed", "onnxruntime", "sentence_transformers", "torch", "sklearn", "scipy",
    "langchain_core", "langgraph", "matplotlib", "seaborn", "spacy",
]


def _modules_loaded_by(statement: str) -> list:
    code = (
        "import sys\n"
        f"{statement}\n"
        f"print(','.join(m for m in {HEAVY_MODULES!r} if m in sys.modules))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    return [m for m in out.stdout.strip().splitlines()[-1].split(",") if m] if out.stdout.strip() else []


class TestLazyImports:
    """Each Lambda imports only what it needs; checked in a fresh interpreter."""

    def test_package_import_is_light(self):
        assert _modules_loaded_by("import casefile_parser") == []

    def test_constants_do_not_load_the_embedding_model(self):
        assert _modules_loaded_by("from casefile_parser.config.constants import DEFAULT_EMBEDDING_MODEL") == []

    def test_visualization_data_is_light(self):
        assert _modules_loaded_by("import casefile_parser.vectorization.VisualizationData") == []

    def test_vectorization_package_is_lazy(self):
        assert _modules_loaded_by("import casefile_parser.vectorization") == []

    def test_lazy_package_attributes_resolve(self):
        import casefile_parser
        from casefile_parser.storage.CaseFileManager import CaseFileManager
        from casefile_parser.config.constants import DEFAULT_PREFIXES
        assert casefile_parser.CaseFileManager is CaseFileManager
        assert casefile_parser.DEFAULT_PREFIXES is DEFAULT_PREFIXES
        with pytest.raises(AttributeError):
            casefile_parser.does_not_exist
