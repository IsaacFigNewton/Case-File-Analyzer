"""
Comprehensive test suite for the enhanced CaseFileManager with JSON support.
Tests both CSV and JSON functionality to ensure backward compatibility and new features.
"""

import pytest
import pandas as pd
import json
import tempfile
import os
from pathlib import Path
from unittest.mock import Mock, patch
from typing import List, Dict, Any

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from casefile_parser.storage.CaseFileManager import CaseFileManager
from casefile_parser.storage.backends.LocalStorageBackend import LocalStorageBackend
from casefile_parser.storage.backends.S3StorageBackend import S3StorageBackend

# Define missing exception classes for backward compatibility
class CaseFileValidationError(Exception):
    """Exception raised for case file validation errors."""
    pass

class CaseFileFormatError(Exception):
    """Exception raised for case file format errors."""
    pass

# Define missing enum for backward compatibility
from enum import Enum
class CaseFileFormat(Enum):
    """Enum for case file formats."""
    JSON_SCHEMA = "json"
    EDGE_LIST = "csv"

class TestStorageBackends:
    """Test storage backend implementations."""
    
    def test_local_storage_backend_basic_operations(self):
        """Test basic operations of LocalStorageBackend."""
        with tempfile.TemporaryDirectory() as temp_dir:
            backend = LocalStorageBackend(temp_dir)
            
            # Test directory creation
            test_dir = "test_dir"
            backend.ensure_directory(test_dir)
            assert (Path(temp_dir) / test_dir).exists()
            
            # Test file writing and reading
            test_content = "Hello, World!"
            test_path = f"{test_dir}/test_file.txt"
            backend.write_file(test_path, test_content, "text/plain")
            
            read_content = backend.read_file(test_path)
            assert read_content == test_content
            
            # Test file listing
            backend.write_file(f"{test_dir}/file1.json", "{}", "application/json")
            backend.write_file(f"{test_dir}/file2.json", "{}", "application/json")
            backend.write_file(f"{test_dir}/file1.csv", "header", "text/csv")
            
            json_files = backend.list_files(test_dir, "json")
            csv_files = backend.list_files(test_dir, "csv")
            
            assert len(json_files) == 2
            assert len(csv_files) == 1
            assert any("file1.json" in f for f in json_files)
            assert any("file2.json" in f for f in json_files)
    
    def test_local_storage_path_traversal_protection(self):
        """Test that LocalStorageBackend protects against path traversal."""
        with tempfile.TemporaryDirectory() as temp_dir:
            backend = LocalStorageBackend(temp_dir)
            
            # These should raise ValueError due to path traversal
            with pytest.raises(ValueError, match="Path traversal detected"):
                backend.read_file("../outside_file.txt")
            
            with pytest.raises(ValueError, match="Path traversal detected"):
                backend.write_file("../outside_file.txt", "content")
    
    def test_s3_storage_backend_mock(self):
        """Test S3StorageBackend with mocked S3 client."""
        mock_s3_client = Mock()
        bucket_name = "test-bucket"
        backend = S3StorageBackend(mock_s3_client, bucket_name)
        
        # Mock list_objects_v2 response
        mock_s3_client.list_objects_v2.return_value = {
            'Contents': [
                {'Key': 'test_dir/file1.json'},
                {'Key': 'test_dir/file2.json'},
                {'Key': 'test_dir/file1.csv'}
            ]
        }
        
        # Test file listing
        json_files = backend.list_files("test_dir", "json")
        csv_files = backend.list_files("test_dir", "csv")
        
        assert len(json_files) == 2
        assert len(csv_files) == 1
        # list_objects_v2 called twice (once for json, once for csv)
        assert mock_s3_client.list_objects_v2.call_count == 2
        
        # Mock get_object response
        mock_s3_client.get_object.return_value = {
            'Body': Mock(read=Mock(return_value=b'{"test": "data"}'))
        }
        
        # Test file reading
        content = backend.read_file("test_dir/file1.json")
        assert content == '{"test": "data"}'
        mock_s3_client.get_object.assert_called_with(
            Bucket=bucket_name, 
            Key="test_dir/file1.json"
        )
        
        # Test file writing
        backend.write_file("test_dir/new_file.json", '{"new": "data"}', "application/json")
        mock_s3_client.put_object.assert_called_with(
            Bucket=bucket_name,
            Key="test_dir/new_file.json",
            Body='{"new": "data"}',
            ContentType="application/json"
        )


