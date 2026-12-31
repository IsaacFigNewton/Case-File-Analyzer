"""
CategoricalSerializer: maps free text onto the closest class in a
taxonomy.

Every class label in the taxonomy (optionally narrowed by a row filter) is
embedded with a SentenceTransformer. Calling an instance embeds the input
string and returns the class label whose embedding has the highest cosine
similarity to it. The parsing schemas use this to normalize what the LLM
extracts into controlled vocabularies.
"""
from typing import List, Optional, Callable, Any
import pandas as pd
import numpy as np
import pickle
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

class CategoricalSerializer:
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
            filter: a lambda function that takes in any type and produces a boolean indicating membership
        """
        self.taxonomy_df = taxonomy_df
        self.class_col = class_col
        if filter:
            mask = self.taxonomy_df.apply(lambda x: filter(x), axis=1)
            self.taxonomy_df = self.taxonomy_df[mask].copy()
        
        # use a sentence transformer to embed arbitrary text
        self.embedding_model = embedding_model
        self.dim_reduction_model = None

        def embed_str(x):
            if x is not None and pd.notna(x):
                return self.embedding_model.encode(str(x), show_progress_bar=False)
            return np.zeros(384)

        # if the taxonomy is missing embeddings
        if "embedding" not in self.taxonomy_df.columns:
            self.taxonomy_df["embedding"] = [
                embed_str(x) for x in self.taxonomy_df[self.class_col]
            ]

        

    def __call__(self, dirty_obj: str) -> str:
        """
        args:
            dirty_obj: string to be classified, embedded in taxonomy
        returns:
            label: class/cluster label most closely associated with the dirty_obj.
        """
        # embed the dirty_obj string
        dirty_obj_embedding = self.embedding_model.encode(str(dirty_obj), show_progress_bar=False)

        # get the cosine similarity of every taxonomy class to the dirty_obj
        taxonomy_embeddings = np.vstack(self.taxonomy_df["embedding"].to_numpy())
        similarities = cosine_similarity(
            taxonomy_embeddings,
            dirty_obj_embedding.reshape(1, -1)
        )[:, 0]

        # get the index of the row whose embedding has the highest cosine similarity to the dirty_obj
        best_match_i = int(np.argmax(similarities))
        
        # return the best classification of the dirty_str in the taxonomy
        return self.taxonomy_df.iloc[best_match_i][self.class_col]