"""
Download the embedding model with fastembed and copy it into one flat folder for S3.

    python infrastructure/scripts/stage_embedding_model.py --out DIR [--model NAME]

deploy.ps1 runs this, then `aws s3 sync DIR s3://<artifacts>/models/all-MiniLM-L6-v2/`.
The Lambdas copy that folder to /tmp and load it with
TextEmbedding(name, specific_model_path=...) (see lambdas/common/embedding_model.py).

fastembed's own cache is a Hugging Face layout (snapshots/<rev>/ with symlinks into
blobs/), which `s3 sync` would upload as duplicates or not at all, so only the model
files are copied out, with symlinks resolved. The flat folder is then loaded once
and used to embed a sentence, so a broken copy fails here rather than in a Lambda.

Prints a JSON summary: {"model", "out", "files": {name: bytes}, "dimension"}.
"""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REQUIRED = ("model.onnx", "tokenizer.json", "config.json")
OPTIONAL = ("special_tokens_map.json", "tokenizer_config.json")


def find_model_dir(cache: Path) -> Path:
    """The folder in fastembed's cache that holds model.onnx (a snapshots/<rev>/ folder)."""
    candidates = sorted({p.parent for p in cache.rglob("model.onnx")})
    if len(candidates) != 1:
        raise SystemExit(f"expected one model.onnx under {cache}, found {len(candidates)}: {candidates}")
    return candidates[0]


def copy_flat(source: Path, out: Path) -> dict:
    """Copy the model files from `source` into `out` (following symlinks); returns {name: bytes}."""
    missing = [name for name in REQUIRED if not (source / name).exists()]
    if missing:
        raise SystemExit(f"model files missing from {source}: {', '.join(missing)}")
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name in REQUIRED + OPTIONAL:
        if (source / name).exists():
            shutil.copyfile(source / name, out / name)  # copyfile follows symlinks
            files[name] = (out / name).stat().st_size
    return files


def check_loads(model: str, out: Path) -> int:
    from fastembed import TextEmbedding

    vectors = list(TextEmbedding(model, specific_model_path=str(out)).embed(["a test sentence"]))
    return len(vectors[0])


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="flat folder to create (must not exist or be empty)")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    args = parser.parse_args(argv)

    if args.out.exists() and any(args.out.iterdir()):
        raise SystemExit(f"{args.out} is not empty")
    from fastembed import TextEmbedding

    with tempfile.TemporaryDirectory(prefix="fastembed-cache-") as cache:
        TextEmbedding(args.model, cache_dir=cache)  # downloads into the cache
        files = copy_flat(find_model_dir(Path(cache)), args.out)
    dimension = check_loads(args.model, args.out)
    print(json.dumps({"model": args.model, "out": str(args.out), "files": files, "dimension": dimension}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