class TestCaseFileManagerBackwardCompatibility:
    """Test that existing CSV functionality remains unchanged."""
    
    def test_csv_loading_compatibility(self):
        """Test that CSV loading still works exactly as before."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(dataset_path=temp_dir)
            
            # Create test CSV files
            in_dir = "crime-reports"
            out_dir = "crime-reports/parsed"
            
            # Create directories
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            (Path(temp_dir) / out_dir).mkdir(parents=True)
            
            # Create test input file
            test_content = "This is a test crime report."
            with open(Path(temp_dir) / in_dir / "test_case.txt", "w") as f:
                f.write(test_content)
            
            # Create test parsed file  
            test_csv_data = pd.DataFrame({
                'source': ['John Doe', 'Jane Smith'],
                'target': ['Bank', 'Car'],
                'relation': ['robbed', 'stole']
            })
            test_csv_data.to_csv(Path(temp_dir) / out_dir / "test_case.csv", index=False)
            
            # Test loading - should work exactly as before
            unparsed_df, parsed_df = manager.load_casefiles(
                in_dir=in_dir + "/",
                out_dir=out_dir + "/",
                sample_size=10
            )
            
            # Verify results
            assert len(unparsed_df) == 1
            assert unparsed_df.iloc[0]['filename'] == 'test_case'
            assert unparsed_df.iloc[0]['contents'] == test_content
            
            assert len(parsed_df) == 2
            assert 'filename' in parsed_df.columns
            assert parsed_df.iloc[0]['filename'] == 'test_case'
    
    def test_csv_storage_compatibility(self):
        """Test that CSV storage still works exactly as before."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(dataset_path=temp_dir)
            
            # Create test data to store
            test_data = pd.DataFrame({
                'filename': ['case1', 'case1', 'case2'],
                'source': ['A', 'B', 'C'],
                'target': ['D', 'E', 'F'],
                'relation': ['rel1', 'rel2', 'rel3']
            })
            
            out_dir = "crime-reports/parsed/"
            manager.store_casefiles(test_data, out_dir=out_dir)
            
            # Verify files were created
            output_path = Path(temp_dir) / "crime-reports/parsed"
            assert (output_path / "case1.csv").exists()
            assert (output_path / "case2.csv").exists()
            
            # Verify content
            case1_df = pd.read_csv(output_path / "case1.csv")
            assert len(case1_df) == 2
            assert list(case1_df['source']) == ['A', 'B']
            
            case2_df = pd.read_csv(output_path / "case2.csv")
            assert len(case2_df) == 1
            assert list(case2_df['source']) == ['C']


