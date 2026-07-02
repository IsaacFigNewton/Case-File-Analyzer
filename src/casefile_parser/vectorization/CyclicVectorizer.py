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