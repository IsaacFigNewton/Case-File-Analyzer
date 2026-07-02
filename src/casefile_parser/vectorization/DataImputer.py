"""
DataImputer Module

This module provides utilities for imputing missing values in vectorized case file data.
It handles temporal bidirectional filling, mean imputation for numeric columns, and
zero-filling for categorical one-hot encoded variables.

Classes:
    DataImputer: Imputation strategies for missing data
"""

import pandas as pd
import numpy as np
from typing import List, Tuple


class DataImputer:
    """Handle missing data imputation for vectorized case files."""

    @staticmethod
    def impute_temporal_bidirectional(
        df: pd.DataFrame,
        field_pairs: List[Tuple[str, str]] = None
    ) -> Tuple[pd.DataFrame, List[str]]:
        """
        Apply bidirectional filling for temporal field pairs (dates and times).

        If dates_start is missing but dates_end is present, fill start with end.
        If dates_end is missing but dates_start is present, fill end with start.
        Same logic applies to times.

        Args:
            df: Input DataFrame with temporal columns
            field_pairs: List of (start_field, end_field) tuples to fill bidirectionally
                        Defaults to dates and times pairs

        Returns:
            Tuple of (cleaned DataFrame, log messages)
        """
        if field_pairs is None:
            field_pairs = [
                ('dates_start', 'dates_end'),
                ('times_start', 'times_end')
            ]

        cleaned_df = df.copy()
        log = []

        for start_field, end_field in field_pairs:
            # Look for linear_t columns (the actual numeric representation)
            start_linear = f"{start_field}_linear_t"
            end_linear = f"{end_field}_linear_t"

            # Also handle component columns
            start_components = f"{start_field}_components"
            end_components = f"{end_field}_components"

            # Also handle angular projection columns
            start_angular_x = f"{start_field}_angular_x"
            start_angular_y = f"{start_field}_angular_y"
            end_angular_x = f"{end_field}_angular_x"
            end_angular_y = f"{end_field}_angular_y"

            # Fill linear_t columns
            if start_linear in cleaned_df.columns and end_linear in cleaned_df.columns:
                # Fill end with start
                mask = cleaned_df[end_linear].isnull() & cleaned_df[start_linear].notnull()
                cleaned_df.loc[mask, end_linear] = cleaned_df.loc[mask, start_linear]
                filled = mask.sum()
                if filled > 0:
                    log.append(f"✓ Filled {filled} missing {end_linear} from {start_linear}")

                # Fill start with end
                mask = cleaned_df[start_linear].isnull() & cleaned_df[end_linear].notnull()
                cleaned_df.loc[mask, start_linear] = cleaned_df.loc[mask, end_linear]
                filled = mask.sum()
                if filled > 0:
                    log.append(f"✓ Filled {filled} missing {start_linear} from {end_linear}")

            # Fill angular projection columns
            for angular_suffix in ['_angular_x', '_angular_y']:
                start_col = f"{start_field}{angular_suffix}"
                end_col = f"{end_field}{angular_suffix}"

                if start_col in cleaned_df.columns and end_col in cleaned_df.columns:
                    # Fill end with start
                    mask = cleaned_df[end_col].isnull() & cleaned_df[start_col].notnull()
                    cleaned_df.loc[mask, end_col] = cleaned_df.loc[mask, start_col]

                    # Fill start with end
                    mask = cleaned_df[start_col].isnull() & cleaned_df[end_col].notnull()
                    cleaned_df.loc[mask, start_col] = cleaned_df.loc[mask, end_col]

        return cleaned_df, log

    @staticmethod
    def impute_numeric_mean(df: pd.DataFrame, exclude_binary: bool = True) -> Tuple[pd.DataFrame, List[str]]:
        """
        Impute missing values in numeric columns with column mean.

        Args:
            df: Input DataFrame
            exclude_binary: If True, skip columns that only contain 0/1 values

        Returns:
            Tuple of (imputed DataFrame, log messages)
        """
        cleaned_df = df.copy()
        log = []

        numeric_cols = cleaned_df.select_dtypes(include=[np.number]).columns

        for col in numeric_cols:
            # Check if column is binary (one-hot encoded)
            if exclude_binary:
                unique_vals = cleaned_df[col].dropna().unique()
                if len(unique_vals) <= 2 and set(unique_vals).issubset({0, 1, 0.0, 1.0}):
                    # This is a binary column, skip it
                    continue

            # Compute mean and fill NaN values
            missing_count = cleaned_df[col].isnull().sum()
            if missing_count > 0:
                col_mean = cleaned_df[col].mean()
                cleaned_df[col].fillna(col_mean, inplace=True)
                log.append(f"✓ Filled {missing_count} missing values in {col} with mean={col_mean:.2f}")

        return cleaned_df, log

    @staticmethod
    def impute_categorical_zero(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Fill NaN values in one-hot encoded categorical columns with 0.

        This assumes that NaN in a one-hot encoded column means the category
        was not present (i.e., should be 0).

        Args:
            df: Input DataFrame

        Returns:
            Tuple of (imputed DataFrame, log messages)
        """
        cleaned_df = df.copy()
        log = []

        # Look for columns that appear to be one-hot encoded
        # These typically have names like "offense_types_burglary", "location_city_Springfield", etc.
        onehot_patterns = [
            'offense_types_', 'location_city_', 'location_landmark_', 'location_environment_',
            'suspect_force_', 'harm_victims_physical_', 'evidence_collected_'
        ]

        for col in cleaned_df.columns:
            # Check if column matches one-hot encoding pattern
            is_onehot = any(col.startswith(pattern) for pattern in onehot_patterns)

            if is_onehot:
                missing_count = cleaned_df[col].isnull().sum()
                if missing_count > 0:
                    cleaned_df[col].fillna(0, inplace=True)
                    log.append(f"✓ Filled {missing_count} missing values in {col} with 0")

        return cleaned_df, log

    @staticmethod
    def impute_counts_zero(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[str]]:
        """
        Fill NaN values in count columns with 0.

        Args:
            df: Input DataFrame

        Returns:
            Tuple of (imputed DataFrame, log messages)
        """
        cleaned_df = df.copy()
        log = []

        # Look for count columns
        count_cols = [col for col in cleaned_df.columns if col.endswith('_count')]

        for col in count_cols:
            missing_count = cleaned_df[col].isnull().sum()
            if missing_count > 0:
                cleaned_df[col].fillna(0, inplace=True)
                log.append(f"✓ Filled {missing_count} missing values in {col} with 0")

        return cleaned_df, log

    @staticmethod
    def impute_all(df: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
        """
        Apply all imputation strategies in sequence.

        Order:
        1. Temporal bidirectional filling (dates/times)
        2. Categorical zero-filling (one-hot encoded)
        3. Count zero-filling
        4. Numeric mean imputation (for remaining numeric columns)

        Args:
            df: Input DataFrame
            verbose: If True, print log messages

        Returns:
            Fully imputed DataFrame
        """
        all_logs = []

        # 1. Temporal bidirectional filling
        df, log = DataImputer.impute_temporal_bidirectional(df)
        all_logs.extend(log)

        # 2. Categorical zero-filling
        df, log = DataImputer.impute_categorical_zero(df)
        all_logs.extend(log)

        # 3. Count zero-filling
        df, log = DataImputer.impute_counts_zero(df)
        all_logs.extend(log)

        # 4. Numeric mean imputation (excluding binary columns)
        df, log = DataImputer.impute_numeric_mean(df, exclude_binary=True)
        all_logs.extend(log)

        if verbose and len(all_logs) > 0:
            print("\n=== Data Imputation Summary ===")
            for log_msg in all_logs:
                print(log_msg)
            print(f"\nTotal imputation operations: {len(all_logs)}")
            print(f"Remaining NaN values: {df.isnull().sum().sum()}")

        return df
