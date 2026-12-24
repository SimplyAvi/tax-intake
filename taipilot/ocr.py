"""Apple Vision's on-device text reader, run through a small compiled helper (ocr.swift). Nothing leaves the Mac: Vision runs locally and the helper
reads one image file and prints JSON. The helper is compiled once into the data folder with swiftc and rebuilt when its source changes."""
from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

SOURCE = Path(__file__).with_name("ocr.swift")


class OcrUnavailable(Exception):
    pass


def helper(bin_dir: Path) -> Path:
    """The compiled reader, built if it is missing or older than its source."""
    if sys.platform != "darwin":
        raise OcrUnavailable("the on-device text reader needs macOS")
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


def read_lines(bin_dir: Path, image: bytes, suffix: str = ".png") -> list[dict]:
    """Every text line Vision finds on the page image: {"text", "box": [x1, y1, x2, y2] in thousandths of the page, origin top left}."""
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
