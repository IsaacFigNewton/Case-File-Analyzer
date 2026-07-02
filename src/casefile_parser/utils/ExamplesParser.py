#!/usr/bin/env python3
"""
ExamplesParser - Shared Demo Functionality

This module provides common functionality for demo scripts across different parser implementations.
It consolidates shared utility functions, environment setup, file handling, and reporting functionality
that was previously duplicated between triplet_parser_demo.py and langchain_parser_demo.py.

Key features:
- Environment setup and provider configuration checking
- Sample file loading and management
- Common logging and output formatting
- Results processing and statistics generation
- Error analysis and reporting
- Provider fallback testing utilities

This refactoring eliminates ~200+ lines of duplicated code while maintaining all functionality.
"""

import os
import sys
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional


class ExamplesParser:
    """
    Base class for demo script functionality providing common utilities and patterns
    shared across different parser implementations.
    """
    
    def __init__(self, samples_dir: str = "./samples"):
        """
        Initialize the ExamplesParser.
        
        Args:
            samples_dir: Directory containing sample files to process
        """
        self.samples_dir = samples_dir
        self.logger = None
        self.samples = []
        self.results = []
        
        # Setup environment
        self._load_environment()
        self._setup_project_path()
    
    def _load_environment(self):
        """Load environment variables from .env file if available."""
        try:
            from dotenv import load_dotenv
            load_dotenv()
            print("[ENV] Loaded environment variables from .env file")
        except ImportError:
            print("[WARN] python-dotenv not available, using system environment only")
    
    def _setup_project_path(self):
        """Add project root to Python path for imports."""
        # Updated path calculation for new location: src/casefile_parser/utils/ExamplesParser.py
        # Need to go up 3 levels: utils -> casefile_parser -> src -> project_root
        PROJECT_ROOT = Path(__file__).parent.parent.parent.parent
        sys.path.insert(0, str(PROJECT_ROOT))
    
    def setup_logging(self):
        """Configure logging for the demo."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        self.logger = logging.getLogger(__name__)
        return self.logger
    
    def print_header(self, title: str, char: str = "=", width: int = 70):
        """Print a formatted header."""
        print(f"\n{char * width}")
        print(f" {title}")
        print(f"{char * width}")
    
    def print_subheader(self, title: str, char: str = "-", width: int = 50):
        """Print a formatted subheader."""
        print(f"\n{char * width}")
        print(f" {title}")
        print(f"{char * width}")
    
    def check_provider_setup(self) -> bool:
        """Check which LLM providers are available."""
        self.print_subheader("LLM Provider Configuration Check")
        
        providers = {
            "AWS Bedrock": ["AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"],
            "Anthropic": ["ANTHROPIC_API_KEY"],
            "OpenAI": ["OPENAI_API_KEY"],
            "Cohere": ["COHERE_API_KEY"]
        }
        
        available_providers = []
        for provider_name, env_vars in providers.items():
            if all(os.getenv(var) for var in env_vars):
                available_providers.append(provider_name)
                print(f"[OK] {provider_name}: Configured")
            else:
                print(f"[X] {provider_name}: Missing {', '.join(env_vars)}")
        
        if not available_providers:
            print("\n[!] WARNING: No LLM providers configured!")
            print("Please set up at least one provider's API key in your environment.")
            return False
        
        print(f"\n[SUCCESS] Available providers: {', '.join(available_providers)}")
        return True
    
    def load_sample_files(self) -> List[Dict[str, Any]]:
        """Load sample crime report files."""
        self.print_subheader("Loading Sample Files")
        
        samples_path = Path(self.samples_dir)
        if not samples_path.exists():
            print(f"[X] Samples directory not found: {samples_path}")
            return []
        
        sample_files = list(samples_path.glob("crime-report-*.txt"))
        
        if not sample_files:
            print(f"[X] No crime report files found in {samples_path}")
            return []
        
        samples = []
        for file_path in sorted(sample_files):
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    content = f.read().strip()
                    samples.append({
                        'filename': file_path.name,
                        'path': file_path,
                        'content': content,
                        'size': len(content)
                    })
                    print(f"[OK] Loaded: {file_path.name} ({len(content)} chars)")
            except Exception as e:
                print(f"[X] Failed to load {file_path.name}: {e}")
        
        print(f"\n[INFO] Total samples loaded: {len(samples)}")
        self.samples = samples
        return samples
    
    def generate_summary_report(self, results: List[Dict[str, Any]], samples: List[Dict[str, Any]]):
        """Generate a comprehensive summary report."""
        self.print_header("Summary Report")
        
        # Basic statistics
        total_samples = len(samples)
        successful_parses = sum(1 for r in results if r.get('success', False))
        total_chars = sum(s['size'] for s in samples)
        
        print(f"[STATS] Processing Statistics:")
        print(f"   Total samples processed: {total_samples}")
        print(f"   Successful parses: {successful_parses}")
        if total_samples > 0:
            print(f"   Success rate: {successful_parses/total_samples*100:.1f}%")
        print(f"   Total characters processed: {total_chars:,}")
        
        if successful_parses > 0:
            # Performance statistics
            successful_results = [r for r in results if r.get('success', False)]
            durations = [r['duration'] for r in successful_results if 'duration' in r]
            
            if durations:
                avg_duration = sum(durations) / len(durations)
                min_duration = min(durations)
                max_duration = max(durations)
                
                print(f"\n[PERF] Performance Metrics:")
                print(f"   Average parsing time: {avg_duration:.2f}s")
                print(f"   Fastest parse: {min_duration:.2f}s")
                print(f"   Slowest parse: {max_duration:.2f}s")
        
        # Error analysis
        failed_results = [r for r in results if not r.get('success', False)]
        if failed_results:
            print(f"\n[ERRORS] Error Analysis:")
            error_types = {}
            for result in failed_results:
                if 'error' in result:
                    error_msg = result['error']
                    # Categorize errors
                    if "API" in error_msg or "provider" in error_msg.lower():
                        error_types['Provider/API'] = error_types.get('Provider/API', 0) + 1
                    elif "timeout" in error_msg.lower():
                        error_types['Timeout'] = error_types.get('Timeout', 0) + 1
                    else:
                        error_types['Other'] = error_types.get('Other', 0) + 1
            
            for error_type, count in error_types.items():
                print(f"   {error_type}: {count} occurrences")
    
    def demonstrate_provider_fallback_base(self, samples: List[Dict[str, Any]], parser_instance):
        """
        Base functionality for provider fallback demonstration.
        To be extended by specific parser implementations.
        """
        self.print_header("Provider Fallback Demonstration")
        
        if not samples:
            return
        
        sample = samples[0]  # Use first sample
        
        print("[TEST] Testing provider fallback mechanism...")
        print("   (This simulates what happens when primary provider fails)")
        
        return sample, parser_instance
    
    def print_demo_header(self, title: str, description: str):
        """Print standardized demo header."""
        self.print_header(title, "=", 70)
        print(description)
        print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    def print_demo_footer(self, parser_type: str, additional_info: List[str] = None):
        """Print standardized demo footer."""
        self.print_header("Demo Complete", "=", 70)
        print(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("\nFor more information, see:")
        print("- README.md for setup instructions")
        
        if additional_info:
            for info in additional_info:
                print(f"- {info}")
    
    def process_sample_results(self, sample: Dict[str, Any], parsed_result: Any, 
                             duration: float, success: bool, error: str = None) -> Dict[str, Any]:
        """
        Process and format sample parsing results in a standardized way.
        
        Args:
            sample: Sample file information
            parsed_result: Parser-specific result object
            duration: Processing duration in seconds
            success: Whether parsing was successful
            error: Error message if parsing failed
            
        Returns:
            Standardized result dictionary
        """
        result = {
            'filename': sample['filename'],
            'duration': duration,
            'success': success
        }
        
        if success and parsed_result:
            result['parsed_result'] = parsed_result
        
        if error:
            result['error'] = error
            
        return result
    
    def print_file_info(self, sample: Dict[str, Any], index: int):
        """Print standardized file processing information."""
        print(f"[FILE] {sample['filename']}")
        print(f"[SIZE] {sample['size']} characters")
        print(f"[PREVIEW] First 200 chars: {sample['content'][:200]}...")
    
    def run_demo(self, demo_title: str, demo_description: str, parser_specific_demo_func):
        """
        Run a complete demo with standardized setup and teardown.
        
        Args:
            demo_title: Title for the demo
            demo_description: Description of what the demo shows  
            parser_specific_demo_func: Parser-specific demo function to execute
        """
        logger = self.setup_logging()
        
        self.print_demo_header(demo_title, demo_description)
        
        # Check provider setup
        if not self.check_provider_setup():
            print("\n[X] Demo cannot continue without LLM provider configuration.")
            print("Please configure at least one provider and try again.")
            return
        
        # Load sample files
        samples = self.load_sample_files()
        if not samples:
            print("\n[X] Demo cannot continue without sample files.")
            return
        
        # Run parser-specific demo
        try:
            results = parser_specific_demo_func(self, samples)
            return results
            
        except Exception as e:
            print(f"\n[X] Demo failed with error: {e}")
            import traceback
            traceback.print_exc()
            return None