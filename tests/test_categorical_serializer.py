"""
Unit tests for CategoricalSerializer and MultiCategoricalSerializer with a
fake embedding model: lazy taxonomy embedding, nearest-label lookup, missing
labels, filters, and agreement with scikit-learn's cosine similarity.
"""
import numpy as np
import pandas as pd
import pytest

from casefile_parser.parsing_schemas.serializers.CategoricalSerializer import CategoricalSerializer
from casefile_parser.parsing_schemas.serializers.MultiCategoricalSerializer import MultiCategoricalSerializer


class FakeModel:
    """encode() looks vectors up in a table; counts calls."""

    def __init__(self, table, dim=3):
        self.table = {k: np.asarray(v, dtype=np.float32) for k, v in table.items()}
        self.dimension = dim
        self.calls = []

    def _one(self, text):
        return self.table.get(text, np.zeros(self.dimension, dtype=np.float32))

    def encode(self, sentences, show_progress_bar=False):
        self.calls.append(sentences)
        if isinstance(sentences, str):
            return self._one(sentences)
        return np.stack([self._one(s) for s in sentences]) if sentences else np.zeros((0, self.dimension))


@pytest.fixture
def taxonomy():
    return pd.DataFrame({
        "Leaf": ["Handgun", "Knife", "Rifle", None],
        "Branch": ["Firearm", "Blade", "Firearm", "Firearm"],
    })


@pytest.fixture
def model():
    return FakeModel({
        "Handgun": [1, 0, 0],
        "Knife": [0, 1, 0],
        "Rifle": [0.9, 0, 0.1],
        "pistol": [0.95, 0.05, 0],
        "switchblade": [0.1, 1, 0],
        "long gun": [0.7, 0, 0.7],
    })


class TestCategoricalSerializer:
    def test_init_does_not_embed(self, taxonomy, model):
        CategoricalSerializer(taxonomy, "Leaf", model)
        assert model.calls == []

    def test_nearest_label(self, taxonomy, model):
        serializer = CategoricalSerializer(taxonomy, "Leaf", model)
        assert serializer("pistol") == "Handgun"
        assert serializer("switchblade") == "Knife"
        assert serializer("long gun") == "Rifle"

    def test_taxonomy_embedded_once_in_one_batch(self, taxonomy, model):
        serializer = CategoricalSerializer(taxonomy, "Leaf", model)
        serializer("pistol")
        serializer("switchblade")
        batch_calls = [c for c in model.calls if not isinstance(c, str)]
        assert batch_calls == [["Handgun", "Knife", "Rifle"]]

    def test_missing_label_gets_zero_vector(self, taxonomy, model):
        serializer = CategoricalSerializer(taxonomy, "Leaf", model)
        serializer("pistol")
        np.testing.assert_array_equal(serializer.taxonomy_df["embedding"].iloc[3], np.zeros(3))

    def test_filter_limits_labels(self, taxonomy, model):
        serializer = CategoricalSerializer(taxonomy, "Leaf", model, filter=lambda row: row["Branch"] == "Blade")
        assert serializer("pistol") == "Knife"
        assert "embedding" not in taxonomy.columns  # filtered copy, original untouched

    def test_unfiltered_serializer_annotates_shared_taxonomy(self, taxonomy, model):
        CategoricalSerializer(taxonomy, "Leaf", model)("pistol")
        assert "embedding" in taxonomy.columns

    def test_existing_embeddings_are_used(self, model):
        df = pd.DataFrame({"Leaf": ["A", "B"], "embedding": [np.array([1, 0, 0]), np.array([0, 1, 0])]})
        serializer = CategoricalSerializer(df, "Leaf", model)
        assert serializer("switchblade") == "B"
        assert all(isinstance(c, str) for c in model.calls)  # only the query was embedded

    def test_matches_sklearn_cosine_argmax(self):
        cosine_similarity = pytest.importorskip("sklearn.metrics.pairwise").cosine_similarity
        rng = np.random.default_rng(0)
        labels = [f"label{i}" for i in range(50)]
        queries = [f"query{i}" for i in range(30)]
        table = {t: rng.normal(size=16) for t in labels + queries}
        fake = FakeModel(table, dim=16)
        serializer = CategoricalSerializer(pd.DataFrame({"Leaf": labels}), "Leaf", fake)
        matrix = np.vstack([table[l] for l in labels])
        for q in queries:
            expected = labels[int(np.argmax(cosine_similarity(matrix, table[q].reshape(1, -1))[:, 0]))]
            assert serializer(q) == expected


class TestMultiCategoricalSerializer:
    def test_maps_each_item(self, taxonomy, model):
        serializer = MultiCategoricalSerializer(taxonomy, "Leaf", model)
        assert serializer(["pistol", "switchblade"]) == ["Handgun", "Knife"]
