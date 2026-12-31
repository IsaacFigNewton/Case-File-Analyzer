"""
CaseFileManager: loads and stores case files in a local directory or an S3
bucket.

It picks LocalStorageBackend or S3StorageBackend depending on whether an S3
client is given. load_casefiles() returns raw case files from in_dir that have
not been parsed yet (up to sample_size) together with every parsed file in
out_dir. Parsed files can be returned as strings, CaseFileParsed instances or
a DataFrame, and are read as JSON (validated against CaseFileParsed) or as CSV
edge lists. store_casefiles() writes parsed results back to out_dir.
"""
from typing import List, Tuple, Optional, Any, Dict, Union
from enum import Enum
import logging
import io

import json
from pydantic import ValidationError
import pandas as pd

from .backends.S3StorageBackend import S3StorageBackend
from .backends.LocalStorageBackend import LocalStorageBackend

from ..parsing_schemas.json_parser.CaseFileParsed import CaseFileParsed


# keys are the schema format, values are the expected file extension
SUPPORTED_FORMATS = {
    "JSON": "json",
    "EDGE_LIST": "csv"
}



class CaseFileManager:
    """
    A class for managing case file operations including loading and storing
    case files from local directories or AWS S3.
    
    Now supports both CSV edge-list format and JSON format with Pydantic schema validation.
    Maintains 100% backward compatibility with existing CSV functionality.
    """
    
    def __init__(self,
            dataset_path: str = "dxhub-spd-hackathon",
            in_dir: str = "crime-reports/",
            out_dir: str = "crime-reports/parsed/",
            in_file_ext: str = "txt",
            out_file_ext: str = "json",
            s3_client: Optional[Any] = None
        ):
        """
        Initialize the CaseFileManager.
        
        Args:
            dataset_path: S3 bucket name or local directory path
            in_dir: Directory of unparsed case files, relative to dataset_path
            out_dir: Directory of parsed case files, relative to dataset_path
            in_file_ext: Extension of unparsed case files
            out_file_ext: Extension of parsed case files: "json" or "csv"
            s3_client: boto3 S3 client instance for S3 operations
        """
        self.dataset_path = dataset_path
        self.in_dir = in_dir
        self.out_dir = out_dir
        self.in_file_ext = in_file_ext.lower()
        self.out_file_ext = out_file_ext.lower()

        self.s3_client = s3_client
        self.logger = logging.getLogger(__name__)
        
        # Initialize storage backend
        if s3_client:
            self.storage = S3StorageBackend(s3_client, dataset_path)
        else:
            self.storage = LocalStorageBackend(dataset_path)
    
    def _get_filename_no_ext(self,
            key: str,
            ext: str
        ) -> str:
        """Extract filename without extension from a file path or key."""
        return key.split("/")[-1].replace(f".{ext}", "")
    
    def _detect_format(self, file_path: str, content: Optional[str] = None) -> str:
        """Detect case file format based on extension and optionally content."""
        file_path_ending = file_path.lower().split(".")[-1]
        if file_path_ending in SUPPORTED_FORMATS.values():
            return file_path_ending
        
        if content:
            # Try to parse as JSON first
            try:
                json.loads(content)
                return SUPPORTED_FORMATS["JSON"]
            except json.JSONDecodeError:
                # Assume CSV if JSON parsing fails
                return SUPPORTED_FORMATS["EDGE_LIST"]
        
        # if invalid file extension
        raise ValueError(f"Invalid file format: {file_path_ending} for {file_path}")
    
    def _get_filenames_no_ext(self,
            directory: str,
            file_extension: str
        ) -> List[str]:
        """
        Get filenames without extensions from storage backend.
        
        Args:
            directory: Storage directory path
            file_extension: File extension to filter by
            
        Returns:
            List of filenames without extensions
        """
        try:
            files = self.storage.list_files(directory, file_extension)
            return [self._get_filename_no_ext(file_path, file_extension) for file_path in files]
        except Exception as e:
            self.logger.error(f"Error getting filenames from {directory}: {e}")
            raise
    

    def load_casefiles(self, sample_size: int = 10, fmt:type=pd.DataFrame) -> Tuple[
            pd.DataFrame,
            List[str] | List[CaseFileParsed] | pd.DataFrame
        ]:
        """
        Load case files from S3 or local directory.

        Args:
            sample_size: Maximum number of files to retrieve for processing

        Returns:
            Tuple of (unparsed_case_files_df, parsed_case_files_df)
        """
        try:
            # Get file lists
            unparsed_filenames = self._get_unparsed_filenames(sample_size)
            parsed_filenames = self._get_filenames_no_ext(self.out_dir, self.out_file_ext)
            
            # Load unparsed files
            unparsed_df = self._load_unparsed_files(unparsed_filenames)
            
            # Load parsed files
            parsed_files = self._load_parsed_files(parsed_filenames, fmt=fmt)
            
            return unparsed_df, parsed_files
            
        except Exception as e:
            storage_type = "S3" if self.s3_client else "local directory"
            self.logger.error(f"Error loading files from {storage_type}: {e}")
            raise


    def _get_unparsed_filenames(self, sample_size: int) -> List[str]:
        """Get list of unparsed filenames (excluding already parsed ones)."""
        unparsed_all = self._get_filenames_no_ext(self.in_dir, self.in_file_ext)
        parsed_all = self._get_filenames_no_ext(self.out_dir, self.out_file_ext)
        
        # Filter out already parsed files
        unparsed_only = [f for f in unparsed_all if f not in parsed_all]
        
        self.logger.info(f"Found {len(unparsed_only)} unparsed case files")
        self.logger.info(f"Loading first {sample_size}...")
        
        return unparsed_only[:sample_size]


    def _load_unparsed_files(self, filenames: List[str]) -> pd.DataFrame:
        """Load unparsed case files into a DataFrame."""
        case_files = {
            "filename": [],
            "original_contents": [],
            "contents": []
        }
        
        for filename in filenames:
            path = f"{self.in_dir}{filename}.{self.in_file_ext}"
            contents = self.storage.read_file(path)
            
            case_files["filename"].append(filename)
            case_files["original_contents"].append(contents)
            case_files["contents"].append(contents)
        
        return pd.DataFrame.from_dict(case_files)


    def _load_parsed_files(self, filenames: List[str], fmt:type) -> List[str] | List[CaseFileParsed] | pd.DataFrame:
        """Load previously parsed files into a DataFrame."""
        self.logger.info(f"Found {len(filenames)} previously parsed case files")
        if not filenames:
            if fmt in {str, CaseFileParsed}:
                return []
            elif fmt == pd.DataFrame:
                return pd.DataFrame()
        
        parsed_files = []
        for filename in filenames:
            parsed_data = self._load_single_parsed_file(filename, fmt=fmt)
            if parsed_data is not None:
                parsed_files.append(parsed_data)
        
        self.logger.info("Loading all previously parsed case files...")
        
        if fmt == pd.DataFrame:
            return pd.concat(parsed_files, ignore_index=True, axis=0)
        return parsed_files


    def _load_single_parsed_file(self, filename: str, fmt:type) -> Optional[str | CaseFileParsed | pd.DataFrame]:
        """
        Load a single parsed file based on its format.
        
        For future vectorized KG work, will want to vectorize nodes,
           not flatten+vectorize entire structure
        """
        path = f"{self.out_dir}{filename}.{self.out_file_ext}"

        if fmt not in {str, CaseFileParsed, pd.DataFrame}:
            raise ValueError(f"fmt argument must be str | CaseFileParsed | pd.DataFrame. Received '{fmt}'")

        try:
            contents = self.storage.read_file(path)
            
            # TODO: if the parsed data is in the form of edge list data
            #   flatten the associated DAG to the CaseFileParsed JSON schema for validation
            #   (even if it results in a large number of duplicate leaves)
            if self.out_file_ext == 'csv':
                return self.storage._read_file_csv(contents, filename)
            
            elif self.out_file_ext == 'json':
                casefile_instance = self.storage._read_file_json(contents)
                
                # if file was formatted incorrectly/reading failed
                if casefile_instance is None:
                    if fmt == str:
                        return f"error for file {filename}: see logs"
                    elif fmt == CaseFileParsed:
                        return CaseFileParsed()
                    elif fmt == pd.DataFrame:
                        return pd.DataFrame.from_dict({"filename": [filename], "error": ["check logs"]})

                elif fmt == str:
                    return str(casefile_instance.model_dump_json(indent=4, ensure_ascii=True, fallback=str))
                elif fmt == pd.DataFrame:
                    data_df = pd.json_normalize(casefile_instance.model_dump())
                    data_df["filename"] = filename
                    return data_df
                return casefile_instance

            else:
                self.logger.warning(f"Unsupported file extension: {self.out_file_ext}\tSkipping {path}...")
                return None
                
        except Exception as e:
            self.logger.error(f"Error loading {path}: {e}")
            return None



    def store_casefiles(self, 
            parsed_files: Union[pd.DataFrame, List[Union[Dict, Any]]]
        ) -> None:
        """
        Store parsed case files to S3 or local directory.

        Args:
            parsed_files: DataFrame with filename and casefile contents,
                        or List of dicts/CaseFileParsed objects with filename attribute
        """
        try:
            self.storage.ensure_directory(self.out_dir)
            
            if isinstance(parsed_files, pd.DataFrame):
                self._store_dataframe_files(parsed_files)
            elif isinstance(parsed_files, list):
                self._store_list_files(parsed_files)
            else:
                raise ValueError(f"Unsupported input type: {type(parsed_files)}")
                
        except Exception as e:
            self.logger.error(f"Error storing case files: {e}")
            raise


    def _store_dataframe_files(self, df: pd.DataFrame) -> None:
        """Store files from a DataFrame based on output format."""
        if 'filename' not in df.columns:
            raise ValueError("DataFrame must have 'filename' column for storage")
        
        # Group by filename and store each file separately
        for filename, group in df.groupby('filename'):
            data_without_filename = group.drop('filename', axis=1)
            path = f"{self.out_dir}{filename}.{self.out_file_ext}"
            
            if self.out_file_ext == 'csv':
                self.storage.write_file(path, data_without_filename, content_type="text/csv")
            elif self.out_file_ext == "json":
                self.storage.write_file(path, data_without_filename, content_type="application/json")
            else:
                print(f"Invalid file extension provided for parse storage")


    def _store_list_files(self, files_list: List[Union[Dict, Any]]) -> None:
        """Store files from a list of dictionaries or CaseFileParsed objects."""
        for casefile in files_list:
            filename, data = self._extract_filename_and_data(casefile)
            path = f"{self.out_dir}{filename}.{self.out_file_ext}"
            
            # Validate if required
            if not self.storage._validate_casefile_json(data):
                self.logger.error(f"Casefile does not match schema: {filename}")
                # raise ValidationError(f"Casefile does not match schema: {filename}")
            
            self.storage.write_file(path, data, "application/json")


    def _extract_filename_and_data(self, casefile: Union[Dict, Any]) -> tuple[str, dict]:
        """Extract filename and data from a casefile object or dictionary."""
        if isinstance(casefile, dict):
            filename = casefile.get("filename")
            if not filename:
                raise ValueError("Dictionary must have 'filename' key for storage")
            
            # Remove filename from data to store
            data = {k: v for k, v in casefile.items() if k != "filename"}
            
        elif hasattr(casefile, 'model_dump'):  # Pydantic model
            filename = getattr(casefile, 'filename', None)
            if not filename:
                raise ValueError("CaseFileParsed object must have 'filename' attribute for storage")
            
            # Convert to dict and exclude filename
            data = casefile.model_dump(exclude={'filename'})
            
        else:
            raise ValueError(f"Unsupported casefile type: {type(casefile)}")
        
        return filename, data