"""
S3StorageBackend: IStorageBackend for files in an S3 bucket.

Uses a boto3 S3 client passed in by the caller. Directories are key
prefixes, so ensure_directory() does nothing.
"""
from typing import List
import logging

from ...interfaces.IStorageBackend import IStorageBackend

class S3StorageBackend(IStorageBackend):
    """S3-based storage backend."""
    
    def __init__(self, s3_client, bucket_name: str):
        super().__init__()
        self.s3_client = s3_client
        self.bucket_name = bucket_name
    
    def list_files(self, directory: str, extension: str) -> List[str]:
        """
        List keys under the directory prefix that end in .extension.

        Pages through list_objects_v2, which returns at most 1,000 keys per call.
        """
        try:
            paginator = self.s3_client.get_paginator("list_objects_v2")
            files = [
                content['Key']
                for page in paginator.paginate(Bucket=self.bucket_name, Prefix=directory)
                for content in page.get('Contents', [])
                if content['Key'].endswith(f".{extension}")
            ]
            
            self.logger.info(f"Found {len(files)} {extension} files in S3:{directory}")
            if files:
                for key in files[:3]:
                    self.logger.info(f"  {key}")
                if len(files) > 6:
                    self.logger.info(f"  ... and {len(files) - 6} more")
                    for key in files[-3:]:
                        self.logger.info(f"  {key}")
            
            return files
        except Exception as e:
            self.logger.error(f"Error listing S3 files: {e}")
            raise
    
    def read_file(self, path: str) -> str:
        """Read file from S3."""
        try:
            response = self.s3_client.get_object(
                Bucket=self.bucket_name,
                Key=path
            )
            return response['Body'].read().decode('utf-8')
        except Exception as e:
            self.logger.error(f"Error reading S3 file {path}: {e}")
            raise
    
    def _write_file(self, path: str, content: str, content_type: str = "text/plain") -> None:
        """Write file to S3."""
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=path,
                Body=content,
                ContentType=content_type
            )
            self.logger.debug(f"Wrote file to S3: {path}")
        except Exception as e:
            self.logger.error(f"Error writing S3 file {path}: {e}")
            raise
    
    def ensure_directory(self, directory: str) -> None:
        """S3 doesn't require directory creation."""
        pass