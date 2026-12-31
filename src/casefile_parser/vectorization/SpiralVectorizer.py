"""
SpiralVectorizer: encodes a multi-part value (such as a date or time split
into components) as a point on a spiral.

Each component is multiplied by its weight in `periods` and the results are
summed into one linear value. predict() returns the original components, that
linear value (linear_t), and its cosine and sine (angular_x, angular_y). The
angle captures where the value falls in a cycle; linear_t keeps values from
different cycles apart. A missing value gives a Series of Nones.
"""
from typing import List, Optional, Sequence
import math
import pandas as pd

from ..interfaces.vectorization.IVectorizer import IVectorizer

class SpiralVectorizer(IVectorizer):
    """
    Takes in a list of n integers,
        multiplies each by the respective period in self.periods,
        sums their values,
        then returns 3 components: 2 angular and 1 linear
    """

    def __init__(self, periods: List[float]):
        self.periods = periods
    
    def fit(self, X, y) -> "SpiralVectorizer":
        # fit here
        return self

    def predict(self, values: Optional[Sequence[float|int]]) -> pd.Series:
        if values is None:
            return pd.Series({'components': None, 'linear_t': None, 'angular_x': None, 'angular_y': None})
        
        if len(values) != len(self.periods):
            raise ValueError(f"ERROR: Number of values does not match number of periods: {len(values)} != {len(self.periods)}")
        
        linear_value = sum([
            values[i] * self.periods[i]
            for i in range(len(self.periods))
        ])
        return pd.Series({
            "components": values,
            "linear_t": linear_value,
            "angular_x": math.cos(linear_value),
            "angular_y": math.sin(linear_value)
        })