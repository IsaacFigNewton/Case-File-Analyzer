"""
IStorageBackend: abstract base class for where case files are read from and
written to (the local filesystem or S3).

Subclasses implement list_files(), read_file(), _write_file() and
ensure_directory(). The base class provides the shared parts: parsing and
validating JSON contents against the CaseFileParsed schema, reading CSV edge
lists (their validation is still a TODO), and serializing a str, dict or
DataFrame to text/plain, JSON or CSV before writing.

Also defines CaseFileValidationError and CaseFileFormatError.
"""
from typing import List, Optional, Dict
from abc import ABC, abstractmethod
import io
import logging

import json
import pandas as pd
import numpy as np
from pydantic import ValidationError

from ..parsing_schemas.json_parser import CaseFileParsed

class CaseFileValidationError(Exception):
    """Raised when case file fails schema validation."""
    pass

class CaseFileFormatError(Exception):
    """Raised when case file format is unsupported or malformed."""
    pass


class IStorageBackend(ABC):
    """Abstract base class for storage backends."""
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    # TODO: FINISH
    def _validate_casefile_csv(self, data: pd.DataFrame) -> Optional[pd.DataFrame]:
        """TODO: Validate CSV edge list data against CaseFileParsed-based edge list schema."""
        return data


    def _validate_casefile_json(self, data: Dict) -> Optional[CaseFileParsed]:
        """Validate JSON data against CaseFileParsed schema."""
        try:
            return CaseFileParsed(**data)
        except ValidationError as e:
            error_msg = f"JSON schema validation failed: {e}"
            self.logger.error(error_msg)
            raise CaseFileValidationError(error_msg) from e
        except Exception as e:
            error_msg = f"Unexpected error during JSON validation: {e}"
            self.logger.error(error_msg)
            raise CaseFileValidationError(error_msg) from e 
    
    
    def _txt_to_fmt(self, data: str | dict | pd.DataFrame, content_type: str = "application/json") -> str:
        # A string is already serialized: write it unchanged rather than encoding it again
        if isinstance(data, str):
            return data

        match content_type:

            case "text/plain":
                return str(data)
            
            case "application/json":
                if type(data) == pd.DataFrame:
                    data = data.to_dict('records')[0]
                return json.dumps(
                    data,
                    indent=2,
                    ensure_ascii=False
                )
            
            case "text/csv":
                return pd.DataFrame(data).to_csv(index=False)
        
        raise NotImplementedError(f"Data extraction functionality missing for: {type(data)}")


    @abstractmethod
    def list_files(self, directory: str, extension: str) -> List[str]:
        """List files in directory with given extension."""
        pass
    
    
    @abstractmethod
    def read_file(self, path: str) -> str:
        """Read file content as string."""
        pass
    
    
    def _read_file_csv(self,
            contents: str,
            filename: str
        ) -> pd.DataFrame:
        """Parse CSV edge list format."""
        try:
            data_df = pd.read_csv(io.StringIO(contents))
        except Exception as e:
            self.logger.error(f"Invalid CSV in {contents}: {e}")
            return pd.DataFrame.from_dict({"filename": [filename], "error": [str(e)]})
        
        try:
            # validate the edge list against the schemas
            self._validate_casefile_csv(data_df)
            data_df['filename'] = filename
            return data_df
        except Exception as e:
            self.logger.error(f"Invalid CSV in {contents}: {e}")
            return pd.DataFrame.from_dict({"filename": [filename], "error": [str(e)]})
        


    def _read_file_json(self, contents: str) -> Optional[CaseFileParsed]:
        """Parse JSON format with optional validation."""
        try:
            data = json.loads(contents)
        except json.JSONDecodeError as e:
            self.logger.error(f"Invalid JSON in {contents}: {e}")
            return None
        
        try:
            # validate the json against the schema before getting the dataframe version
            return self._validate_casefile_json(data)
        except Exception as e:
            self.logger.error(f"Invalid JSON in {contents}: {e}")
            return None


    def write_file(self, path: str, content: str | dict | pd.DataFrame, content_type: str = "text/plain") -> None:
        """Reformat a dict, dataframe, or string as needed, then write content to file."""
        content = self._txt_to_fmt(content, content_type)
        self._write_file(path, content, content_type)
    
    @abstractmethod
    def _write_file(self, path: str, content: str, content_type: str) -> None:
        """Write content to file."""
        pass
    
    @abstractmethod
    def ensure_directory(self, directory: str) -> None:
        """Ensure directory exists."""
        pass