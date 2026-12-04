"""Build the Lambda deployment zip (cross-platform: Windows, Linux, macOS).

    python infra/build_lambda.py            # writes build/lambda.zip

The zip contains the etl/*.py modules plus psycopg2-binary built for the Lambda target
(default: Python 3.13 on arm64/Graviton). boto3 is NOT bundled: the Lambda runtime provides it.

Handlers: ETL = lambda_function.lambda_handler ; DB admin (init schema, status) = db_admin.handler
Keep RUNTIME / ARCH below in sync with the Lambda function's runtime and architecture settings.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

RUNTIME_PYTHON = "3.13"        # Lambda runtime python3.13
ARCH = "arm64"                 # arm64 (Graviton) is cheaper per ms than x86_64
PLATFORM_TAG = {"arm64": "manylinux2014_aarch64", "x86_64": "manylinux2014_x86_64"}[ARCH]
PSYCOPG2 = "psycopg2-binary==2.9.10"

ROOT = Path(__file__).resolve().parent.parent
ETL = ROOT / "etl"
BUILD = ROOT / "build"
PKG = BUILD / "package"
ZIP_PATH = BUILD / "lambda.zip"
MODULES = ["lambda_function.py", "db_admin.py", "config.py", "validator.py", "transformer.py", "alerts.py", "db.py", "schema.sql"]


def main() -> int:
    if BUILD.exists():
        shutil.rmtree(BUILD)
    PKG.mkdir(parents=True)

    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", PSYCOPG2,
            "--target", str(PKG),
            "--platform", PLATFORM_TAG,
            "--python-version", RUNTIME_PYTHON,
            "--implementation", "cp",
            "--only-binary=:all:",
            "--no-deps",
            "--quiet",
        ],
        check=True,
    )
    for name in MODULES:
        shutil.copy2(ETL / name, PKG / name)

    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(PKG.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                zf.write(path, path.relative_to(PKG).as_posix())

    size_mb = ZIP_PATH.stat().st_size / 1_048_576
    print(f"Built {ZIP_PATH} ({size_mb:.1f} MB) for python{RUNTIME_PYTHON} / {ARCH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
