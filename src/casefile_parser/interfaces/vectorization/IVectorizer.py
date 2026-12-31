"""
IVectorizer: minimal abstract base class for vectorizers in this package.

Defines a fit()/predict() interface. It deliberately does not build on
scikit-learn's BaseEstimator/TransformerMixin.
"""
from typing import Any
from abc import ABC, abstractmethod
import numpy as np
# DO NOT USE SKLEARN BaseEstimator, TransformerMixin

class IVectorizer(ABC):
    @abstractmethod
    def __init__(self):
        pass

    @abstractmethod
    def fit(self, X, y) -> "IVectorizer":
        pass

    @abstractmethod
    def predict(self, X) -> np.ndarray:
        pass