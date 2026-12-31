"""
Build the Lambda deployment zips for the case-file pipeline.

For each function (parse, vectorize, visualize) this:
  1. pip-installs infrastructure/backend/lambdas/<fn>/requirements.txt as
     Linux x86_64 (glibc <= 2.34) / CPython 3.12 wheels into a build directory, so it works
     from Windows or macOS too (binary wheels only, no compiling);
  2. copies in src/casefile_parser (with its taxonomies and config JSON),
     infrastructure/backend/lambdas/common/ and <fn>/handler.py when they exist;
  3. removes dependencies the Lambdas never import (see PRUNE_PACKAGES),
     onnxruntime's offline tooling, __pycache__, *.pyc and bundled test suites;
  4. measures the unzipped size and fails if it reaches Lambda's 250 MB limit
     (the embedding model is not bundled; the Lambdas fetch it from S3);
  5. writes a reproducible zip (sorted entries, fixed timestamps), so the same
     inputs always give the same SHA-256, and names it <fn>/<sha256>.zip.
     CloudFormation only updates a function when that key changes.

Usage:
    python infrastructure/scripts/package_lambdas.py [--functions parse visualize]
        [--out-dir DIR] [--report report.json] [--allow-missing-handler]

The report (stdout, and --report if given) is JSON:
    {"parse": {"zip_path": ..., "s3_key": "parse/<sha>.zip", "sha256": ...,
               "unzipped_bytes": ..., "zipped_bytes": ..., "largest_packages": {...}}, ...}
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LAMBDAS_DIR = REPO_ROOT / "infrastructure" / "backend" / "lambdas"
LIBRARY_DIR = REPO_ROOT / "src" / "casefile_parser"
COMMON_DIR = LAMBDAS_DIR / "common"

FUNCTIONS = ["parse", "vectorize", "visualize"]
# The python3.12 Lambda runtime is Amazon Linux 2023 (glibc 2.34), so any
# manylinux wheel built for glibc <= 2.34 runs there. pip needs every
# acceptable tag listed explicitly when --platform is given.
PLATFORMS = [
    "manylinux_2_34_x86_64",
    "manylinux_2_28_x86_64",
    "manylinux_2_27_x86_64",
    "manylinux_2_24_x86_64",
    "manylinux2014_x86_64",
    "manylinux_2_17_x86_64",
]
PYTHON_VERSION = "3.12"
LAMBDA_UNZIPPED_LIMIT = 250 * 1024 * 1024

# directory names removed anywhere in the build (package test suites, caches)
PRUNE_DIRS = {"__pycache__", "tests", "testing_data"}
# Dependencies pip installs that the Lambdas never import (about 45 MB):
#   sympy, mpmath - required by onnxruntime, but only its offline tooling
#                   (onnxruntime.transformers / tools) imports them
#   zstandard     - required by langsmith, imported only inside a try block to
#                   compress trace uploads (tracing is not enabled)
# Each is removed with its dist-info and any top-level modules it installed.
PRUNE_PACKAGES = {"sympy": ["isympy.py"], "mpmath": [], "zstandard": []}
# onnxruntime's model-conversion and quantization tooling (not used for inference)
PRUNE_PATHS = [
    "onnxruntime/transformers",
    "onnxruntime/tools",
    "onnxruntime/quantization",
    "onnxruntime/datasets",
    "bin",  # console scripts
]
PRUNE_SUFFIXES = {".pyc", ".pyo"}
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def pip_install(requirements: Path, target: Path) -> None:
    cmd = [
        sys.executable, "-m", "pip", "install",
        "--requirement", str(requirements),
        "--target", str(target),
        *[arg for platform in PLATFORMS for arg in ("--platform", platform)],
        "--implementation", "cp",
        "--python-version", PYTHON_VERSION,
        "--only-binary=:all:",
        "--no-compile",
        "--disable-pip-version-check",
        "--quiet",
    ]
    subprocess.run(cmd, check=True)


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".ipynb_checkpoints"))


def _remove(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_dir():
        size = dir_size(path)
        shutil.rmtree(path)
        return size
    size = path.stat().st_size
    path.unlink()
    return size


def prune(build: Path) -> int:
    """Delete unused packages, tooling, test suites and bytecode; return bytes removed."""
    removed = 0
    for package, extra_files in PRUNE_PACKAGES.items():
        removed += _remove(build / package)
        for dist_info in build.glob(f"{package}-*.dist-info"):
            removed += _remove(dist_info)
        for name in extra_files:
            removed += _remove(build / name)
    for relative in PRUNE_PATHS:
        removed += _remove(build / relative)
    # RECORD lists hashes of generated console-script launchers, which differ on
    # every install (on Windows), so it would make the zip hash unstable. Only
    # pip's uninstaller reads it; importlib.metadata versions come from METADATA.
    for record in build.glob("*.dist-info/RECORD"):
        removed += _remove(record)
    for path in sorted(build.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if not path.exists():
            continue
        # never prune inside our own package (it has no tests, but be explicit)
        if path.is_dir() and path.name in PRUNE_DIRS and "casefile_parser" not in path.relative_to(build).parts:
            removed += dir_size(path)
            shutil.rmtree(path)
        elif path.is_file() and path.suffix in PRUNE_SUFFIXES:
            removed += path.stat().st_size
            path.unlink()
    return removed


def dir_size(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def largest_packages(build: Path, n: int = 8) -> dict:
    sizes = {}
    for child in build.iterdir():
        if child.name.endswith((".dist-info", ".data")):
            continue
        sizes[child.name] = dir_size(child) if child.is_dir() else child.stat().st_size
    top = sorted(sizes.items(), key=lambda kv: kv[1], reverse=True)[:n]
    return {name: round(size / 2 ** 20, 1) for name, size in top}


def write_zip(build: Path, zip_path: Path) -> None:
    files = sorted(p for p in build.rglob("*") if p.is_file())
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in files:
            info = zipfile.ZipInfo(path.relative_to(build).as_posix(), date_time=ZIP_TIMESTAMP)
            info.external_attr = 0o644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, path.read_bytes())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_function(name: str, out_dir: Path, allow_missing_handler: bool) -> dict:
    fn_dir = LAMBDAS_DIR / name
    requirements = fn_dir / "requirements.txt"
    handler = fn_dir / "handler.py"
    if not requirements.exists():
        raise SystemExit(f"{requirements} not found")
    if not handler.exists() and not allow_missing_handler:
        raise SystemExit(f"{handler} not found (pass --allow-missing-handler to size dependencies only)")

    build = out_dir / "build" / name
    if build.exists():
        shutil.rmtree(build)
    build.mkdir(parents=True)

    print(f"[{name}] installing {requirements.relative_to(REPO_ROOT)}", file=sys.stderr)
    pip_install(requirements, build)
    copy_tree(LIBRARY_DIR, build / "casefile_parser")
    if COMMON_DIR.exists():
        copy_tree(COMMON_DIR, build / "common")
    if handler.exists():
        shutil.copy2(handler, build / "handler.py")

    pruned = prune(build)
    unzipped = dir_size(build)

    zip_tmp = out_dir / f"{name}.zip"
    write_zip(build, zip_tmp)
    digest = sha256(zip_tmp)
    final = out_dir / name / f"{digest}.zip"
    final.parent.mkdir(parents=True, exist_ok=True)
    os.replace(zip_tmp, final)

    report = {
        "zip_path": str(final),
        "s3_key": f"{name}/{digest}.zip",
        "sha256": digest,
        "unzipped_bytes": unzipped,
        "unzipped_mb": round(unzipped / 2 ** 20, 1),
        "zipped_mb": round(final.stat().st_size / 2 ** 20, 1),
        "pruned_mb": round(pruned / 2 ** 20, 1),
        "limit_mb": LAMBDA_UNZIPPED_LIMIT // 2 ** 20,
        "handler_included": handler.exists(),
        "largest_packages_mb": largest_packages(build),
    }
    print(f"[{name}] {report['unzipped_mb']} MB unzipped, {report['zipped_mb']} MB zipped", file=sys.stderr)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--functions", nargs="+", choices=FUNCTIONS, default=FUNCTIONS)
    parser.add_argument("--out-dir", type=Path, default=None,
                        help="where builds and zips go (default: a new temp directory)")
    parser.add_argument("--report", type=Path, default=None, help="also write the JSON report here")
    parser.add_argument("--allow-missing-handler", action="store_true",
                        help="build even if <fn>/handler.py does not exist yet (for size checks)")
    args = parser.parse_args()

    out_dir = args.out_dir or Path(tempfile.mkdtemp(prefix="casefile-lambdas-"))
    out_dir.mkdir(parents=True, exist_ok=True)

    reports = {name: build_function(name, out_dir, args.allow_missing_handler) for name in args.functions}
    text = json.dumps(reports, indent=2)
    print(text)
    if args.report:
        args.report.write_text(text, encoding="utf-8")

    too_big = [n for n, r in reports.items() if r["unzipped_bytes"] >= LAMBDA_UNZIPPED_LIMIT]
    if too_big:
        print(f"over Lambda's 250 MB unzipped limit: {', '.join(too_big)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
