"""
EmbeddingModel: a lazily loaded fastembed text-embedding model with the
encode() interface the package previously got from SentenceTransformer.

fastembed runs the model with ONNX Runtime instead of torch, which keeps
the AWS Lambda packages under the 250 MB unzipped limit. For
sentence-transformers/all-MiniLM-L6-v2 its vectors match SentenceTransformer
to within ~1e-6 (both are L2-normalized).

Nothing is imported or loaded until the first encode() (or load()) call, so
importing modules that hold a model, such as config.constants, stays cheap.

Where the model comes from, first match wins:
  1. model_path argument, or the EMBEDDING_MODEL_PATH environment variable:
     a directory holding the exported files (model.onnx, tokenizer.json,
     config.json, ...). Nothing is downloaded. The Lambdas copy the files
     there from S3.
  2. cache_dir argument, or the FASTEMBED_CACHE_PATH environment variable:
     fastembed's download cache.
  3. fastembed's default cache in the system temp directory.
"""
import os
from typing import Any, Iterable, List, Optional, Union

import numpy as np


class EmbeddingModel:
    """Lazy fastembed wrapper exposing a SentenceTransformer-style encode()."""

    def __init__(self,
            model_name: str,
            model_path: Optional[str] = None,
            cache_dir: Optional[str] = None,
            threads: Optional[int] = None
        ) -> None:
        """
        Args:
            model_name: fastembed model name. A bare sentence-transformers name
                such as "all-MiniLM-L6-v2" is expanded to
                "sentence-transformers/all-MiniLM-L6-v2".
            model_path: directory of exported model files (overrides
                EMBEDDING_MODEL_PATH).
            cache_dir: fastembed download cache (overrides FASTEMBED_CACHE_PATH).
            threads: ONNX Runtime thread count; fastembed's default if None.
        """
        self.model_name = self._resolve_name(model_name)
        self._model_path = model_path
        self._cache_dir = cache_dir
        self._threads = threads
        self._model: Any = None
        self._dimension: Optional[int] = None

    @staticmethod
    def _resolve_name(model_name: str) -> str:
        if "/" in model_name:
            return model_name
        return f"sentence-transformers/{model_name}"

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> "EmbeddingModel":
        """Import fastembed and load the model if that has not happened yet."""
        if self._model is None:
            from fastembed import TextEmbedding

            kwargs = {}
            model_path = self._model_path or os.environ.get("EMBEDDING_MODEL_PATH")
            cache_dir = self._cache_dir or os.environ.get("FASTEMBED_CACHE_PATH")
            if model_path:
                kwargs["specific_model_path"] = model_path
            if cache_dir:
                kwargs["cache_dir"] = cache_dir
            if self._threads is not None:
                kwargs["threads"] = self._threads
            self._model = TextEmbedding(self.model_name, **kwargs)
        return self

    @property
    def dimension(self) -> int:
        """Length of one embedding vector (loads the model)."""
        if self._dimension is None:
            self._dimension = int(self._embed(["dimension probe"]).shape[1])
        return self._dimension

    def _embed(self, texts: List[str], batch_size: int = 256) -> np.ndarray:
        self.load()
        return np.stack(list(self._model.embed(texts, batch_size=batch_size)))

    def encode(self,
            sentences: Union[str, Iterable[str]],
            show_progress_bar: bool = False,
            batch_size: int = 256,
            **_ignored: Any
        ) -> np.ndarray:
        """
        Embed one string or a list of strings.

        Returns a 1-D float32 array for a single string and a 2-D array
        (one row per string) for a list, like SentenceTransformer.encode().
        show_progress_bar and other SentenceTransformer keyword arguments are
        accepted and ignored.
        """
        single = isinstance(sentences, str)
        texts = [sentences] if single else list(sentences)
        if not texts:
            return np.zeros((0, self.dimension), dtype=np.float32)
        vectors = self._embed(texts, batch_size=batch_size)
        if self._dimension is None:
            self._dimension = int(vectors.shape[1])
        return vectors[0] if single else vectors

    def __repr__(self) -> str:
        state = "loaded" if self.is_loaded else "not loaded"
        return f"EmbeddingModel({self.model_name!r}, {state})"
