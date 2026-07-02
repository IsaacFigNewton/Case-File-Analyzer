"""
TemporalProcessor Module

This module provides utilities for handling temporal data cleaning and component extraction
from case file data. It supports bidirectional filling for temporal field pairs, parsing
date and time strings into components, and extracting components for visualization.

Classes:
    TemporalProcessor: Static methods for temporal data processing
"""

import pandas as pd


class TemporalProcessor:
    """Handle temporal data cleaning and component extraction."""

    @staticmethod
    def clean_temporal_fields(df, field_pairs=[('dates_start', 'dates_end'),
                                                ('times_start', 'times_end')]):
        """Apply bidirectional filling for temporal field pairs."""
        cleaned_df = df.copy()
        log = []

        for start_field, end_field in field_pairs:
            # Fill end with start
            if end_field in cleaned_df.columns:
                mask = cleaned_df[end_field].isnull() & cleaned_df[start_field].notnull()
                cleaned_df.loc[mask, end_field] = cleaned_df.loc[mask, start_field]
                filled = mask.sum()
                log.append(f"✓ Filled {filled} missing {end_field} from {start_field}")
            else:
                cleaned_df[end_field] = cleaned_df[start_field]
                log.append(f"⚠ {end_field} not found - created as copy of {start_field}")

            # Fill start with end
            if start_field in cleaned_df.columns and end_field in cleaned_df.columns:
                mask = cleaned_df[start_field].isnull() & cleaned_df[end_field].notnull()
                cleaned_df.loc[mask, start_field] = cleaned_df.loc[mask, end_field]
                filled = mask.sum()
                log.append(f"✓ Filled {filled} missing {start_field} from {end_field}")

        return cleaned_df, log

    @staticmethod
    def parse_date_components(date_str):
        """Convert 'YYYY-MM-DD' string to [month, day, year] list."""
        if pd.isna(date_str):
            return None
        try:
            parts = date_str.split('-')
            return [int(parts[1]), int(parts[2]), int(parts[0])]  # [month, day, year]
        except:
            return None

    @staticmethod
    def parse_time_components(time_str):
        """Convert 'HH:MM' string to [hour, minute] list."""
        if pd.isna(time_str):
            return None
        try:
            parts = time_str.split(':')
            return [int(parts[0]), int(parts[1])]  # [hour, minute]
        except:
            return None

    @staticmethod
    def extract_time_components_viz(df, start_col, end_col, is_date=True):
        """Extract components from temporal data for visualization."""
        all_components = pd.concat([
            df[start_col].dropna(),
            df[end_col].dropna()
        ])

        hours = [t[0] for t in all_components if t is not None]
        minutes = [t[1] for t in all_components if t is not None]
        return {
            'Hour (24h)': {
                'values': hours,
                'bins': range(0, 25),
                'xticks': range(0, 24, 2),
                'vline': {'x': 12, 'color': 'red', 'label': 'Noon'}
            },
            'Minute': {'values': minutes, 'bins': range(0, 61, 5), 'xticks': range(0, 60, 10)}
        }

    @staticmethod
    def extract_date_components_viz(df, start_col, end_col):
        """Extract components from temporal data for visualization."""
        all_components = pd.concat([
            df[start_col].dropna(),
            df[end_col].dropna()
        ])
        months = [d[0] for d in all_components if d is not None]
        days = [d[1] for d in all_components if d is not None]
        years = [d[2] for d in all_components if d is not None]
        return {
            'Month': {'values': months, 'bins': range(1, 14), 'xticks': range(1, 13)},
            'Day': {'values': days, 'bins': range(1, 33)},
            'Year': {'values': years, 'bins': 20}
        }