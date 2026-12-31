#!/usr/bin/env python3
"""
TripletParser Demo Script

This script demonstrates the refactored TripletParser functionality using sample crime reports
from the samples/ folder. It showcases the simplified LLM-powered graph-based parsing 
capabilities including:
- Graph document extraction (nodes and relationships) using LLMGraphTransformer exclusively
- Schema-based transformations using the simplified GraphSchemaTransformer
- Provider fallback functionality
- Streamlined analysis and reporting

**UPDATED FOR REFACTORED ARCHITECTURE:**
- Uses simplified component structure (reduced from 1000+ to ~400 lines)
- LLMGraphTransformer-only processing
- Removed bloated enterprise features while maintaining core functionality
- Integrated with ExamplesParser base class for shared functionality

Usage:
    python examples/triplet_parser/triplet_parser_demo.py
    
Requirements:
    - At least one LLM provider API key configured (AWS Bedrock, Anthropic, OpenAI, or Cohere)
    - Sample files in the samples/ folder
    - CaseFileSchema.csv in src/casefile_parser/parsing_schemas/triplet_parser/ for graph schema definition
"""

import sys
from typing import List, Any, Tuple
import json
from pathlib import Path
from datetime import datetime
import pandas as pd
import os

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# global vars
SAMPLE_SIZE = 3

# Load environment variables from .env file
try:
    from dotenv import load_dotenv
    load_dotenv()
    print("[ENV] Loaded environment variables from .env file")
except ImportError:
    print("[WARN] python-dotenv not available, using system environment only")

# Import shared functionality
from src.casefile_parser.parsing_schemas.triplet_parser.types import *
from casefile_parser.storage.CaseFileManager import CaseFileManager
from src.casefile_parser.parsers.triplet_parser.TripletParser import TripletParser
from src.casefile_parser.utils.ExamplesParser import ExamplesParser


