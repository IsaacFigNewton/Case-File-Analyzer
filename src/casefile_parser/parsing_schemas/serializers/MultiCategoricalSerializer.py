"""
MultiCategoricalSerializer: applies a CategoricalSerializer to each string
in a list, mapping every item to its closest taxonomy class.
"""
from typing import List, Optional, Callable
import pandas as pd
from sentence_transformers import SentenceTransformer
from .CategoricalSerializer import CategoricalSerializer

class MultiCategoricalSerializer:
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str,
        embedding_model: SentenceTransformer,
        filter: Optional[Callable] = None
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
            embedding_model: model used to embed the taxonomy classes and the strings to classify
            filter: a lambda function that takes in any type and produces a boolean indicating membership
        """
        self.serializer = CategoricalSerializer(
            taxonomy_df=taxonomy_df,
            class_col=class_col,
            embedding_model=embedding_model,
            filter=filter
        )


    def __call__(self, dirty_obj: List[str]) -> List[str]:
        """
        args:
            dirty_obj: list of strings to be classified, each embedded in the taxonomy
        returns:
            labels: for each string, the class label most closely associated with it.
        """
        return [self.serializer(o) for o in dirty_obj]
