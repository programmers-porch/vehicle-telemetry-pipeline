"""Build the EC2 deployment packages (pure Python, cross-platform).

    python infra/build_deploy.py     # writes build/api.zip and build/generator.zip

Upload both to s3://<bucket>/deploy/ ; infra/ec2/bootstrap.sh downloads them on first boot.
Dependencies are installed ON the instance (pip), so nothing platform-specific is bundled.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
PACKAGES = {
    "api.zip": (ROOT / "api", ["app.py", "database.py", "models.py", "schemas.py", "requirements.txt"]),
    "generator.zip": (ROOT / "generator", ["generator.py"]),
}


def main() -> int:
    BUILD.mkdir(exist_ok=True)
    for name, (folder, files) in PACKAGES.items():
        target = BUILD / name
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                zf.write(folder / f, arcname=f)
        print(f"{target.name}: {target.stat().st_size} bytes, {len(files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
