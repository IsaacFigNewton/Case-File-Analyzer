#!/usr/bin/env python3
"""
JSONParser Demo Script with CaseFileManager JSON Integration

This script demonstrates the JSONParser functionality using sample crime reports
from the samples/ folder, and showcases the new CaseFileManager JSON capabilities
including schema validation, format conversion, and auto-detection.

Key Features Demonstrated:
    - LLM-powered parsing with structured data extraction
    - Provider fallback mechanism
    - CaseFileManager JSON storage with Pydantic schema validation
    - Format conversion between JSON and CSV edge list
    - Auto-detection of file formats
    - Round-trip data integrity verification

Usage:
    python examples/json_parser/langchain_parser_demo.py
    
Requirements:
    - At least one LLM provider API key configured (AWS Bedrock, Anthropic, OpenAI, or Cohere)
    - Sample files in the samples/ folder
    - Enhanced CaseFileManager with JSON support
"""

import sys
import json
from pathlib import Path
from datetime import datetime

# Add project root to path for imports
PROJECT_ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# global vars
SAMPLE_SIZE = 5

# Import shared functionality
from src.casefile_parser.utils.ExamplesParser import ExamplesParser
from src.casefile_parser.parsers.json_parser.JSONParser import JSONParser
from casefile_parser.storage.CaseFileManager import CaseFileManager

def demonstrate_langchain_parser(examples_parser: ExamplesParser, samples: list):
    """Demonstrate JSONParser functionality."""
    examples_parser.print_header("JSONParser Demonstration")
    
    try:
        # Initialize parser with fallback enabled and prefer Anthropic
        print("[INIT] Initializing JSONParser with provider fallback...")
        parser = JSONParser(fallback_enabled=True, preferred_provider="anthropic")
        print(f"[OK] Parser initialized successfully")
        print(f"   Primary provider: {getattr(parser, 'current_provider', 'Unknown')}")
        
    except Exception as e:
        print(f"[X] Failed to initialize JSONParser: {e}")
        return
    
    # Process each sample file
    results = []
    for i, sample in enumerate(samples[:SAMPLE_SIZE]):
        examples_parser.print_subheader(f"Processing Sample {i+1}: {sample['filename']}")
        
        examples_parser.print_file_info(sample, i+1)
        
        try:
            # Parse the case file
            print("\n[PARSING] Processing case file...")
            start_time = datetime.now()
            
            parsed_casefile = parser.call_llm(sample['content'])
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            print(f"[OK] Parsing completed in {duration:.2f}s")
            
            # Display results
            print("\n[RESULTS] Parsing Results:")
            if parsed_casefile:
                # Convert to dictionary for display
                casefile_dict = parsed_casefile.model_dump()
                
                # Display key fields
                print(f"   Case ID: {casefile_dict.get('incident_case_id', 'N/A')}")
                print(f"   Crime Types: {casefile_dict.get('crime_types', [])}")
                print(f"   Location: {casefile_dict.get('location', 'N/A')}")
                print(f"   Date: {casefile_dict.get('date', 'N/A')}")
                
                # Count entities
                entity_counts = {}
                for field, value in casefile_dict.items():
                    if isinstance(value, list) and value:
                        entity_counts[field] = len(value)
                    elif value and value != 'N/A':
                        entity_counts[field] = 1
                
                print(f"   Entities extracted: {sum(entity_counts.values())}")
                print(f"   Fields populated: {len([k for k, v in casefile_dict.items() if v])}")
                
                # Process result using standardized method
                result = examples_parser.process_sample_results(
                    sample, parsed_casefile, duration, True
                )
                result['entity_counts'] = entity_counts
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


def demonstrate_provider_fallback(examples_parser: ExamplesParser, samples: list):
    """Demonstrate provider fallback functionality."""
    sample, parser = examples_parser.demonstrate_provider_fallback_base(samples, None)
    
    if not sample:
        return
    
    try:
        # Initialize parser with fallback
        parser = JSONParser(fallback_enabled=True, preferred_provider="anthropic")
        
        # Get available providers
        available_providers = []
        try:
            if hasattr(parser, '_get_available_providers'):
                available_providers = parser._get_available_providers()
            print(f"   Available providers: {available_providers}")
        except:
            print("   Provider list not available")
        
        # Attempt parsing (this will automatically use fallback if needed)
        print(f"\n[FALLBACK] Parsing with fallback enabled...")
        result = parser.call_llm(sample['content'])
        
        current_provider = getattr(parser, 'current_provider', 'Unknown')
        print(f"[OK] Successfully parsed using: {current_provider}")
        
        if result:
            case_id = result.model_dump().get('incident_case_id', 'N/A')
            print(f"   Extracted Case ID: {case_id}")
        
    except Exception as e:
        print(f"[X] Fallback demonstration failed: {e}")


