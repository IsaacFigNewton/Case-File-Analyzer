import os
import sys
from pathlib import Path
import pandas as pd

# Add src directory to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.casefile_parser.postprocessing.triplet_parser.CrimeReportNormalizer import CrimeReportNormalizer

filename = "crime-report-100_relationships"

def demonstrate_normalization():
    """Demonstrate the normalization process"""
    
    # Use absolute paths relative to project root
    schema_path = PROJECT_ROOT / "src" / "casefile_parser" / "parsing_schemas" / "triplet_parser" / "CaseFileSchema.csv"
    sample_path = PROJECT_ROOT / "samples" / "parsed" / f"{filename}.csv"
    
    # Load your data
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    if not sample_path.exists():
        raise FileNotFoundError(f"Sample file not found: {sample_path}")
        
    schema_df = pd.read_csv(schema_path)
    sample_df = pd.read_csv(sample_path)
    
    # Initialize normalizer
    normalizer = CrimeReportNormalizer(schema_df)
    
    # Example normalization
    examples = [
        ('Surveillance Footage Investigation', 'hasFrame', 'Approaching Building'),
        ('Case 2023', 'hasEnvironmentType', 'Apartment Complex'),
        ('Case 2023', 'hasSuspect', 'Hooded Suspect'),
        ('Hooded Suspect', 'hasTool', 'Prying Tool')
    ]
    
    print("Normalization Examples:\n")
    for source, relation, target in examples:
        print(f"Original: ({source}, {relation}, {target})")
        normalized = normalizer.normalize_triple(source, relation, target)
        print("Normalized:")
        for triple in normalized:
            print(f"  {triple.to_tuple()}")
        print()
    
    # Normalize entire dataset
    normalized_df = normalizer.normalize_dataset(sample_df)
    
    print(f"\nOriginal triples: {len(sample_df)}")
    print(f"Normalized triples: {len(normalized_df)}")
    print(f"Expansion ratio: {len(normalized_df) / len(sample_df):.2f}x")
    
    # Save normalized data
    output_path = Path.cwd() / f"{filename}_normalized.csv"
    normalized_df.to_csv(output_path, index=False)
    print(f"\nNormalized data saved to '{output_path}'")
    
    return normalized_df

if __name__ == "__main__":
    # Run demonstration
    normalized_df = demonstrate_normalization()
    
    # Show sample of normalized data
    print("\nSample normalized triples:")
    print(normalized_df.head(20))