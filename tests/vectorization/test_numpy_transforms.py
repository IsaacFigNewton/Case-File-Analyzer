"""
NumpyTransforms must match scikit-learn's StandardScaler and PCA (the
classes they replace in VectorizationPipeline), including component signs.
scikit-learn is only needed by these tests.
"""
import numpy as np
import pandas as pd
import pytest

from casefile_parser.vectorization.NumpyTransforms import PCA, StandardScaler

sk_preprocessing = pytest.importorskip("sklearn.preprocessing")
sk_decomposition = pytest.importorskip("sklearn.decomposition")


@pytest.fixture
def data():
    rng = np.random.default_rng(42)
    X = rng.normal(size=(40, 12)) @ rng.normal(size=(12, 12))
    X[:, 3] = 7.0              # constant feature
    X[:, 5] = rng.integers(0, 2, size=40)  # binary feature
    return X


class TestStandardScaler:
    def test_matches_sklearn(self, data):
        ours, theirs = StandardScaler().fit(data), sk_preprocessing.StandardScaler().fit(data)
        np.testing.assert_allclose(ours.mean_, theirs.mean_)
        np.testing.assert_allclose(ours.var_, theirs.var_)
        np.testing.assert_allclose(ours.scale_, theirs.scale_)
        np.testing.assert_allclose(ours.transform(data), theirs.transform(data), atol=1e-12)
        assert ours.scale_[3] == 1.0

    def test_nan_ignored_in_fit_and_kept_in_transform(self, data):
        data = data.copy()
        data[[0, 4], 2] = np.nan
        ours, theirs = StandardScaler().fit(data), sk_preprocessing.StandardScaler().fit(data)
        np.testing.assert_allclose(ours.mean_, theirs.mean_)
        np.testing.assert_allclose(ours.transform(data), theirs.transform(data), atol=1e-12)
        np.testing.assert_array_equal(ours.n_samples_seen_, theirs.n_samples_seen_)

    def test_accepts_dataframe_and_inverts(self, data):
        df = pd.DataFrame(data)
        scaler = StandardScaler()
        np.testing.assert_allclose(scaler.inverse_transform(scaler.fit_transform(df)), data, atol=1e-10)

    def test_unfitted_and_wrong_width_raise(self, data):
        with pytest.raises(ValueError):
            StandardScaler().transform(data)
        with pytest.raises(ValueError):
            StandardScaler().fit(data).transform(data[:, :3])


class TestPCA:
    @pytest.mark.parametrize("k", [1, 2, 5, None])
    def test_matches_sklearn_full_solver(self, data, k):
        X = sk_preprocessing.StandardScaler().fit_transform(data)
        ours = PCA(n_components=k)
        theirs = sk_decomposition.PCA(n_components=k, svd_solver="full")
        ours_scores, theirs_scores = ours.fit_transform(X), theirs.fit_transform(X)
        np.testing.assert_allclose(ours.explained_variance_ratio_, theirs.explained_variance_ratio_, atol=1e-12)
        np.testing.assert_allclose(ours.explained_variance_, theirs.explained_variance_, rtol=1e-10, atol=1e-12)
        np.testing.assert_allclose(ours.singular_values_, theirs.singular_values_, rtol=1e-10, atol=1e-12)
        # same signs as scikit-learn (>= 1.5 convention), not just up to sign
        np.testing.assert_allclose(ours.components_, theirs.components_, atol=1e-8)
        np.testing.assert_allclose(ours_scores, theirs_scores, atol=1e-8)
        np.testing.assert_allclose(ours.transform(X), theirs.transform(X), atol=1e-8)
        assert ours.n_components_ == theirs.n_components_

    def test_matches_sklearn_default_solver_on_small_data(self, data):
        X = sk_preprocessing.StandardScaler().fit_transform(data)
        np.testing.assert_allclose(PCA(2).fit_transform(X), sk_decomposition.PCA(2).fit_transform(X), atol=1e-8)

    def test_too_many_components_raise(self, data):
        with pytest.raises(ValueError):
            PCA(n_components=13).fit(data)

    def test_nan_raises(self, data):
        data = data.copy()
        data[0, 0] = np.nan
        with pytest.raises(ValueError):
            PCA(2).fit(data)

    def test_unfitted_transform_raises(self, data):
        with pytest.raises(ValueError):
            PCA(2).transform(data)