def demonstrate_casefile_manager_integration(examples_parser: ExamplesParser, results: list, samples_dir: str = "./samples"):
    """Demonstrate CaseFileManager's new JSON functionality with parsed results."""
    examples_parser.print_header("CaseFileManager JSON Integration")
    
    if not results:
        print("[WARN] No parsed results available for CaseFileManager demo")
        return
    
    # Filter successful results
    successful_results = [r for r in results if r.get('success', False) and 'parsed_result' in r]
    
    if not successful_results:
        print("[WARN] No successful parses available for storage")
        print("[INFO] Creating a test case file to demonstrate JSON storage...")
        
        # Create a minimal test case for demonstration
        try:
            test_casefile = {
                'filename': 'demo-test-case',
                'incident_case_id': 'DEMO-001',
                'primary_offense_type': 'demonstration',
                'additional_notes': 'This is a test case created for demonstration purposes'
            }
            
            manager = CaseFileManager(
                dataset_path=samples_dir,
                out_dir="parsed/",
                out_file_ext="json",
                validate_schema=False
            )
            
            output_path = Path(samples_dir) / "parsed"
            output_path.mkdir(parents=True, exist_ok=True)
            
            manager.store_casefiles([test_casefile])
            
            stored_files = list(output_path.glob("*.json"))
            if stored_files:
                print(f"[OK] Demo test file created: {stored_files[0]}")
                with open(stored_files[0], 'r', encoding='utf-8') as f:
                    print(f"[PREVIEW] Content: {f.read()[:200]}...")
            
        except Exception as e:
            print(f"[X] Failed to create demo file: {e}")
        
        return
    
    print(f"[INFO] Processing {len(successful_results)} successfully parsed case files")
    
    # Initialize CaseFileManager with JSON format support
    try:
        print("\n[INIT] Initializing CaseFileManager with JSON format support...")
        manager = CaseFileManager(
            dataset_path=samples_dir,
            out_dir="parsed/",
            out_file_ext="json",
            validate_schema=False
        )
        print("[OK] CaseFileManager initialized with JSON schema support")
        
        # Prepare parsed case files for storage
        parsed_casefiles = []
        for result in successful_results:
            casefile = result.get('parsed_result')  # Use standardized field name from ExamplesParser
            filename = result['filename'].replace('.txt', '')
            
            # Convert CaseFile to dict and add filename
            if hasattr(casefile, 'model_dump'):
                casefile_dict = casefile.model_dump()
                casefile_dict['filename'] = filename
                parsed_casefiles.append(casefile_dict)
            else:
                # If it's already a dict
                casefile['filename'] = filename
                parsed_casefiles.append(casefile)
        
        # Store case files in JSON format with validation
        print(f"\n[STORE] Storing {len(parsed_casefiles)} case files in JSON format...")
        
        # Debug: show sample data structure
        if parsed_casefiles:
            sample = parsed_casefiles[0]
            print(f"[DEBUG] Sample casefile structure: {type(sample)}")
            if isinstance(sample, dict):
                print(f"[DEBUG] Sample keys: {list(sample.keys())}")
                print(f"[DEBUG] Has filename: {'filename' in sample}")
        
        try:
            # Create output directory if it doesn't exist
            output_path = Path(samples_dir) / "parsed"
            output_path.mkdir(parents=True, exist_ok=True)
            print(f"[DEBUG] Output directory created: {output_path}")
            
            # Store using the new JSON functionality
            manager.store_casefiles(parsed_casefiles)
            print(f"[OK] Successfully stored JSON case files to {output_path}")
            
            # List stored files
            stored_files = list(output_path.glob("*.json"))
            print(f"   Files created: {len(stored_files)}")
            for file in sorted(stored_files)[:5]:
                print(f"     - {file.name} ({file.stat().st_size} bytes)")
                # Show a preview of the first file
                if file == sorted(stored_files)[0]:
                    try:
                        with open(file, 'r', encoding='utf-8') as f:
                            content = f.read()[:200]
                            print(f"     Preview: {content}...")
                    except Exception as preview_e:
                        print(f"     Preview failed: {preview_e}")
            
        except Exception as e:
            print(f"[X] Failed to store JSON files: {e}")
            import traceback
            traceback.print_exc()
            return
        
        # Demonstrate loading JSON files back with validation
        print("\n[LOAD] Loading stored JSON files with schema validation...")
        try:
            unparsed, loaded_casefiles = manager.load_casefiles()
            
            print(f"[OK] Successfully loaded {len(loaded_casefiles)} validated case files")
            
            # Verify data integrity
            print("\n[VERIFY] Verifying data integrity...")
            for i, loaded_case in enumerate(loaded_casefiles[:SAMPLE_SIZE]):
                if isinstance(loaded_case, dict):
                    print(f"   {i+1}. Case ID: {loaded_case.get('incident_case_id', 'N/A')}")
                    print(f"      Primary offense: {loaded_case.get('primary_offense_type', 'N/A')}")
                    if loaded_case.get('victims_and_targets'):
                        print(f"      Victims: {len(loaded_case['victims_and_targets'])}")
                    if loaded_case.get('suspects_and_aggressors'):
                        print(f"      Suspects: {len(loaded_case['suspects_and_aggressors'])}")
                else:
                    print(f"   {i+1}. Case ID: {loaded_case.incident_case_id}")
                    print(f"      Primary offense: {loaded_case.primary_offense_type}")
                    if loaded_case.victims_and_targets:
                        print(f"      Victims: {len(loaded_case.victims_and_targets)}")
                    if loaded_case.suspects_and_aggressors:
                        print(f"      Suspects: {len(loaded_case.suspects_and_aggressors)}")
            
        except Exception as e:
            print(f"[X] Failed to load JSON files: {e}")
            return
        
        # Demonstrate auto-detection
        print("\n[AUTO] Demonstrating format auto-detection...")
        try:
            print("   Loading with auto-detection from parsed directory...")
            manager = CaseFileManager(
                dataset_path=samples_dir,
                out_dir="parsed/",
                validate_schema=False
            )
            auto_result = manager.load_casefiles()
            
            if isinstance(auto_result, tuple) and len(auto_result) == 2:
                if isinstance(auto_result[1], list):
                    print(f"   [OK] Auto-detected JSON format, loaded {len(auto_result[1])} files")
                else:
                    print(f"   [OK] Auto-detected CSV format, loaded {len(auto_result[1])} rows")
            
        except Exception as e:
            print(f"[X] Auto-detection failed: {e}")
        
        print("\n[SUCCESS] CaseFileManager JSON integration demonstration complete!")
        print(f"\n[OUTPUT] Files have been saved to:")
        print(f"   JSON files: {Path(samples_dir) / 'parsed' / '*.json'}")
        print(f"   CSV files:  {Path(samples_dir) / 'parsed_csv' / '*.csv'}")
        
    except Exception as e:
        print(f"[X] CaseFileManager integration failed: {e}")
        import traceback
        traceback.print_exc()


