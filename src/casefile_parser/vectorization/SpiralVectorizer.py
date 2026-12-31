"""
SpiralVectorizer: encodes a multi-part value (such as a date or time split
into components) as a point on a spiral.

Each component is multiplied by its weight in `periods` and the results are
summed into one linear value. predict() returns the original components, that
linear value (linear_t), and the cosine and sine of its angle (angular_x,
angular_y), where one cycle_length of linear_t is one full turn. The angle
captures where the value falls in a cycle; linear_t keeps values from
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

    def __init__(self, periods: List[float], cycle_length: float = 2 * math.pi):
        """
        Args:
            periods: weight of each component, in the unit of linear_t
            cycle_length: length of one full turn, in the unit of linear_t.
                The default, 2*pi, treats linear_t as an angle in radians.
        """
        if cycle_length <= 0:
            raise ValueError(f"cycle_length must be positive, got {cycle_length}")
        self.periods = periods
        self.cycle_length = cycle_length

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
        angle = 2 * math.pi * linear_value / self.cycle_length
        return pd.Series({
            "components": values,
            "linear_t": linear_value,
            "angular_x": math.cos(angle),
            "angular_y": math.sin(angle)
        })
