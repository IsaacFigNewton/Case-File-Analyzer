"""
Puts the embedding model where casefile_parser's EmbeddingModel looks for it.

The model (about 90 MB) is not in the zip. deploy.ps1 uploads it to S3 as a
flat folder (config.json, model.onnx, special_tokens_map.json,
tokenizer.json, tokenizer_config.json), and ensure_model() copies that folder
from s3://EMBEDDING_MODEL_BUCKET/EMBEDDING_MODEL_PREFIX into
EMBEDDING_MODEL_PATH (under /tmp) once per container. EmbeddingModel reads
EMBEDDING_MODEL_PATH when it first loads, so call this before anything
encodes text: the parsing schemas' serializers and the vectorization mappers.

The copy goes to a temporary folder that is renamed into place once complete,
so a container killed mid-download never leaves a partial model behind.
"""
import os
from pathlib import Path
import shutil
import tempfile
from typing import Any, Optional

import boto3

from .log import get_logger

REQUIRED_FILES = ("model.onnx", "tokenizer.json", "config.json")
COMPLETE_MARKER = ".complete"

logger = get_logger(__name__)


def ensure_model(s3_client: Optional[Any] = None) -> Optional[Path]:
    """
    Copy the model from S3 into EMBEDDING_MODEL_PATH unless it is already there.

    Returns the model folder, or None when the S3 location isn't configured
    (local runs, where fastembed uses its own cache).
    """
    target_env = os.environ.get("EMBEDDING_MODEL_PATH")
    bucket = os.environ.get("EMBEDDING_MODEL_BUCKET")
    prefix = os.environ.get("EMBEDDING_MODEL_PREFIX")
    if not (target_env and bucket and prefix):
        return None

    target = Path(target_env)
    if (target / COMPLETE_MARKER).exists():
        return target

    if not prefix.endswith("/"):
        prefix += "/"
    s3 = s3_client or boto3.client("s3")
    keys = [
        obj["Key"]
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
        for obj in page.get("Contents", [])
        if not obj["Key"].endswith("/")
    ]
    names = {key[len(prefix):] for key in keys}
    missing = [name for name in REQUIRED_FILES if name not in names]
    if missing:
        raise RuntimeError(
            f"embedding model incomplete at s3://{bucket}/{prefix}: missing {', '.join(missing)} "
            "(deploy.ps1 uploads it; rerun it without -SkipModelUpload)"
        )

    target.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f"{target.name}.partial-", dir=target.parent))
    try:
        for key in keys:
            destination = staging / key[len(prefix):]
            destination.parent.mkdir(parents=True, exist_ok=True)
            s3.download_file(bucket, key, str(destination))
        (staging / COMPLETE_MARKER).touch()
        if target.exists():
            shutil.rmtree(target)  # left over from an interrupted copy
        staging.rename(target)
    except BaseException:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    logger.info("copied embedding model from s3://%s/%s (%d files) to %s", bucket, prefix, len(keys), target)
    return target
