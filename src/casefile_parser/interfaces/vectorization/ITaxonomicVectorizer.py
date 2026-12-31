"""
ITaxonomicVectorizer: abstract base for vectorizers that encode values
against a taxonomy.

Subclasses hold a taxonomy DataFrame and the column of class labels in it,
and must implement align_with_taxonomy() (map a raw value onto the taxonomy)
and vectorize() (turn the value into a pandas Series of features).
"""
import pandas as pd
from abc import abstractmethod

from .IVectorizer import IVectorizer

class ITaxonomicVectorizer(IVectorizer):
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
        """
        self.taxonomy_df = taxonomy_df
        self.class_col = class_col
    
    @abstractmethod
    def align_with_taxonomy(self, dirty_obj):
        pass

    @abstractmethod
    def vectorize(self, dirty_obj) -> pd.Series:
        pass