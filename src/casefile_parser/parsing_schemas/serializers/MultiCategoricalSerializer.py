from typing import List, Optional, Callable
import pandas as pd
from .CategoricalSerializer import CategoricalSerializer

class MultiCategoricalSerializer:
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str,
        filter: Optional[Callable] = None
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
            filter: a lambda function that takes in any type and produces a boolean indicating membership
        """
        self.serializer = CategoricalSerializer(
            taxonomy_df=taxonomy_df,
            class_col=class_col,
            filter=filter
        )
        

    def __call__(self, dirty_obj: List[str]) -> List[str]:
        """
        args:
            dirty_obj: string to be classified, embedded in taxonomy
        returns:
            label: class/cluster label most closely associated with the dirty_obj.
        """
        return [self.serializer(o) for o in dirty_obj]