class TestCaseFileManagerJSONFunctionality:
    """Test new JSON functionality."""
    
    def test_json_loading_basic(self):
        """Test basic JSON file loading."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False  # Disable validation for basic test
            )
            
            in_dir = "crime-reports"
            out_dir = "crime-reports/parsed"
            
            # Create directories
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            (Path(temp_dir) / out_dir).mkdir(parents=True)
            
            # Create test JSON files
            test_unparsed = {
                "incident_case_id": "2023-001",
                "primary_offense_type": "burglary",
                "additional_notes": "Test case"
            }
            
            test_parsed = {
                "incident_case_id": "2023-002", 
                "primary_offense_type": "theft",
                "victims_and_targets": ["John Doe"],
                "suspects_and_aggressors": ["Jane Smith"]
            }
            
            with open(Path(temp_dir) / in_dir / "unparsed.json", "w") as f:
                json.dump(test_unparsed, f)
            
            with open(Path(temp_dir) / out_dir / "parsed.json", "w") as f:
                json.dump(test_parsed, f)
            
            # Test loading
            unparsed_files, parsed_files = manager.load_casefiles_json(
                in_dir=in_dir + "/",
                out_dir=out_dir + "/",
                validate_schema=False
            )
            
            # Verify results
            assert len(unparsed_files) == 1
            assert unparsed_files[0]['filename'] == 'unparsed'
            assert unparsed_files[0]['incident_case_id'] == '2023-001'
            
            assert len(parsed_files) == 1
            assert parsed_files[0]['filename'] == 'parsed'
            assert parsed_files[0]['incident_case_id'] == '2023-002'
    
    def test_json_storage_basic(self):
        """Test basic JSON file storage."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False
            )
            
            # Test data
            test_files = [
                {
                    "filename": "case1",
                    "incident_case_id": "2023-001",
                    "primary_offense_type": "burglary"
                },
                {
                    "filename": "case2",
                    "incident_case_id": "2023-002",
                    "primary_offense_type": "theft"
                }
            ]
            
            out_dir = "crime-reports/parsed/"
            manager.store_casefiles_json(test_files, out_dir=out_dir, validate_schema=False)
            
            # Verify files were created
            output_path = Path(temp_dir) / "crime-reports/parsed"
            assert (output_path / "case1.json").exists()
            assert (output_path / "case2.json").exists()
            
            # Verify content
            with open(output_path / "case1.json", "r") as f:
                case1_data = json.load(f)
            assert case1_data["incident_case_id"] == "2023-001"
            assert "filename" not in case1_data  # Should be excluded from stored data
    
    def test_json_validation_errors(self):
        """Test JSON validation error handling."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False  # Start with validation disabled
            )
            
            # Enable validation and mock to raise errors
            manager.validate_json_schema = True
            def mock_validate(data):
                raise CaseFileValidationError("Mock validation error")
            
            manager._validate_casefile_json = mock_validate
            
            # Create invalid JSON file in out_dir (parsed files)
            out_dir = "crime-reports/parsed"
            (Path(temp_dir) / out_dir).mkdir(parents=True)
            
            invalid_json = {"invalid": "data"}
            with open(Path(temp_dir) / out_dir / "invalid.json", "w") as f:
                json.dump(invalid_json, f)
            
            # Test that validation error is raised when loading parsed files
            with pytest.raises(CaseFileValidationError):
                manager.load_casefiles_json(
                    in_dir="empty/",  # No unparsed files
                    out_dir=out_dir + "/",
                    validate_schema=True
                )
    
    def test_format_conversion_csv_to_json(self):
        """Test CSV to JSON format conversion."""
        manager = CaseFileManager(validate_json_schema=False)
        
        # Create test CSV data
        csv_data = pd.DataFrame({
            'filename': ['case1', 'case1', 'case2'],
            'source': ['John Doe', 'Jane Smith', 'Bob Wilson'],
            'target': ['Bank', 'Car', 'Store'],
            'relation': ['robbed', 'stole', 'robbed']
        })
        
        # Convert to JSON
        json_files = manager.csv_to_json_schema(csv_data)
        
        # Verify conversion
        assert len(json_files) == 2
        assert json_files[0]['filename'] == 'case1'
        assert json_files[0]['incident_case_id'] == 'case1'
        assert 'Converted from CSV edge list' in json_files[0]['additional_notes']
    
    def test_format_conversion_json_to_csv(self):
        """Test JSON to CSV format conversion."""
        manager = CaseFileManager(validate_json_schema=False)
        
        # Create test JSON data
        json_files = [
            {
                "filename": "case1",
                "incident_case_id": "2023-001",
                "primary_offense_type": "burglary",
                "victims_and_targets": ["John Doe"],
                "suspects_and_aggressors": ["Jane Smith"]
            },
            {
                "filename": "case2",
                "incident_case_id": "2023-002",
                "primary_offense_type": "theft",
                "victims_and_targets": ["Bob Wilson"],
                "harm_objects_stolen": [{"name": "wallet", "value": 50}]
            }
        ]
        
        # Convert to CSV
        csv_df = manager.json_schema_to_csv(json_files)
        
        # Verify conversion
        assert len(csv_df) > 0
        assert 'filename' in csv_df.columns
        assert 'source' in csv_df.columns
        assert 'target' in csv_df.columns
        assert 'relation' in csv_df.columns
        
        # Check that both cases are represented
        assert 'case1' in csv_df['filename'].values
        assert 'case2' in csv_df['filename'].values
    
    def test_auto_detection_json_preferred(self):
        """Test auto-detection with JSON preference."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False
            )
            
            in_dir = "crime-reports"
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            
            # Create both JSON and TXT files
            with open(Path(temp_dir) / in_dir / "case1.json", "w") as f:
                json.dump({"test": "json"}, f)
            
            with open(Path(temp_dir) / in_dir / "case1.txt", "w") as f:
                f.write("test txt content")
            
            # Auto-detection should prefer JSON
            result = manager.load_casefiles_auto(
                in_dir=in_dir + "/",
                preferred_format=CaseFileFormat.JSON_SCHEMA,
                validate_schema=False
            )
            
            # Should return JSON format (lists, not DataFrames)
            unparsed, parsed = result
            assert isinstance(unparsed, list)
            assert isinstance(parsed, list)
    
    def test_auto_detection_csv_fallback(self):
        """Test auto-detection with CSV fallback."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False
            )
            
            in_dir = "crime-reports"
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            
            # Create only TXT files
            with open(Path(temp_dir) / in_dir / "case1.txt", "w") as f:
                f.write("test txt content")
            
            # Auto-detection should fallback to CSV
            result = manager.load_casefiles_auto(
                in_dir=in_dir + "/",
                preferred_format=CaseFileFormat.JSON_SCHEMA
            )
            
            # Should return CSV format (DataFrames)
            unparsed, parsed = result
            assert isinstance(unparsed, pd.DataFrame)
            assert isinstance(parsed, pd.DataFrame)


class TestCaseFileManagerErrorHandling:
    """Test error handling and edge cases."""
    
    def test_invalid_json_format_error(self):
        """Test handling of invalid JSON files."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                validate_json_schema=False
            )
            
            in_dir = "crime-reports"
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            
            # Create invalid JSON file
            with open(Path(temp_dir) / in_dir / "invalid.json", "w") as f:
                f.write("{ invalid json content")
            
            # Should raise CaseFileFormatError
            with pytest.raises(CaseFileFormatError):
                manager.load_casefiles_json(in_dir=in_dir + "/")
    
    def test_missing_filename_error(self):
        """Test error handling for missing filename."""
        manager = CaseFileManager(validate_json_schema=False)
        
        # Test JSON storage without filename
        invalid_data = [{"no_filename": "test"}]
        with pytest.raises(ValueError, match="must have 'filename' key"):
            manager.store_casefiles_json(invalid_data)
        
        # Test CSV conversion without filename  
        invalid_csv = pd.DataFrame({'source': ['A'], 'target': ['B']})
        with pytest.raises(ValueError, match="must have 'filename' column"):
            manager.csv_to_json_schema(invalid_csv)
    
    def test_empty_directories(self):
        """Test handling of empty directories."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(dataset_path=temp_dir)
            
            in_dir = "empty-dir"
            out_dir = "empty-parsed"
            (Path(temp_dir) / in_dir).mkdir(parents=True)
            (Path(temp_dir) / out_dir).mkdir(parents=True)
            
            # Should handle empty directories gracefully
            unparsed, parsed = manager.load_casefiles_json(in_dir=in_dir + "/", out_dir=out_dir + "/")
            assert len(unparsed) == 0
            assert len(parsed) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])