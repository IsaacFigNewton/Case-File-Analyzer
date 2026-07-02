#!/usr/bin/env python3
"""
Vectorization Demo Script

This script demonstrates the usage of the refactored vectorization pipeline
for processing case file data. It shows how to use the new modular classes
to replace the functionality previously contained in the monolithic notebook.

Usage:
    python vectorization_demo.py [--sample-size N] [--output PATH]

The script will:
1. Load case files from samples/ground_truth/
2. Process them through the vectorization pipeline
3. Display results and save output (default: TSV to samples/vectorized/)
"""

import argparse
import sys
import os
import json
import pandas as pd
from pathlib import Path
from typing import Optional, Tuple, Dict, Any

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from casefile_parser.storage.CaseFileManager import CaseFileManager
from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed
from casefile_parser.schema_maps.CaseFileMapper import CaseFileMapper
from casefile_parser.vectorization.NestedStructureFlattener import NestedStructureFlattener


def main():
    """Main demo function."""
    parser = argparse.ArgumentParser(
        description="Demonstrate the vectorization pipeline using local ground truth files",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python vectorization_demo.py
  python vectorization_demo.py --sample-size 3
  python vectorization_demo.py --output custom.tsv
  python vectorization_demo.py --input-dir samples/ground_truth --output-dir samples/vectorized
        """
    )

    parser.add_argument(
        '--sample-size', '-s',
        type=int,
        default=None,
        help="Number of case files to process (default: all files in input directory)"
    )

    parser.add_argument(
        '--output', '-o',
        type=str,
        help="Output file name (default: vectorized_casefiles.tsv in output-dir)"
    )

    parser.add_argument(
        '--input-dir',
        type=str,
        default='samples/ground_truth',
        help="Input directory containing parsed JSON files (default: samples/ground_truth)"
    )

    parser.add_argument(
        '--output-dir',
        type=str,
        default='samples/vectorized',
        help="Output directory for vectorized TSV files (default: samples/vectorized)"
    )

    parser.add_argument(
        '--preview-only',
        action='store_true',
        help="Only load and preview data without full vectorization"
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help="Enable verbose output"
    )

    args = parser.parse_args()

    try:
        # Ensure output directory exists
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        if args.verbose:
            print("Configuration:")
            print(f"  Input directory: {args.input_dir}")
            print(f"  Output directory: {args.output_dir}")
            print(f"  Sample size: {args.sample_size or 'all'}")
            print()

        if args.preview_only:
            run_preview_demo(args)
        else:
            run_full_demo(args)

    except KeyboardInterrupt:
        print("\nDemo interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"Error running demo: {e}")
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


def run_preview_demo(args):
    """Run a preview-only demo that loads data but doesn't vectorize."""
    print("Running preview demo...")
    print("Loading case files...")

    # Ensure input directory exists
    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        raise ValueError(f"Input directory does not exist: {input_dir}")

    # Load parsed case files
    manager = CaseFileManager(
        dataset_path=str(input_dir.parent),
        in_dir="",
        out_dir=input_dir.name + "/",
        in_file_ext="txt",
        out_file_ext="json"
    )

    try:
        _, parsed_instances = manager.load_casefiles(
            sample_size=args.sample_size,
            fmt=CaseFileParsed
        )
    except Exception as e:
        print(f"Error loading case files: {e}")
        print(f"Attempting to load JSON files directly from {input_dir}...")
        # Fallback: load JSON files directly
        json_files = sorted(list(input_dir.glob("*.json")))
        if args.sample_size:
            json_files = json_files[:args.sample_size]

        parsed_instances = []
        for json_file in json_files:
            with open(json_file, 'r') as f:
                data = json.load(f)
                parsed_instances.append(CaseFileParsed(**data))

    print(f"[OK] Loaded {len(parsed_instances)} parsed case files")

    if args.verbose and len(parsed_instances) > 0:
        print("\nFirst case file structure:")
        first_instance = parsed_instances[0]
        print(f"  Case Number: {first_instance.case_number}")
        print(f"  Number of Dates: {len(first_instance.dates) if first_instance.dates else 0}")
        print(f"  Number of Times: {len(first_instance.times) if first_instance.times else 0}")
        print(f"  Number of Locations: {len(first_instance.locations) if first_instance.locations else 0}")
        print(f"  Number of Agents: {len(first_instance.agents) if first_instance.agents else 0}")
        print(f"  Number of Items: {len(first_instance.items) if first_instance.items else 0}")

    print("\nPreview complete. Use without --preview-only to run full vectorization.")


def run_full_demo(args):
    """Run the complete vectorization demo using mapper pattern."""
    print("Running full vectorization demo...")

    # Ensure input directory exists
    input_dir = Path(args.input_dir)
    if not input_dir.exists():
        raise ValueError(f"Input directory does not exist: {input_dir}")

    # Step 1: Load parsed case files
    print(f"Loading case files from {input_dir}...")
    manager = CaseFileManager(
        dataset_path=str(input_dir.parent),
        in_dir="",
        out_dir=input_dir.name + "/",
        in_file_ext="txt",
        out_file_ext="json"
    )

    try:
        _, parsed_instances = manager.load_casefiles(
            sample_size=args.sample_size,
            fmt=CaseFileParsed
        )
    except Exception as e:
        print(f"Error loading case files: {e}")
        print(f"Attempting to load JSON files directly from {input_dir}...")
        # Fallback: load JSON files directly
        json_files = sorted(list(input_dir.glob("*.json")))
        if args.sample_size:
            json_files = json_files[:args.sample_size]

        parsed_instances = []
        for json_file in json_files:
            with open(json_file, 'r') as f:
                data = json.load(f)
                parsed_instances.append(CaseFileParsed(**data))

    print(f"[OK] Loaded {len(parsed_instances)} parsed case files")

    # Step 2: Map to vectorized schemas
    print("Vectorizing case files using CaseFileMapper...")
    mapper = CaseFileMapper()
    vectorized_files = [mapper(instance) for instance in parsed_instances]
    print(f"[OK] Mapped {len(vectorized_files)} case files to vectorized schemas")

    # Step 3: Flatten nested structures
    print("Flattening nested structures...")
    flattener = NestedStructureFlattener()
    flattened = [flattener(vectorized) for vectorized in vectorized_files]
    vectorized_df = pd.concat(flattened, axis=0).reset_index(drop=True)
    print(f"[OK] Flattened to DataFrame with shape {vectorized_df.shape}")

    # Create metadata
    metadata = {
        'num_case_files': len(vectorized_df),
        'num_features': len(vectorized_df.columns),
        'feature_names': list(vectorized_df.columns),
        'input_directory': str(input_dir),
        'sample_size': args.sample_size or 'all',
        'unexpected_entries': {}  # Placeholder for compatibility
    }

    # Display results
    print_results_summary(vectorized_df, metadata)

    if args.verbose:
        print_detailed_results(vectorized_df)

    # Determine output path
    if args.output:
        output_path = Path(args.output_dir) / args.output
    else:
        output_path = Path(args.output_dir) / "vectorized_casefiles.tsv"

    # Save results as TSV
    save_results_tsv(vectorized_df, metadata, output_path, args.verbose)

    # Show preview of vectorized data
    if args.verbose and len(vectorized_df) > 0:
        print(f"\nSample vectorized data (first 3 rows, first 10 columns):")
        preview_cols = vectorized_df.columns[:10]
        preview_df = vectorized_df[preview_cols].head(3)
        print(preview_df.to_string())


def print_results_summary(vectorized_df, metadata):
    """Print a summary of the vectorization results."""
    print("\n" + "="*60)
    print("VECTORIZATION RESULTS SUMMARY")
    print("="*60)

    print(f"[OK] Successfully processed {len(vectorized_df)} case files")
    print(f"[OK] Generated {len(vectorized_df.columns)} feature columns")
    print(f"[OK] Final dataset shape: {vectorized_df.shape}")

    if metadata['unexpected_entries']:
        print(f"[WARN] Found {len(metadata['unexpected_entries'])} unexpected field types")

    print(f"[OK] Memory usage: {vectorized_df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB")


def print_detailed_results(vectorized_df):
    """Print detailed results information."""
    print("\n" + "-"*40)
    print("DETAILED RESULTS")
    print("-"*40)

    # Column information
    print(f"Total columns: {len(vectorized_df.columns)}")

    # Group columns by type
    column_groups = {}
    for col in vectorized_df.columns:
        if '_angular_' in col:
            group = 'Cyclic Features'
        elif col.startswith(('dates_', 'times_')):
            group = 'Temporal Features'
        elif col.startswith('sequence_'):
            group = 'Sequence Features'
        elif col.endswith(('_count', '_present', '_length')):
            group = 'Extracted Features'
        elif 'location_' in col:
            group = 'Location Features'
        else:
            group = 'Other Features'

        if group not in column_groups:
            column_groups[group] = []
        column_groups[group].append(col)

    for group, cols in column_groups.items():
        print(f"\n{group}: {len(cols)} columns")
        if len(cols) <= 10:
            for col in cols:
                print(f"  • {col}")
        else:
            for col in cols[:5]:
                print(f"  • {col}")
            print(f"  ... and {len(cols) - 5} more")

    # Data quality info
    null_counts = vectorized_df.isnull().sum()
    high_null_cols = [col for col in vectorized_df.columns if null_counts[col] > len(vectorized_df) * 0.5]
    if high_null_cols:
        print(f"\nColumns with >50% null values: {len(high_null_cols)}")
        for col in high_null_cols[:5]:
            pct = null_counts[col] / len(vectorized_df) * 100
            print(f"  • {col}: {pct:.1f}% null")


def save_results_tsv(vectorized_df: pd.DataFrame, metadata: Dict[str, Any],
                     output_path: Path, verbose: bool):
    """Save the vectorization results as TSV with metadata."""
    try:
        # Ensure output directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Save main TSV file
        vectorized_df.to_csv(output_path, sep='\t', index=False)
        print(f"[OK] Vectorized data saved to: {output_path}")

        # Save metadata as JSON companion file
        metadata_path = output_path.with_suffix('.metadata.json')
        with open(metadata_path, 'w') as f:
            json.dump(metadata, f, indent=2, default=str)

        if verbose:
            print(f"[OK] Metadata saved to: {metadata_path}")

        # Also save a summary file
        summary_path = output_path.with_suffix('.summary.txt')
        with open(summary_path, 'w') as f:
            f.write("Vectorization Summary\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Total case files processed: {len(vectorized_df)}\n")
            f.write(f"Total features generated: {len(vectorized_df.columns)}\n")
            f.write(f"Dataset shape: {vectorized_df.shape}\n")
            f.write(f"Memory usage: {vectorized_df.memory_usage(deep=True).sum() / 1024 / 1024:.2f} MB\n\n")

            f.write("Column Names:\n")
            for i, col in enumerate(vectorized_df.columns, 1):
                f.write(f"{i:3d}. {col}\n")

            unexpected_entries = metadata.get('unexpected_entries', {})
            if unexpected_entries:
                f.write(f"\nUnexpected field types found: {len(unexpected_entries)}\n")
                # Show first 10 entries
                for field, count in list(unexpected_entries.items())[:10]:
                    f.write(f"  - {field}: {count} entries\n")

        if verbose:
            print(f"[OK] Summary saved to: {summary_path}")

    except Exception as e:
        print(f"[ERROR] Error saving results: {e}")
        if verbose:
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()