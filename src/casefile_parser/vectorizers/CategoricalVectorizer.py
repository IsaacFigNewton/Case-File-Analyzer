"""
CategoricalVectorizer: one-hot encodes a class label from a taxonomy.

Built from a taxonomy DataFrame and its class-label column, optionally
narrowed by a row filter. Calling an instance with a label returns a Series
with one entry per taxonomy class, 1 for the given label and 0 elsewhere (all
zeros for None).
"""
from typing import List, Optional, Callable, Any
import pandas as pd
import numpy as np

class CategoricalVectorizer:
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str,
        filter: Optional[Callable] = None,
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
            filter: a lambda function that takes in any type and produces a boolean indicating membership
        """
        self.taxonomy_df = taxonomy_df
        if filter:
            mask = taxonomy_df.apply(lambda x: filter(x), axis=1)
            self.taxonomy_df = taxonomy_df[mask]
        
        self.class_col = class_col
        
        taxonomy_classes = self.taxonomy_df[class_col].unique()

        # create a base version of the series to one-hot encode
        self.base_vect = pd.Series({
            k: 0
            for k in taxonomy_classes
        })
        
    def __call__(self, class_name: str|None) -> pd.Series:
        vect = self.base_vect.copy()
        if class_name is not None:
            # one-hot encode it
            vect[class_name] = 1

        # return the best classification of the dirty_str in the taxonomy
        return vect