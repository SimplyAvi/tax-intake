"""The on-device text reader. On macOS it is Apple Vision, run through a small compiled helper (ocr.swift): the helper reads one image file and
prints JSON, and is compiled once into the data folder with swiftc and rebuilt when its source changes. On Linux, where Vision does not exist, it is
RapidOCR or Tesseract (ocr_linux.py). Nothing leaves the computer with any of them."""
from __future__ import annotations

import fcntl
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from . import ocr_linux

SOURCE = Path(__file__).with_name("ocr.swift")
READERS = ("vision", "rapidocr", "tesseract")
# The reader that found the most printed values in tools/bench_ocr.py's held-out run (see README, "Text readers"); the other stays selectable.
LINUX_DEFAULT = "rapidocr"


class OcrUnavailable(Exception):
    pass


def helper(bin_dir: Path) -> Path:
    """The compiled reader, built if it is missing or older than its source."""
    if sys.platform != "darwin":
        raise OcrUnavailable("Apple Vision needs macOS")
    digest = hashlib.sha256(SOURCE.read_bytes()).hexdigest()[:12]
    exe = bin_dir / f"ocr-{digest}"
    if exe.exists():
        return exe
    bin_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    # The linker signs the helper with the file name it writes, and Vision builds its model once per signed program. Written under its final
    # name, every build of one source is the same program everywhere; written as .build-<pid>, each build process made a new one, which took
    # about 27 s to build its model and made reads take about 4 s while two such programs took turns.
    with tempfile.TemporaryDirectory(dir=bin_dir, prefix=".build-") as d:
        tmp = Path(d) / exe.name
        try:
            subprocess.run(["swiftc", "-O", str(SOURCE), "-o", str(tmp)], check=True, capture_output=True, timeout=300)
        except (OSError, subprocess.SubprocessError) as e:
            raise OcrUnavailable(f"the text reader could not be built: {type(e).__name__}") from None
        os.replace(tmp, exe)
    return exe


@contextmanager
def taking_turns():
    """Vision's caches belong to the whole macOS account, not to a data folder: a model cache per helper file name (~/Library/Caches/<name>) and
    a Neural Engine model per signed program. While one is cold (the first read after the helper or macOS changes), two runs that start together
    both build it and both exit with an e5rt error, even runs of two different helpers, and a failed run keeps failing if it tries again. So every
    run of the reader on the account waits its turn, through a lock in the account's own temporary folder: a run with warm caches takes about
    0.2 s, one that builds a cache 4 to 30 s."""
    with open(Path(tempfile.gettempdir()) / "taipilot-ocr.lock", "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def reader_for(choice: str | None) -> str:
    """The reader a setting names; "auto" or nothing is Vision on macOS and the measured default on Linux."""
    if choice in (None, "", "auto"):
        return "vision" if sys.platform == "darwin" else LINUX_DEFAULT
    if choice not in READERS:
        raise ValueError(f"unknown text reader {choice!r}")
    return choice


def unusable(name: str) -> str | None:
    """Why this computer cannot run the reader, or None when it can: what a person would have to install."""
    if name == "vision":
        return None if sys.platform == "darwin" and shutil.which("swiftc") else "Apple Vision needs macOS with its command line tools (swiftc)"
    if name == "rapidocr":
        return None if all(importlib.util.find_spec(m) for m in ("rapidocr", "onnxruntime")) else "RapidOCR is not installed (pip install rapidocr onnxruntime)"
    return None if shutil.which("tesseract") else "Tesseract is not installed (apt install tesseract-ocr)"


def read_lines(bin_dir: Path, image: bytes, suffix: str = ".png", reader: str | None = None) -> list[dict]:
    """Every text line the reader finds on the page image: {"text", "box": [x1, y1, x2, y2] in thousandths of the page, origin top left}."""
    name = reader_for(reader)
    if name != "vision":
        try:
            return ocr_linux.rapidocr_lines(image) if name == "rapidocr" else ocr_linux.tesseract_lines(image)
        except ocr_linux.ReaderMissing as e:
            raise OcrUnavailable(str(e)) from None
        except Exception as e:  # RapidOCR runs in this process and raises its own types (ONNX Runtime's, its own); none may fail the whole file
            raise OcrUnavailable(f"the text reader failed: {type(e).__name__}") from None
    exe = helper(bin_dir)
    with tempfile.TemporaryDirectory(dir=bin_dir) as d:
        p = Path(d) / f"page{suffix}"
        p.write_bytes(image)
        try:
            with taking_turns():
                out = subprocess.run([str(exe), str(p)], check=True, capture_output=True, timeout=120).stdout
        except (OSError, subprocess.SubprocessError) as e:
            raise OcrUnavailable(f"the text reader failed: {type(e).__name__}") from None
    return [{"text": x["text"], "box": x["box"]} for x in json.loads(out)]
