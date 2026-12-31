"""
CyclicVectorizer: encodes a value as a point on the unit circle.

predict() returns angular_x = cos(value) and angular_y = sin(value), so
values one full turn apart map to the same point. The period passed to the
constructor is stored but predict() does not use it yet.
"""
from typing import List
import math
import pandas as pd

from ..interfaces.vectorization.IVectorizer import IVectorizer

class CyclicVectorizer(IVectorizer):
    def __init__(self, period: float):
        self.period = period
    
    def fit(self, X, y) -> "CyclicVectorizer":
        # fit here
        return self

    def predict(self, linear_value:float) -> pd.Series:
        return pd.Series({
            "angular_x": math.cos(linear_value),
            "angular_y": math.sin(linear_value)
        })