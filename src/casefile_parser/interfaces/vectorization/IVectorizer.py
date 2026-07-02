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