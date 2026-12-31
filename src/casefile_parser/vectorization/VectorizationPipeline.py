"""
VectorizationPipeline Module

This module provides the high-level orchestration for the complete vectorization workflow,
from parsed case files to clean, normalized, ML-ready DataFrame.

Classes:
    VectorizationPipeline: End-to-end vectorization pipeline
"""

import pandas as pd
import numpy as np
from typing import List, Optional, Dict, Any
# numpy versions of scikit-learn's StandardScaler and PCA (same API and results),
# so the vectorize Lambda does not need scikit-learn/scipy
from casefile_parser.vectorization.NumpyTransforms import StandardScaler, PCA

from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed
from casefile_parser.vectorization_schemas.CaseFileVectorized import CaseFileVectorized
from casefile_parser.schema_maps.CaseFileMapper import CaseFileMapper
from casefile_parser.vectorization.NestedStructureFlattener import NestedStructureFlattener
from casefile_parser.vectorization.DataImputer import DataImputer


class VectorizationPipeline:
    """
    End-to-end pipeline for vectorizing case file data.

    This pipeline orchestrates the complete workflow:
    1. Mapping: CaseFileParsed → CaseFileVectorized (using CaseFileMapper)
    2. Flattening: CaseFileVectorized → pandas DataFrame (using NestedStructureFlattener)
    3. Imputation: Fill missing values (using DataImputer)
    4. Normalization: Standardize numeric features (optional)
    5. Dimensionality reduction: PCA for visualization (optional)

    Example usage:
        >>> pipeline = VectorizationPipeline(normalize=True, pca_components=None)
        >>> vectorized_df = pipeline.fit_transform(parsed_instances)
        >>> print(f"Vectorized {len(vectorized_df)} cases with {len(vectorized_df.columns)} features")
    """

    def __init__(
        self,
        normalize: bool = True,
        pca_components: Optional[int] = None,
        verbose: bool = True
    ):
        """
        Initialize the VectorizationPipeline.

        Args:
            normalize: If True, apply StandardScaler to numeric features
            pca_components: If provided, reduce dimensions to this many PCA components
            verbose: If True, print progress messages
        """
        self.normalize = normalize
        self.pca_components = pca_components
        self.verbose = verbose

        # Initialize components
        self.mapper = CaseFileMapper()
        self.flattener = NestedStructureFlattener()

        # Fitted components (for inverse transform)
        self.scaler: Optional[StandardScaler] = None
        self.pca: Optional[PCA] = None
        self.feature_names: Optional[List[str]] = None
        self.binary_columns: Optional[List[str]] = None

    def _identify_binary_columns(self, df: pd.DataFrame) -> List[str]:
        """
        Identify columns that are binary (0/1 one-hot encoded).

        Args:
            df: Input DataFrame

        Returns:
            List of binary column names
        """
        binary_cols = []
        for col in df.select_dtypes(include=[np.number]).columns:
            unique_vals = df[col].dropna().unique()
            if len(unique_vals) <= 2 and set(unique_vals).issubset({0, 1, 0.0, 1.0}):
                binary_cols.append(col)
        return binary_cols

    def fit_transform(
        self,
        parsed_instances: List[CaseFileParsed]
    ) -> pd.DataFrame:
        """
        Transform parsed case files into a clean, vectorized DataFrame.

        Args:
            parsed_instances: List of CaseFileParsed instances

        Returns:
            Fully processed DataFrame ready for ML/analysis
        """
        if self.verbose:
            print(f"\n{'='*60}")
            print(f"VectorizationPipeline: Processing {len(parsed_instances)} case files")
            print(f"{'='*60}")

        # Step 1: Map parsed schemas to vectorized schemas
        if self.verbose:
            print("\n[1/5] Mapping parsed schemas to vectorized schemas...")
        vectorized_instances = [self.mapper(parsed) for parsed in parsed_instances]

        # Step 2: Flatten nested structures
        if self.verbose:
            print("[2/5] Flattening nested structures...")
        flattened_series = [self.flattener(vectorized) for vectorized in vectorized_instances]
        df = pd.concat(flattened_series, axis=1).transpose()

        if self.verbose:
            print(f"    ✓ Created DataFrame: {df.shape[0]} rows × {df.shape[1]} columns")

        # Store feature names
        self.feature_names = list(df.columns)

        # Step 3: Impute missing values
        if self.verbose:
            print("[3/5] Imputing missing values...")
        df = DataImputer.impute_all(df, verbose=self.verbose)

        # Step 4: Normalize (optional)
        if self.normalize:
            if self.verbose:
                print("[4/5] Normalizing numeric features...")

            # Identify binary columns to exclude from normalization
            self.binary_columns = self._identify_binary_columns(df)

            # Get numeric columns
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()

            # Exclude binary columns from normalization
            cols_to_normalize = [col for col in numeric_cols if col not in self.binary_columns]

            if len(cols_to_normalize) > 0:
                self.scaler = StandardScaler()
                df[cols_to_normalize] = self.scaler.fit_transform(df[cols_to_normalize])

                if self.verbose:
                    print(f"    ✓ Normalized {len(cols_to_normalize)} features (excluded {len(self.binary_columns)} binary columns)")
        else:
            if self.verbose:
                print("[4/5] Skipping normalization (normalize=False)")

        # Step 5: PCA dimensionality reduction (optional)
        if self.pca_components is not None:
            if self.verbose:
                print(f"[5/5] Applying PCA dimensionality reduction to {self.pca_components} components...")

            # Get all numeric columns for PCA
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()

            if len(numeric_cols) > 0:
                self.pca = PCA(n_components=self.pca_components)
                pca_features = self.pca.fit_transform(df[numeric_cols])

                # Create DataFrame with PCA components
                pca_col_names = [f"PC{i+1}" for i in range(self.pca_components)]
                pca_df = pd.DataFrame(pca_features, columns=pca_col_names, index=df.index)

                # Replace numeric columns with PCA components
                # Keep non-numeric columns (if any)
                non_numeric_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
                if len(non_numeric_cols) > 0:
                    df = pd.concat([pca_df, df[non_numeric_cols]], axis=1)
                else:
                    df = pca_df

                if self.verbose:
                    explained_var = self.pca.explained_variance_ratio_.sum() * 100
                    print(f"    ✓ Reduced {len(numeric_cols)} features → {self.pca_components} components")
                    print(f"    ✓ Explained variance: {explained_var:.2f}%")
        else:
            if self.verbose:
                print("[5/5] Skipping PCA (pca_components=None)")

        if self.verbose:
            print(f"\n{'='*60}")
            print(f"Pipeline complete! Final shape: {df.shape[0]} rows × {df.shape[1]} columns")
            print(f"{'='*60}\n")

        return df

    def transform(
        self,
        parsed_instances: List[CaseFileParsed]
    ) -> pd.DataFrame:
        """
        Transform new parsed instances using fitted pipeline components.

        Note: This requires the pipeline to have been fitted first via fit_transform().

        Args:
            parsed_instances: List of CaseFileParsed instances

        Returns:
            Transformed DataFrame

        Raises:
            ValueError: If pipeline has not been fitted
        """
        if self.feature_names is None:
            raise ValueError("Pipeline has not been fitted. Call fit_transform() first.")

        # Map and flatten
        vectorized_instances = [self.mapper(parsed) for parsed in parsed_instances]
        flattened_series = [self.flattener(vectorized) for vectorized in vectorized_instances]
        df = pd.concat(flattened_series, axis=1).transpose()

        # Impute
        df = DataImputer.impute_all(df, verbose=False)

        # Normalize if scaler was fitted
        if self.scaler is not None:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            cols_to_normalize = [col for col in numeric_cols if col not in self.binary_columns]
            if len(cols_to_normalize) > 0:
                df[cols_to_normalize] = self.scaler.transform(df[cols_to_normalize])

        # Apply PCA if fitted
        if self.pca is not None:
            numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
            pca_features = self.pca.transform(df[numeric_cols])
            pca_col_names = [f"PC{i+1}" for i in range(self.pca_components)]
            pca_df = pd.DataFrame(pca_features, columns=pca_col_names, index=df.index)

            non_numeric_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
            if len(non_numeric_cols) > 0:
                df = pd.concat([pca_df, df[non_numeric_cols]], axis=1)
            else:
                df = pca_df

        return df

    def get_feature_importance(self) -> Optional[pd.DataFrame]:
        """
        Get feature importance from PCA components.

        Returns:
            DataFrame with feature loadings for each principal component,
            or None if PCA was not applied

        Raises:
            ValueError: If PCA was not fitted
        """
        if self.pca is None:
            return None

        if self.pca.components_ is None:
            raise ValueError("PCA has not been fitted")

        # Get numeric feature names (PCA was applied to these)
        numeric_feature_names = [
            col for col in self.feature_names
            if col not in (self.binary_columns or [])
        ]

        # Create DataFrame of loadings
        loadings = pd.DataFrame(
            self.pca.components_.T,
            columns=[f"PC{i+1}" for i in range(self.pca_components)],
            index=numeric_feature_names
        )

        return loadings

    def get_pipeline_summary(self) -> Dict[str, Any]:
        """
        Get summary statistics about the fitted pipeline.

        Returns:
            Dictionary containing pipeline configuration and fitted parameters
        """
        summary = {
            'normalize': self.normalize,
            'pca_components': self.pca_components,
            'num_features': len(self.feature_names) if self.feature_names else None,
            'num_binary_features': len(self.binary_columns) if self.binary_columns else None,
        }

        if self.scaler is not None:
            summary['scaler_fitted'] = True
            summary['scaler_mean'] = self.scaler.mean_ if hasattr(self.scaler, 'mean_') else None

        if self.pca is not None:
            summary['pca_fitted'] = True
            summary['explained_variance_ratio'] = self.pca.explained_variance_ratio_.tolist()
            summary['total_explained_variance'] = self.pca.explained_variance_ratio_.sum()

        return summary
