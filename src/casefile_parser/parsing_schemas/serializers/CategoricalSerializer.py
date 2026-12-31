"""
CategoricalSerializer: maps free text onto the closest class in a
taxonomy.

Every class label in the taxonomy (optionally narrowed by a row filter) is
embedded with the embedding model. Calling an instance embeds the input
string and returns the class label whose embedding has the highest cosine
similarity to it. The parsing schemas use this to normalize what the LLM
extracts into controlled vocabularies.

The taxonomy labels are embedded on the first call, not in __init__, so
building serializers (serializers/config.py does so at import time) does not
load the embedding model.
"""
from typing import Optional, Callable, Any
import pandas as pd
import numpy as np


class CategoricalSerializer:
    def __init__(self,
        taxonomy_df: pd.DataFrame,
        class_col: str,
        embedding_model: Any,
        filter: Optional[Callable] = None
    ):
        """
        params:
            taxonomy_df: dataframe with rows for each leaf of the taxonomy
            class_col: column to compare/use for classifying the dirty_str into the clean_str
            embedding_model: object with encode(str | list[str]) -> np.ndarray,
                e.g. config.constants.DEFAULT_EMBEDDING_MODEL
            filter: a lambda function that takes in any type and produces a boolean indicating membership
        """
        self.taxonomy_df = taxonomy_df
        self.class_col = class_col
        if filter:
            mask = self.taxonomy_df.apply(lambda x: filter(x), axis=1)
            self.taxonomy_df = self.taxonomy_df[mask].copy()

        self.embedding_model = embedding_model
        self.dim_reduction_model = None
        # row-normalized taxonomy embeddings, built on first use
        self._unit_embeddings: Optional[np.ndarray] = None

    def _ensure_embeddings(self) -> np.ndarray:
        """Embed the taxonomy labels (if the taxonomy has no embeddings) and cache them normalized."""
        if self._unit_embeddings is not None:
            return self._unit_embeddings

        # if the taxonomy is missing embeddings
        if "embedding" not in self.taxonomy_df.columns:
            labels = self.taxonomy_df[self.class_col]
            present = [x is not None and pd.notna(x) for x in labels]
            texts = [str(x) for x, ok in zip(labels, present) if ok]
            vectors = iter(self.embedding_model.encode(texts, show_progress_bar=False)) if texts else iter(())
            dim = None
            if not all(present):
                dim = getattr(self.embedding_model, "dimension", 384)
            # labels that are missing get a zero vector (similarity 0 to everything)
            self.taxonomy_df["embedding"] = [
                next(vectors) if ok else np.zeros(dim, dtype=np.float32)
                for ok in present
            ]

        matrix = np.vstack(self.taxonomy_df["embedding"].to_numpy()).astype(np.float64)
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        self._unit_embeddings = matrix / norms
        return self._unit_embeddings

    def __call__(self, dirty_obj: str) -> str:
        """
        args:
            dirty_obj: string to be classified, embedded in taxonomy
        returns:
            label: class/cluster label most closely associated with the dirty_obj.
        """
        taxonomy_embeddings = self._ensure_embeddings()

        # embed the dirty_obj string
        dirty_obj_embedding = np.asarray(
            self.embedding_model.encode(str(dirty_obj), show_progress_bar=False),
            dtype=np.float64
        )
        norm = np.linalg.norm(dirty_obj_embedding)
        if norm > 0:
            dirty_obj_embedding = dirty_obj_embedding / norm

        # cosine similarity of every taxonomy class to the dirty_obj
        similarities = taxonomy_embeddings @ dirty_obj_embedding

        # get the index of the row whose embedding has the highest cosine similarity to the dirty_obj
        best_match_i = int(np.argmax(similarities))

        # return the best classification of the dirty_str in the taxonomy
        return self.taxonomy_df.iloc[best_match_i][self.class_col]
