"""
CyclicVectorizer: encodes a value as a point on the unit circle.

predict() returns angular_x = cos(2*pi*value/period) and
angular_y = sin(2*pi*value/period), so values one period apart map to the
same point.
"""
from typing import List
import math
import pandas as pd

from ..interfaces.vectorization.IVectorizer import IVectorizer

class CyclicVectorizer(IVectorizer):
    def __init__(self, period: float):
        if period <= 0:
            raise ValueError(f"period must be positive, got {period}")
        self.period = period

    def fit(self, X, y) -> "CyclicVectorizer":
        # fit here
        return self

    def predict(self, linear_value:float) -> pd.Series:
        angle = 2 * math.pi * linear_value / self.period
        return pd.Series({
            "angular_x": math.cos(angle),
            "angular_y": math.sin(angle)
        })
