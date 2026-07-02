#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Offense Vectorizer Demo

This script demonstrates how to use the OffenseVectorizer to encode
primary and instrumental offense types from case files.

Usage:
    python offense_vectorizer_demo.py [--input-dir PATH] [--output PATH]
"""

import argparse
import sys
import json
from pathlib import Path
import pandas as pd

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from casefile_parser.vectorization.json.offense_vectorizer import OffenseVectorizer


def main():
    """Main demo function."""
    parser = argparse.ArgumentParser(
        description="Demonstrate offense type vectorization",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        '--input-dir',
        type=str,
        default='samples/ground_truth',
        help="Input directory containing parsed JSON files (default: samples/ground_truth)"
    )

    parser.add_argument(
        '--output',
        type=str,
        help="Output CSV file for vectorized offenses (optional)"
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help="Enable verbose output"
    )

    args = parser.parse_args()

    print("="*60)
    print("OFFENSE VECTORIZER DEMONSTRATION")
    print("="*60)
    print()

    # Initialize the vectorizer
    print("1. Initializing OffenseVectorizer...")
    try:
        vectorizer = OffenseVectorizer()
        print(f"   ✓ Loaded {len(vectorizer.offense_codes)} offense types from taxonomy")
        print(f"   ✓ Using binary A/B categorization (4 features)")
        print()
    except Exception as e:
        print(f"   ✗ Failed to initialize: {e}")
        import traceback
        traceback.print_exc()
        return 1

    # Load sample case files
    print("2. Loading case files...")
    input_dir = Path(args.input_dir)

    if not input_dir.exists():
        print(f"   ✗ Input directory not found: {input_dir}")
        return 1

    json_files = list(input_dir.glob("*.json"))

    if not json_files:
        print(f"   ✗ No JSON files found in {input_dir}")
        return 1

    cases = []
    for json_file in json_files:
        with open(json_file, 'r') as f:
            cases.append(json.load(f))

    df = pd.DataFrame(cases)
    print(f"   ✓ Loaded {len(df)} case files")
    print()

    # Show sample data
    print("3. Sample offense types from case files:")
    print("-" * 60)
    for idx, row in df.head(5).iterrows():
        print(f"   Case {idx + 1}:")
        print(f"     Primary: {row['primary_offense_type']}")
        print(f"     Instrumental: {row['instrumental_offense_types']}")
    print()

    # Vectorize the offenses
    print("4. Vectorizing offense types...")
    try:
        vectorized_df = vectorizer.vectorize_batch(
            df,
            primary_col='primary_offense_type',
            instrumental_col='instrumental_offense_types',
            handle_unknown='warn'
        )
        print(f"   ✓ Vectorization complete")
        print(f"   ✓ Original columns: {df.shape[1]}")
        print(f"   ✓ Vectorized columns: {vectorized_df.shape[1]}")
        print(f"   ✓ Features added: {vectorized_df.shape[1] - df.shape[1]}")
        print()
    except Exception as e:
        print(f"   ✗ Vectorization failed: {e}")
        import traceback
        traceback.print_exc()
        return 1

    # Show statistics
    print("5. Offense Category Statistics:")
    print("-" * 60)
    stats = vectorizer.get_statistics(vectorized_df)

    print(f"   Total cases: {stats['total_cases']}")
    print(f"   Primary Category A: {stats['primary_category_A_count']}")
    print(f"   Primary Category B: {stats['primary_category_B_count']}")
    print(f"   Instrumental Category A: {stats['instrumental_category_A_count']}")
    print(f"   Instrumental Category B: {stats['instrumental_category_B_count']}")
    print(f"   Cases with instrumental offenses: {stats['cases_with_instrumental_offenses']}")
    print()

    # Show sample vectorized data
    if args.verbose:
        print("6. Sample Vectorized Data (first case, non-zero features):")
        print("-" * 60)

        # Get first row
        first_row = vectorized_df.iloc[0]

        # Get offense feature columns
        offense_cols = [col for col in vectorized_df.columns
                       if col.startswith(('primary_offense_', 'instrumental_offense_'))]

        # Show non-zero features
        for col in offense_cols:
            try:
                if pd.notna(first_row[col]) and first_row[col] > 0:
                    offense_type = 'Primary' if col.startswith('primary_') else 'Instrumental'
                    offense_name = col.replace('primary_offense_', '').replace('instrumental_offense_', '')
                    print(f"   {offense_type}: {offense_name} = {first_row[col]}")
            except (TypeError, ValueError):
                # Skip non-numeric columns
                continue

        print()

    # Save output if requested
    if args.output:
        print("7. Saving vectorized data...")
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            # Save only the offense features
            offense_features = [col for col in vectorized_df.columns
                               if col.startswith(('incident_case_id',
                                                'primary_offense_',
                                                'instrumental_offense_'))]

            output_df = vectorized_df[offense_features]
            output_df.to_csv(output_path, index=False)

            print(f"   ✓ Saved to: {output_path}")
            print(f"   ✓ Rows: {len(output_df)}")
            print(f"   ✓ Columns: {len(output_df.columns)}")
        except Exception as e:
            print(f"   ✗ Failed to save: {e}")

    print()
    print("="*60)
    print("DEMONSTRATION COMPLETE")
    print("="*60)

    return 0


if __name__ == "__main__":
    # Set UTF-8 encoding for Windows
    if sys.platform == 'win32':
        import codecs
        sys.stdout = codecs.getwriter('utf-8')(sys.stdout.buffer, 'strict')
        sys.stderr = codecs.getwriter('utf-8')(sys.stderr.buffer, 'strict')

    sys.exit(main())
