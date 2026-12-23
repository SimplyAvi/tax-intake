"""Build dist/pilot: the folder that is copied to the firm's Mac. Run from the repository root:  python tools/build_dist.py

The folder holds the app source, the form schemas, the dependency lock, install.sh and INSTALL.md. It is built, never committed: the app source
lives once, in taipilot/, and the lock lives in pilot/uv.lock (refresh it with `uv lock` in a built folder and copy it back).
tests/pilot/test_dist.py builds it fresh and checks it."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PYPROJECT = '''[project]
name = "taipilot"
version = "{version}"
description = "Local tax intake pilot: read, check, review and hand off client tax documents"
requires-python = ">=3.12"
dependencies = [{deps}]

[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[tool.setuptools]
packages = ["taipilot"]

[tool.setuptools.package-data]
taipilot = ["templates/*", "static/*", "profiles.json", "schemas/*", "ocr.swift"]
'''


def build(out: Path, lock: bool) -> None:
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "schemas")
    shutil.copytree(ROOT / "taipilot", out / "taipilot", ignore=ignore)
    (out / "taipilot" / "schemas").mkdir()
    sys.path.insert(0, str(ROOT))
    from taipilot.forms import FORM_TYPES  # only the schemas the app reads, so an unrelated bench schema change leaves dist alone
    for name in FORM_TYPES:
        shutil.copy(ROOT / "schemas" / f"{name}.schema.json", out / "taipilot" / "schemas" / f"{name}.schema.json")
    for name in ("install.sh", "INSTALL.md", "uv.lock"):
        shutil.copy(ROOT / "pilot" / name, out / name)
    meta = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    deps = ", ".join(f'"{d}"' for d in meta["optional-dependencies"]["pilot"])
    (out / "pyproject.toml").write_text(PYPROJECT.format(version=meta["version"], deps=deps))
    if lock:
        subprocess.run(["uv", "lock"], cwd=out, check=True)  # re-resolves against the network; the committed pilot/uv.lock is what a plain build ships


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "dist" / "pilot")
    ap.add_argument("--relock", action="store_true", help="re-resolve the lock with uv lock (needs the network); the default ships pilot/uv.lock as committed")
    a = ap.parse_args()
    build(a.out, lock=a.relock)
    print(f"built {a.out}")
