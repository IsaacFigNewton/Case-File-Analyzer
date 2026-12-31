"""
Test suite for CaseFileManager and its storage backends.
Covers CSV edge-list and JSON case file loading and storage.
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
from casefile_parser.parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed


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

    def test_local_storage_json_written_once(self):
        """A dict is serialized to JSON once, and a JSON string is written unchanged."""
        with tempfile.TemporaryDirectory() as temp_dir:
            backend = LocalStorageBackend(temp_dir)

            backend.write_file("from_dict.json", {"a": 1}, "application/json")
            backend.write_file("from_str.json", '{"a": 1}', "application/json")

            assert json.loads(backend.read_file("from_dict.json")) == {"a": 1}
            assert json.loads(backend.read_file("from_str.json")) == {"a": 1}
    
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
        
        # Mock the list_objects_v2 paginator: keys split over two pages
        paginator = mock_s3_client.get_paginator.return_value
        paginator.paginate.side_effect = lambda **kwargs: iter([
            {'Contents': [{'Key': 'test_dir/file1.json'}, {'Key': 'test_dir/file1.csv'}]},
            {'Contents': [{'Key': 'test_dir/file2.json'}]},
        ])

        # Test file listing
        json_files = backend.list_files("test_dir", "json")
        csv_files = backend.list_files("test_dir", "csv")

        assert json_files == ['test_dir/file1.json', 'test_dir/file2.json']
        assert csv_files == ['test_dir/file1.csv']
        mock_s3_client.get_paginator.assert_called_with("list_objects_v2")
        # one paginated listing per call (once for json, once for csv)
        assert paginator.paginate.call_count == 2
        paginator.paginate.assert_called_with(Bucket=bucket_name, Prefix="test_dir")
        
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


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


class TestCaseFileManagerCSV:
    """CSV edge-list loading and storage."""

    def test_csv_loading(self):
        """Unparsed .txt files load into a DataFrame; parsed .csv edge lists get a filename column."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                in_dir="crime-reports/",
                out_dir="crime-reports/parsed/",
                in_file_ext="txt",
                out_file_ext="csv",
            )
            root = Path(temp_dir)
            _write(root / "crime-reports" / "new_case.txt", "This is a test crime report.")
            _write(root / "crime-reports" / "done_case.txt", "Already parsed.")
            (root / "crime-reports" / "parsed").mkdir()
            pd.DataFrame({
                "source": ["John Doe", "Jane Smith"],
                "target": ["Bank", "Car"],
                "relation": ["robbed", "stole"],
            }).to_csv(root / "crime-reports" / "parsed" / "done_case.csv", index=False)

            unparsed_df, parsed_df = manager.load_casefiles(sample_size=10, fmt=pd.DataFrame)

            # done_case already has a parsed file, so only new_case is unparsed
            assert list(unparsed_df["filename"]) == ["new_case"]
            assert unparsed_df.iloc[0]["contents"] == "This is a test crime report."

            assert len(parsed_df) == 2
            assert set(parsed_df["filename"]) == {"done_case"}
            assert list(parsed_df["source"]) == ["John Doe", "Jane Smith"]

    def test_csv_storage(self):
        """A DataFrame is split into one .csv per filename, without the filename column."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                out_dir="crime-reports/parsed/",
                out_file_ext="csv",
            )
            manager.store_casefiles(pd.DataFrame({
                "filename": ["case1", "case1", "case2"],
                "source": ["A", "B", "C"],
                "target": ["D", "E", "F"],
                "relation": ["rel1", "rel2", "rel3"],
            }))

            output_path = Path(temp_dir) / "crime-reports" / "parsed"
            case1_df = pd.read_csv(output_path / "case1.csv")
            case2_df = pd.read_csv(output_path / "case2.csv")

            assert list(case1_df["source"]) == ["A", "B"]
            assert list(case2_df["source"]) == ["C"]
            assert "filename" not in case1_df.columns


class TestCaseFileManagerJSON:
    """JSON case file loading and storage."""

    @staticmethod
    def _manager(temp_dir: str) -> CaseFileManager:
        return CaseFileManager(
            dataset_path=temp_dir,
            in_dir="crime-reports/",
            out_dir="crime-reports/parsed/",
            in_file_ext="txt",
            out_file_ext="json",
        )

    def test_json_loading_as_casefile_parsed(self):
        """Parsed .json files load as validated CaseFileParsed instances."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = self._manager(temp_dir)
            root = Path(temp_dir)
            _write(root / "crime-reports" / "unparsed.txt", "Raw report text")
            _write(root / "crime-reports" / "parsed" / "parsed.json",
                   json.dumps({"incident_case_id": "2023-002"}))

            unparsed_df, parsed_files = manager.load_casefiles(fmt=CaseFileParsed)

            assert list(unparsed_df["filename"]) == ["unparsed"]
            assert len(parsed_files) == 1
            assert isinstance(parsed_files[0], CaseFileParsed)
            assert parsed_files[0].incident_case_id == "2023-002"

    def test_json_loading_as_dataframe(self):
        """fmt=pd.DataFrame flattens each parsed file into a row with a filename column."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = self._manager(temp_dir)
            _write(Path(temp_dir) / "crime-reports" / "parsed" / "parsed.json",
                   json.dumps({"incident_case_id": "2023-002"}))

            _, parsed_df = manager.load_casefiles(fmt=pd.DataFrame)

            assert list(parsed_df["filename"]) == ["parsed"]
            assert parsed_df.iloc[0]["incident_case_id"] == "2023-002"

    def test_json_storage(self):
        """Each dict is written to <filename>.json, encoded once, without its filename key."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = self._manager(temp_dir)
            manager.store_casefiles([
                {"filename": "case1", "incident_case_id": "2023-001"},
                {"filename": "case2", "incident_case_id": "2023-002"},
            ])

            output_path = Path(temp_dir) / "crime-reports" / "parsed"
            case1_data = json.loads((output_path / "case1.json").read_text(encoding="utf-8"))

            assert (output_path / "case2.json").exists()
            assert case1_data["incident_case_id"] == "2023-001"
            assert "filename" not in case1_data

    def test_json_store_then_load_round_trip(self):
        """Stored case files load back with the same contents."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = self._manager(temp_dir)
            manager.store_casefiles([{"filename": "case1", "incident_case_id": "2023-001"}])

            _, parsed_files = manager.load_casefiles(fmt=CaseFileParsed)

            assert [c.incident_case_id for c in parsed_files] == ["2023-001"]


class TestCaseFileManagerErrorHandling:
    """Error handling and edge cases."""

    def test_invalid_json_parsed_file(self):
        """An unreadable parsed .json file yields a placeholder instead of raising."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = TestCaseFileManagerJSON._manager(temp_dir)
            _write(Path(temp_dir) / "crime-reports" / "parsed" / "invalid.json", "{ invalid json content")

            _, parsed_files = manager.load_casefiles(fmt=CaseFileParsed)
            _, parsed_df = manager.load_casefiles(fmt=pd.DataFrame)

            assert parsed_files == [CaseFileParsed()]
            assert list(parsed_df["filename"]) == ["invalid"]
            assert "error" in parsed_df.columns

    def test_invalid_fmt_is_rejected(self):
        """A parsed file requested in an unsupported fmt raises ValueError."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = TestCaseFileManagerJSON._manager(temp_dir)
            _write(Path(temp_dir) / "crime-reports" / "parsed" / "parsed.json",
                   json.dumps({"incident_case_id": "2023-002"}))

            with pytest.raises(ValueError, match="fmt argument must be"):
                manager._load_single_parsed_file("parsed", fmt=dict)

    def test_missing_filename_error(self):
        """Storage needs a filename key on every case file."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = TestCaseFileManagerJSON._manager(temp_dir)
            with pytest.raises(ValueError, match="must have 'filename' key"):
                manager.store_casefiles([{"no_filename": "test"}])

    def test_empty_directories(self):
        """Empty directories load as an empty DataFrame and an empty list."""
        with tempfile.TemporaryDirectory() as temp_dir:
            manager = CaseFileManager(
                dataset_path=temp_dir,
                in_dir="empty-dir/",
                out_dir="empty-parsed/",
                out_file_ext="json",
            )
            (Path(temp_dir) / "empty-dir").mkdir()
            (Path(temp_dir) / "empty-parsed").mkdir()

            unparsed_df, parsed_files = manager.load_casefiles(fmt=CaseFileParsed)

            assert len(unparsed_df) == 0
            assert parsed_files == []


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