def save_relationships_csv(filename: str, rels_df: pd.DataFrame):
    """Save relationships DataFrame to CSV file using CaseFileManager output location."""
    try:
        # Create CaseFileManager instance to determine output path
        manager = CaseFileManager(dataset_path=".")
        
        # Use default output directory structure (samples/parsed/)
        out_dir = "samples/parsed/"
        
        # Ensure output directory exists
        output_dir = Path(out_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate output filename (same name as input but with .csv extension)
        base_name = Path(filename).stem  # Remove extension
        output_file = output_dir / f"{base_name}_relationships.csv"
        
        # Save DataFrame to CSV
        rels_df.to_csv(output_file, index=False)
        
        print(f"   [OK] Relationships saved to: {output_file}")
        
    except Exception as e:
        print(f"   [WARN] Failed to save relationships CSV: {e}")



def demonstrate_langchain_parser(examples_parser: ExamplesParser, samples: List) -> Tuple[List[Any], TripletParser]:
    """
    Demonstrate refactored TripletParser functionality.
    
    This demo showcases the simplified architecture that:
    - Uses LLMGraphTransformer exclusively for graph extraction
    - Removes bloated enterprise features while maintaining core functionality
    - Provides streamlined provider fallback and error handling
    """
    examples_parser.print_header("TripletParser Demonstration (Refactored Architecture)")
    
    try:
        # Initialize parser with fallback enabled and prefer Anthropic
        print("[INIT] Initializing refactored TripletParser with provider fallback...")
        # Use only the essential parameters to avoid potential interface mismatches
        parser = TripletParser()
        print(f"[OK] Parser initialized successfully")
        print(f"   Primary provider: {getattr(parser.llm_provider_manager, 'current_provider', 'Unknown')}")
        print(f"   Using LLMGraphTransformer-only architecture")
        
    except Exception as e:
        raise Exception(f"[X] Failed to initialize TripletParser: {e}")
    
    # Process each sample file
    results = []
    for i, sample in enumerate(samples[:SAMPLE_SIZE]):
        examples_parser.print_subheader(f"Processing Sample {i+1}: {sample['filename']}")
        
        examples_parser.print_file_info(sample, i+1)
        
        try:
            # Parse the case file using iterative enrichment
            print("\n[PARSING] Processing case file with iterative enrichment...")
            start_time = datetime.now()
            
            parsed_graph = parser.parse(sample['content'])
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[OK] Parsing completed in {duration:.2f}s")
            
            # Display results
            print("\n[RESULTS] Parsing Results:")
            if parsed_graph and isinstance(parsed_graph, GraphParseDocument):
                # Display graph structure
                print(f"   Nodes extracted: {len(parsed_graph.data.get('nodes', []))}")
                print(f"   Relationships extracted: {len(parsed_graph.data.get('relationships', []))}")
                
                # Display node types
                node_types = {}
                for node in parsed_graph.data.get('nodes', []):
                    if isinstance(node, dict):
                        node_types[node.get("type")] = node_types.get(node.get("type"), 0) + 1
                
                print(parsed_graph.data.get('nodes', []))
                if node_types:
                    print("   Node types:")
                    for node_type, count in node_types.items():
                        print(f"     - {node_type}: {count}")
                
                # Display relationship types
                rels_dict = {
                    "source_node": list(),
                    "relation_type": list(),
                    "target_node": list()
                }
                rel_types = dict()
                for rel in parsed_graph.data.get('relationships', []):
                    if isinstance(rel, GraphRelationship):
                        rels_dict['source_node'].append(rel.source_node)
                        rels_dict['relation_type'].append(rel.relation_type)
                        rels_dict['target_node'].append(rel.target_node)
                        rel_types[rel.relation_type] = rel_types.get(rel.relation_type, 0) + 1
                    rels_df = pd.DataFrame.from_dict(rels_dict)

                print(parsed_graph.data.get('relationships', []))
                if rel_types:
                    print("   Relationship types:")
                    for rel_type, count in rel_types.items():
                        print(f"     - {rel_type}: {count}")
                
                print(rels_df.head())
                
                # Save relationships DataFrame to CSV file
                save_relationships_csv(sample['filename'], rels_df)

                # Display metadata if available
                if parsed_graph.metadata:
                    processing_time = parsed_graph.metadata.get('processing_time')
                    provider = parsed_graph.metadata.get('provider')
                    if processing_time:
                        print(f"   Processing time: {processing_time:.2f}s")
                    if provider:
                        print(f"   Provider: {provider}")
                
                # Process result using standardized method
                result = examples_parser.process_sample_results(
                    sample, parsed_graph, duration, True
                )
                result['node_counts'] = node_types
                result['relationship_counts'] = rel_types
                results.append(result)
                
            else:
                print("[WARN] No structured data extracted")
                result = examples_parser.process_sample_results(
                    sample, None, duration, False
                )
                results.append(result)
                
        except Exception as e:
            print(f"[X] Parsing failed: {e}")
            result = examples_parser.process_sample_results(
                sample, None, 0, False, str(e)
            )
            results.append(result)
    
    return results, parser


def demonstrate_batch_processing(examples_parser: ExamplesParser, parser, samples: list):
    """Demonstrate batch processing with multiple files."""
    examples_parser.print_header("Batch Processing Demonstration")
    
    if len(samples) < 2:
        print("[WARN] Need at least 2 samples for batch processing demo")
        return
    
    # Prepare DataFrame for batch processing
    import pandas as pd
    files_data = []
    for sample in samples:
        files_data.append({
            'filename': sample['filename'],
            'contents': sample['content']
        })
    
    files_df = pd.DataFrame(files_data)
    
    try:
        print(f"[BATCH] Processing {len(files_df)} files in batch...")
        start_time = datetime.now()
        
        # Extract documents from DataFrame and call parse_batch with correct signature
        documents = files_df['contents'].tolist()
        batch_results = parser.parse_batch(documents, max_steps=2)
        
        end_time = datetime.now()
        total_duration = (end_time - start_time).total_seconds()
        
        print(f"[OK] Batch processing completed in {total_duration:.2f}s")
        print(f"   Average per file: {total_duration/len(files_df):.2f}s")
        
        # Analyze batch results
        successful_parses = sum(1 for _, row in batch_results.iterrows() if row.get('parsing_success') == True or row.get('parsing_success') == 'True')
        print(f"   Success rate: {successful_parses}/{len(batch_results)} ({successful_parses/len(batch_results)*100:.1f}%)")
        
        # Display summary of each result
        print("\n[SUMMARY] Batch Results Summary:")
        for i, (_, row) in enumerate(batch_results.iterrows()):
            sample = samples[i]
            success = row.get('parsing_success') == True or row.get('parsing_success') == 'True'
            status = "[OK] Success" if success else "[X] Failed"
            print(f"   {i+1}. {sample['filename']}: {status}")
            
            if success:
                # Try to count nodes and relationships from GraphDocument structure
                nodes_count = row.get('nodes', [])
                relationships_count = row.get('relationships', [])
                
                if isinstance(nodes_count, list):
                    print(f"      Nodes: {len(nodes_count)}")
                elif hasattr(nodes_count, '__len__'):
                    print(f"      Nodes: {len(nodes_count)}")
                    
                if isinstance(relationships_count, list):
                    print(f"      Relationships: {len(relationships_count)}")
                elif hasattr(relationships_count, '__len__'):
                    print(f"      Relationships: {len(relationships_count)}")
            else:
                error = row.get('error', 'Unknown error')
                print(f"      Error: {error}")
        
        return batch_results
        
    except Exception as e:
        print(f"[X] Batch processing failed: {e}")
        return None


def demonstrate_provider_fallback(examples_parser: ExamplesParser, samples: list):
    """Demonstrate provider fallback functionality."""
    sample, parser = examples_parser.demonstrate_provider_fallback_base(samples, None)
    
    if not sample:
        return
    
    try:
        # Initialize parser with fallback
        parser = TripletParser()
        
        # Get available providers using the new interface
        try:
            capabilities = parser.get_parsing_capabilities()
            available_providers = capabilities.get('available_providers', [])
            print(f"   Available providers: {available_providers}")
        except Exception as e:
            print(f"   Provider list not available: {e}")
        
        # Attempt parsing (this will automatically use fallback if needed)
        print(f"\n[FALLBACK] Parsing with fallback enabled...")
        result = parser.parse(sample['content'])
        
        current_provider = getattr(parser.llm_provider_manager, 'current_provider', 'Unknown')
        print(f"[OK] Successfully parsed using: {current_provider}")
        
        if result and isinstance(result, GraphParseDocument):
            print(f"   Extracted nodes: {len(result.data.get('nodes', []))}")
            print(f"   Extracted relationships: {len(result.data.get('relationships', []))}")
            if result.metadata:
                provider = result.metadata.get('provider', 'Unknown')
                print(f"   Provider used: {provider}")
        
    except Exception as e:
        print(f"[X] Fallback demonstration failed: {e}")


def generate_triplet_specific_summary(examples_parser: ExamplesParser, results: list, samples: list):
    """Generate triplet parser specific summary information."""
    successful_results = [r for r in results if r.get('success', False)]
    
    if successful_results:
        # Graph extraction statistics
        all_node_counts = {}
        all_relationship_counts = {}
        for result in successful_results:
            if 'node_counts' in result:
                for node_type, count in result['node_counts'].items():
                    all_node_counts[node_type] = all_node_counts.get(node_type, 0) + count
            if 'relationship_counts' in result:
                for rel_type, count in result['relationship_counts'].items():
                    all_relationship_counts[rel_type] = all_relationship_counts.get(rel_type, 0) + count
        
        if all_node_counts:
            print(f"\n[NODES] Node Extraction Summary:")
            for node_type, total_count in sorted(all_node_counts.items(), 
                                               key=lambda x: x[1], reverse=True)[:10]:
                print(f"   {node_type}: {total_count} nodes")
                
        if all_relationship_counts:
            print(f"\n[RELATIONSHIPS] Relationship Extraction Summary:")
            for rel_type, total_count in sorted(all_relationship_counts.items(),
                                              key=lambda x: x[1], reverse=True)[:10]:
                print(f"   {rel_type}: {total_count} relationships")


def run_triplet_demo(examples_parser: ExamplesParser, samples: List):
    """Run the triplet parser specific demo functionality."""
    # Demonstrate core functionality
    results, parser = demonstrate_langchain_parser(examples_parser, samples)
    
    # Demonstrate batch processing if we have enough samples
    if len(samples) >= 2:
        batch_results = demonstrate_batch_processing(examples_parser, parser, samples)
    
    # Demonstrate provider fallback
    demonstrate_provider_fallback(examples_parser, samples)
    
    # Generate summary report with triplet-specific information
    examples_parser.generate_summary_report(results, samples)
    generate_triplet_specific_summary(examples_parser, results, samples)
    
    return results


def main():
    """Main demo function."""
    # Initialize shared examples parser
    examples_parser = ExamplesParser()
    
    # Run standardized demo with triplet-specific functionality
    additional_info = [
        "src/casefile_parser/parsers/triplet_parser/TripletParser.py for refactored implementation details",
        "src/casefile_parser/parsers/triplet_parser/GraphSchemaTransformer.py for simplified graph transformation", 
        "src/casefile_parser/parsers/triplet_parser/ChainBuilder.py for LLMGraphTransformer chain building",
        "TODO.md for refactoring details and architecture changes",
        "tests/ for updated test suite (note: currently undergoing refactoring per TODO.md)"
    ]
    
    try:
        results = examples_parser.run_demo(
            "TripletParser Demo Script (Triplet Parser)",
            "This script demonstrates the TripletParser functionality using\nsample crime reports from the samples/ folder.",
            run_triplet_demo
        )
        
        # Print additional information
        examples_parser.print_demo_footer("TripletParser", additional_info)
        
    except Exception as e:
        print(f"\n\n[X] Demo failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[STOP] Demo interrupted by user")
    except Exception as e:
        print(f"\n\n[X] Demo failed with error: {e}")
        import traceback
        traceback.print_exc()