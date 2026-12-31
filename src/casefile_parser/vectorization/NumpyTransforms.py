"""
NumpyTransforms: numpy versions of the two scikit-learn transforms the
vectorization code uses, StandardScaler and PCA.

They exist so the vectorize Lambda does not need scikit-learn and scipy
(about 140 MB together), which would push its package over Lambda's 250 MB
limit. They implement the subset of the scikit-learn API this package uses,
with the same attribute names and the same results (tests compare them to
scikit-learn):

  StandardScaler: fit / transform / fit_transform / inverse_transform;
      mean_, var_, scale_, n_features_in_, n_samples_seen_.
      NaNs are ignored when fitting and kept when transforming; constant
      features get scale_ 1.0 (as in scikit-learn).
  PCA(n_components): fit / transform / fit_transform;
      mean_, components_, explained_variance_, explained_variance_ratio_,
      singular_values_, n_components_, n_features_in_, n_samples_.
      Exact SVD (scikit-learn's "full" solver), with component signs fixed so
      each component's largest-magnitude loading is positive, as
      scikit-learn >= 1.5 does.
"""
from typing import Any, Optional

import numpy as np


def _as_2d_float(X: Any) -> np.ndarray:
    array = X.to_numpy(dtype=float) if hasattr(X, "to_numpy") else np.asarray(X, dtype=float)
    if array.ndim != 2:
        raise ValueError(f"expected a 2-D array, got shape {array.shape}")
    return array


class StandardScaler:
    """Standardize features to mean 0 and (population) standard deviation 1."""

    def __init__(self, with_mean: bool = True, with_std: bool = True) -> None:
        self.with_mean = with_mean
        self.with_std = with_std
        self.mean_: Optional[np.ndarray] = None
        self.var_: Optional[np.ndarray] = None
        self.scale_: Optional[np.ndarray] = None
        self.n_features_in_: Optional[int] = None
        self.n_samples_seen_: Optional[np.ndarray] = None

    def fit(self, X: Any, y: Any = None) -> "StandardScaler":
        X = _as_2d_float(X)
        self.n_features_in_ = X.shape[1]
        self.n_samples_seen_ = (~np.isnan(X)).sum(axis=0)
        with np.errstate(invalid="ignore"), _quiet_all_nan():
            self.mean_ = np.nanmean(X, axis=0) if self.with_mean else None
            self.var_ = np.nanvar(X, axis=0) if self.with_std else None
        if self.with_std:
            scale = np.sqrt(self.var_)
            # constant (or all-NaN) features are left unscaled, like scikit-learn
            scale[~np.isfinite(scale) | (scale < 10 * np.finfo(float).eps)] = 1.0
            self.scale_ = scale
        return self

    def transform(self, X: Any) -> np.ndarray:
        self._check_fitted()
        X = _as_2d_float(X).copy()
        if X.shape[1] != self.n_features_in_:
            raise ValueError(f"X has {X.shape[1]} features, but StandardScaler was fitted with {self.n_features_in_}")
        if self.with_mean:
            X -= self.mean_
        if self.with_std:
            X /= self.scale_
        return X

    def fit_transform(self, X: Any, y: Any = None) -> np.ndarray:
        return self.fit(X).transform(X)

    def inverse_transform(self, X: Any) -> np.ndarray:
        self._check_fitted()
        X = _as_2d_float(X).copy()
        if self.with_std:
            X *= self.scale_
        if self.with_mean:
            X += self.mean_
        return X

    def _check_fitted(self) -> None:
        if self.n_features_in_ is None:
            raise ValueError("This StandardScaler instance is not fitted yet; call fit() first")


class PCA:
    """Principal component analysis by exact SVD of the centered data."""

    def __init__(self, n_components: Optional[int] = None) -> None:
        self.n_components = n_components
        self.mean_: Optional[np.ndarray] = None
        self.components_: Optional[np.ndarray] = None
        self.explained_variance_: Optional[np.ndarray] = None
        self.explained_variance_ratio_: Optional[np.ndarray] = None
        self.singular_values_: Optional[np.ndarray] = None
        self.n_components_: Optional[int] = None
        self.n_features_in_: Optional[int] = None
        self.n_samples_: Optional[int] = None

    def _fit(self, X: Any) -> np.ndarray:
        X = _as_2d_float(X)
        if np.isnan(X).any():
            raise ValueError("Input X contains NaN; impute missing values before PCA")
        n_samples, n_features = X.shape
        max_components = min(n_samples, n_features)
        k = max_components if self.n_components is None else int(self.n_components)
        if not 0 <= k <= max_components:
            raise ValueError(
                f"n_components={k} must be between 0 and min(n_samples, n_features)={max_components}"
            )

        self.mean_ = X.mean(axis=0)
        U, S, Vt = np.linalg.svd(X - self.mean_, full_matrices=False)
        # sign convention: the largest-magnitude loading of each component is positive
        signs = np.sign(Vt[np.arange(Vt.shape[0]), np.argmax(np.abs(Vt), axis=1)])
        signs[signs == 0] = 1.0
        U = U * signs
        Vt = Vt * signs[:, np.newaxis]

        variance = S ** 2 / max(n_samples - 1, 1)
        total = variance.sum()
        self.components_ = Vt[:k]
        self.explained_variance_ = variance[:k]
        self.explained_variance_ratio_ = variance[:k] / total if total > 0 else np.zeros(k)
        self.singular_values_ = S[:k]
        self.n_components_ = k
        self.n_features_in_ = n_features
        self.n_samples_ = n_samples
        return U[:, :k] * S[:k]

    def fit(self, X: Any, y: Any = None) -> "PCA":
        self._fit(X)
        return self

    def fit_transform(self, X: Any, y: Any = None) -> np.ndarray:
        return self._fit(X)

    def transform(self, X: Any) -> np.ndarray:
        if self.components_ is None:
            raise ValueError("This PCA instance is not fitted yet; call fit() first")
        X = _as_2d_float(X)
        if X.shape[1] != self.n_features_in_:
            raise ValueError(f"X has {X.shape[1]} features, but PCA was fitted with {self.n_features_in_}")
        return (X - self.mean_) @ self.components_.T


class _quiet_all_nan:
    """Silence numpy's 'Mean of empty slice' warning for all-NaN columns."""

    def __enter__(self):
        import warnings
        self._catch = warnings.catch_warnings()
        self._catch.__enter__()
        warnings.simplefilter("ignore", category=RuntimeWarning)
        return self

    def __exit__(self, *exc):
        return self._catch.__exit__(*exc)
