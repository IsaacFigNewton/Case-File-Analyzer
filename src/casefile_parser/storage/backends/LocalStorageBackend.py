"""
LocalStorageBackend: IStorageBackend for files on the local filesystem.

All paths are relative to base_path. Reads and writes are refused if a path
resolves outside base_path, and writes create parent directories as needed.
"""
from typing import List
import glob
import logging
from pathlib import Path

from ...interfaces.IStorageBackend import IStorageBackend

class LocalStorageBackend(IStorageBackend):
    """Local filesystem-based storage backend."""
    
    def __init__(self, base_path: str):
        super().__init__()
        self.base_path = Path(base_path)
    
    def list_files(self, directory: str, extension: str) -> List[str]:
        """List files in local directory with given extension."""
        try:
            search_path = self.base_path / directory / f"*.{extension}"
            files = glob.glob(str(search_path))
            
            # Convert absolute paths to relative paths for consistency
            relative_files = []
            for file_path in files:
                rel_path = Path(file_path).relative_to(self.base_path)
                relative_files.append(str(rel_path).replace("\\", "/"))
            
            self.logger.info(f"Found {len(relative_files)} {extension} files in {directory}")
            if relative_files:
                for path in relative_files[:3]:
                    self.logger.info(f"  {path}")
                if len(relative_files) > 6:
                    self.logger.info(f"  ... and {len(relative_files) - 6} more")
                    for path in relative_files[-3:]:
                        self.logger.info(f"  {path}")
            
            return relative_files
        except Exception as e:
            self.logger.error(f"Error listing local files: {e}")
            raise
    
    def read_file(self, path: str) -> str:
        """Read file from local filesystem."""
        try:
            file_path = self.base_path / path
            # Basic path traversal protection
            if not str(file_path.resolve()).startswith(str(self.base_path.resolve())):
                raise ValueError(f"Path traversal detected: {path}")
            
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            self.logger.error(f"Error reading local file {path}: {e}")
            raise
    
    def _write_file(self, path: str, content: str, content_type: str = "text/plain") -> None:
        """Write file to local filesystem."""
        try:
            file_path = self.base_path / path
            # Basic path traversal protection
            if not str(file_path.resolve()).startswith(str(self.base_path.resolve())):
                raise ValueError(f"Path traversal detected: {path}")
            
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(content)
            self.logger.debug(f"Wrote file to: {file_path}")
        except Exception as e:
            self.logger.error(f"Error writing local file {path}: {e}")
            raise
    
    def ensure_directory(self, directory: str) -> None:
        """Ensure local directory exists."""
        try:
            dir_path = self.base_path / directory
            dir_path.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            self.logger.error(f"Error creating directory {directory}: {e}")
            raise