"""Text readers for Linux, where Apple Vision does not exist: RapidOCR (PP-OCR models through ONNX Runtime) and Tesseract. Both run on this computer
and return what ocr.read_lines returns: {"text", "box": [x1, y1, x2, y2] in thousandths of the page, origin top left}."""
from __future__ import annotations

import io
import subprocess
import threading

from PIL import Image

_engine = None
_engine_lock = threading.Lock()


class ReaderMissing(Exception):
    pass


def _thousandths(x1, y1, x2, y2, width: int, height: int) -> list[int]:
    clamp = lambda v: max(0, min(1000, round(v)))
    return [clamp(x1 * 1000 / width), clamp(y1 * 1000 / height), clamp(x2 * 1000 / width), clamp(y2 * 1000 / height)]


def _page(image: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(image))
    img.load()
    return img.convert("RGB")


def rapidocr_lines(image: bytes) -> list[dict]:
    """One line per text box RapidOCR detects; its quadrilateral becomes the box around it."""
    global _engine
    try:
        import numpy as np
        from rapidocr import RapidOCR
        with _engine_lock:  # the engine builds its three models once, and an ONNX session is not shared between threads here
            if _engine is None:
                _engine = RapidOCR()  # raises ImportError itself when onnxruntime is missing
    except ImportError:
        raise ReaderMissing("RapidOCR is not installed (pip install rapidocr onnxruntime)") from None
    with _engine_lock:
        img = _page(image)
        res = _engine(np.asarray(img)[:, :, ::-1])  # RapidOCR takes BGR, like OpenCV
    if res is None or res.boxes is None or res.txts is None:
        return []
    out = []
    for quad, text in zip(res.boxes, res.txts):
        text = str(text).strip()
        if text:
            xs, ys = [p[0] for p in quad], [p[1] for p in quad]
            out.append({"text": text, "box": _thousandths(min(xs), min(ys), max(xs), max(ys), img.width, img.height)})
    return out


def tesseract_lines(image: bytes) -> list[dict]:
    """Tesseract's TSV rows are words; the words of one block, paragraph and line are joined into one line with a box around them."""
    img = _page(image)
    png = io.BytesIO()
    img.save(png, "PNG")
    try:
        # The page goes in on stdin, so no copy of a client's page is written outside the encrypted database. --psm 11 finds text wherever it is on
        # the page; a form is boxes of labels and figures, not paragraphs, and psm 3 drops figures beside labels.
        tsv = subprocess.run(["tesseract", "stdin", "stdout", "--psm", "11", "tsv"], input=png.getvalue(), check=True, capture_output=True,
                             timeout=120).stdout.decode("utf-8", "replace")
    except FileNotFoundError:
        raise ReaderMissing("Tesseract is not installed") from None
    lines: dict[tuple, list] = {}
    for row in tsv.splitlines()[1:]:
        c = row.split("\t")
        if len(c) < 12 or c[0] != "5" or not c[11].strip() or float(c[10]) < 0:
            continue
        left, top, w, h = (int(x) for x in c[6:10])
        lines.setdefault(tuple(c[2:5]), []).append((left, top, left + w, top + h, c[11].strip()))
    out = []
    for words in lines.values():
        words.sort()
        out.append({"text": " ".join(w[4] for w in words),
                    "box": _thousandths(min(w[0] for w in words), min(w[1] for w in words), max(w[2] for w in words), max(w[3] for w in words), img.width, img.height)})
    return out
