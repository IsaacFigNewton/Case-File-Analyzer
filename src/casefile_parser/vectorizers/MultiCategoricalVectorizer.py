"""
MultiCategoricalVectorizer: multi-hot encodes several taxonomy classes at
once.

Called with a list of labels, it counts each label in a Series with one entry
per taxonomy class. Called with a single label, it first looks that label up
in alt_class_lst_col (for the OBJECT taxonomy, the Path column listing a
leaf's ancestor categories) and encodes that list instead, so an object is
represented by every category it belongs to.
"""
from typing import List, Optional, Callable
import ast
import pandas as pd
import numpy as np
from .CategoricalVectorizer import CategoricalVectorizer

class MultiCategoricalVectorizer:
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str,
        filter: Optional[Callable] = None,
        alt_class_lst_col: Optional[str] = None
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
            filter: a lambda function that takes in any type and produces a boolean indicating membership
            alt_class_lst_col: the name of the column in the taxonomy containing a the multiple OHE classes associated with a given class
                this is used with taxonomies to look up categories/traits/etc. associated with a certain class
        """
        self.OHE_vectorizer = CategoricalVectorizer(
            taxonomy_df=taxonomy_df,
            class_col=class_col,
            filter=filter
        )
        self.alt_class_lst_col = alt_class_lst_col

    def __call__(self, class_labels: str|List[str]) -> pd.Series:
        """
        args:
            target_labels: class label (to be used with an alternate class list col) or list of classes to be onehot encoded
        returns:
            label: class/cluster label most closely associated with the dirty_obj.
        """
        MOHE_vect = self.OHE_vectorizer.base_vect.copy()
        # if it was called on a string
        if isinstance(class_labels, str):
            if not self.alt_class_lst_col:
                raise SyntaxError(f"MultiCategoricalVectorizer instance called on a string (assuming class/taxonomy leaf?), but no alt_class_lst_col was provided during setup.")
            
            taxonomy_df = self.OHE_vectorizer.taxonomy_df
            # filter the column holding lists of class labels using the input string class
            class_mask: pd.Series = taxonomy_df[self.OHE_vectorizer.class_col] == class_labels
            alt_class_lst_col_filtered: pd.Series = taxonomy_df.loc[class_mask, self.alt_class_lst_col]

            class_labels = []
            if alt_class_lst_col_filtered.shape[0] > 0:    
                # get the first list of class labels (for OBJECT taxonomy, this would be a row in the Path column)
                class_labels = alt_class_lst_col_filtered.iloc[0]
                # taxonomy_config parses OBJECT's Path column to lists at load time;
                # other taxonomies may still hold the list's string representation
                if isinstance(class_labels, str):
                    class_labels = ast.literal_eval(class_labels)
        
        for label in class_labels:
            MOHE_vect.loc[label] += 1
        return MOHE_vect