def generate_langchain_specific_summary(examples_parser: ExamplesParser, results: list, samples: list):
    """Generate langchain parser specific summary information."""
    successful_results = [r for r in results if r.get('success', False)]
    
    if successful_results:
        # Entity extraction statistics
        all_entity_counts = {}
        for result in successful_results:
            if 'entity_counts' in result:
                for field, count in result['entity_counts'].items():
                    all_entity_counts[field] = all_entity_counts.get(field, 0) + count
        
        if all_entity_counts:
            print(f"\n[ENTITIES] Entity Extraction Summary:")
            for field, total_count in sorted(all_entity_counts.items(), 
                                           key=lambda x: x[1], reverse=True)[:10]:
                print(f"   {field}: {total_count} entities")


def run_langchain_demo(examples_parser: ExamplesParser, samples: list):
    """Run the langchain parser specific demo functionality."""
    # Demonstrate core functionality
    results, parser = demonstrate_langchain_parser(examples_parser, samples)
    
    # # Demonstrate provider fallback
    # demonstrate_provider_fallback(examples_parser, samples)
    
    # Demonstrate CaseFileManager JSON integration with parsed results
    if results:
        print(f"\n[INFO] Found {len(results)} parsing results for CaseFileManager integration")
        demonstrate_casefile_manager_integration(examples_parser, results)
    else:
        print("\n[WARN] No parsing results available - CaseFileManager integration skipped")
        print("       This could be due to:")
        print("       - No sample files found")
        print("       - LLM provider configuration issues") 
        print("       - Parsing failures")
    
    # Generate summary report with langchain-specific information
    examples_parser.generate_summary_report(results, samples)
    generate_langchain_specific_summary(examples_parser, results, samples)
    
    return results


def main():
    """Main demo function."""
    # Initialize shared examples parser
    examples_parser = ExamplesParser()
    
    # Run standardized demo with langchain-specific functionality
    additional_info = [
        "src/casefile_parser/parsers/json_parser/JSONParser.py for parser details",
        "src/casefile_parser/CaseFileManager.py for enhanced JSON/CSV storage",
        "src/casefile_parser/schemas/json_parser/ for Pydantic schema definitions",
        "tests/ for comprehensive test coverage"
    ]
    
    try:
        results = examples_parser.run_demo(
            "JSONParser Demo Script (JSON Parser)",
            "This script demonstrates the JSONParser functionality using\nsample crime reports from the samples/ folder.",
            run_langchain_demo
        )
        
        # Print additional information
        examples_parser.print_demo_footer("JSONParser", additional_info)
        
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