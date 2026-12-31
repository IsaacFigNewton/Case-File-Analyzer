"""
Vectorization module for case file analysis.

This module provides components for vectorizing case file data into ML-ready DataFrames.

Architecture:
-------------
The vectorization process follows a five-step pipeline:
1. Parse: Raw text/JSON → Pydantic parsed schemas (CaseFileParsed)
2. Map: Parsed schemas → Vectorized schemas (CaseFileVectorized) [via schema_maps]
3. Flatten: Vectorized schemas → pandas DataFrame [via NestedStructureFlattener]
4. Impute: Fill missing values [via DataImputer]
5. Normalize: Standardize features (optional) [via VectorizationPipeline]

High-Level API (Recommended):
------------------------------
Use VectorizationPipeline for end-to-end processing:

    >>> from casefile_parser.storage.CaseFileManager import CaseFileManager
    >>> from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed
    >>> from casefile_parser.vectorization import VectorizationPipeline
    >>>
    >>> # Load parsed case files
    >>> manager = CaseFileManager(dataset_path="samples/", out_dir="parsed/")
    >>> _, parsed_instances = manager.load_casefiles(sample_size=5, fmt=CaseFileParsed)
    >>>
    >>> # Vectorize with single pipeline call
    >>> pipeline = VectorizationPipeline(normalize=True, pca_components=None, verbose=True)
    >>> vectorized_df = pipeline.fit_transform(parsed_instances)
    >>>
    >>> print(f"Vectorized {len(vectorized_df)} case files with {len(vectorized_df.columns)} features")

Low-Level Components:
---------------------
For manual control over the pipeline, individual components are available:

- VectorizationPipeline: End-to-end orchestration (recommended)
- NestedStructureFlattener: Flattens nested Pydantic schemas into pandas Series
- DataImputer: Missing data imputation strategies
- TemporalProcessor: Temporal data processing (datetime parsing, component extraction)
- CyclicVectorizer: Cyclic encoding for periodic features
- SpiralVectorizer: Multi-period spiral encoding for dates/times
- Visualizer: matplotlib visualization utilities for notebooks (including PCA scatter plots)
- build_visualization_payload: the same charts as JSON-ready data, for the visualize Lambda

Low-Level Usage Example:
------------------------
    >>> from casefile_parser.schema_maps.CaseFileMapper import CaseFileMapper
    >>> from casefile_parser.vectorization import NestedStructureFlattener, DataImputer
    >>> import pandas as pd
    >>>
    >>> # Manual pipeline (for advanced use cases)
    >>> mapper = CaseFileMapper()
    >>> vectorized_files = [mapper(parsed) for parsed in parsed_instances]
    >>>
    >>> flattener = NestedStructureFlattener()
    >>> flattened = [flattener(vectorized) for vectorized in vectorized_files]
    >>> df = pd.concat(flattened, axis=1).transpose()
    >>>
    >>> df = DataImputer.impute_all(df, verbose=True)
    >>> print(f"Vectorized {len(df)} case files with {len(df.columns)} features")

See examples/json_parser/vectorize_json.ipynb for a complete working example.
"""

import importlib
from typing import Any

# The components are imported on first access, so importing one submodule
# (e.g. VisualizationData in the visualize Lambda) does not pull in
# scikit-learn, matplotlib or the schema mappers.
_LAZY_ATTRIBUTES = {
    'NestedStructureFlattener': '.NestedStructureFlattener',
    'CyclicVectorizer': '.CyclicVectorizer',
    'SpiralVectorizer': '.SpiralVectorizer',
    'Visualizer': '.Visualizer',
    'TemporalProcessor': '.TemporalProcessor',
    'DataImputer': '.DataImputer',
    'VectorizationPipeline': '.VectorizationPipeline',
    'build_visualization_payload': '.VisualizationData',
}

__all__ = list(_LAZY_ATTRIBUTES)


def __getattr__(name: str) -> Any:
    if name not in _LAZY_ATTRIBUTES:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(_LAZY_ATTRIBUTES[name], __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return sorted(set(globals()) | set(_LAZY_ATTRIBUTES))
