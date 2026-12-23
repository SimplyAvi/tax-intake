"""Decode intake files into page images: PDF, JPG, PNG and HEIC."""
from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from pathlib import Path

import pillow_heif
import pypdfium2
from PIL import Image, ImageOps

pillow_heif.register_heif_opener()
Image.MAX_IMAGE_PIXELS = 120_000_000
EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".heic", ".heif"}
MAX_BYTES = 150 * 1024 * 1024
MAX_PAGES = 300
PDF_DPI = 200
PHOTO_LONG_SIDE = 3200


class IntakeError(Exception):
    pass


@dataclass
class Page:
    mime: str
    data: bytes
    w: int
    h: int


def kind_of(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext not in EXTENSIONS:
        raise IntakeError(f"{name}: only PDF, JPG, PNG and HEIC files can be read")
    return {".jpeg": "jpg", ".heif": "heic"}.get(ext, ext[1:])


def _encode(img: Image.Image, photo: bool) -> Page:
    buf = io.BytesIO()
    if photo:
        img = img.convert("RGB")
        img.save(buf, "JPEG", quality=90)
        return Page("image/jpeg", buf.getvalue(), *img.size)
    if img.mode not in ("RGB", "L", "1"):
        img = img.convert("RGB")
    img.save(buf, "PNG")
    return Page("image/png", buf.getvalue(), *img.size)


def split_pages(name: str, data: bytes) -> list[Page]:
    """One Page per PDF page or image. Photos are turned upright using their EXIF orientation."""
    kind = kind_of(name)
    if len(data) > MAX_BYTES:
        raise IntakeError(f"{name}: larger than {MAX_BYTES // 2**20} MB")
    try:
        if kind == "pdf":
            pdf = pypdfium2.PdfDocument(data)
            if len(pdf) == 0:
                raise IntakeError(f"{name}: the PDF has no pages")
            if len(pdf) > MAX_PAGES:
                raise IntakeError(f"{name}: more than {MAX_PAGES} pages")
            return [_encode(pdf[i].render(scale=PDF_DPI / 72).to_pil(), photo=False) for i in range(len(pdf))]
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        img.load()
        if max(img.size) > PHOTO_LONG_SIDE:
            img.thumbnail((PHOTO_LONG_SIDE, PHOTO_LONG_SIDE), Image.LANCZOS)
        return [_encode(img, photo=kind in ("jpg", "heic"))]
    except IntakeError:
        raise
    except Exception as e:
        raise IntakeError(f"{name}: could not be opened ({type(e).__name__})") from None


def scaled_png(page_bytes: bytes, long_side: int) -> bytes:
    """The page with its long side no more than `long_side` pixels, as PNG so no new compression noise reaches the model."""
    img = Image.open(io.BytesIO(page_bytes))
    img.load()
    if max(img.size) > long_side:
        img = img.copy()
        img.thumbnail((long_side, long_side), Image.LANCZOS)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def thumbnail(page_bytes: bytes, long_side: int = 220) -> bytes:
    img = Image.open(io.BytesIO(page_bytes))
    img.load()
    img = img.convert("RGB")
    img.thumbnail((long_side, long_side), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def crop_box(page_bytes: bytes, box: list[float], pad: tuple[float, float] = (0.05, 0.04), width: int = 720) -> bytes:
    """The part of a page around a box given in thousandths of the page (x0, y0, x1, y1), with a margin so its neighbours show, as PNG."""
    img = Image.open(io.BytesIO(page_bytes))
    img.load()
    w, h = img.size
    x0, y0, x1, y1 = (max(0.0, box[0] / 1000 - pad[0]), max(0.0, box[1] / 1000 - pad[1]), min(1.0, box[2] / 1000 + pad[0]), min(1.0, box[3] / 1000 + pad[1]))
    img = img.crop((int(x0 * w), int(y0 * h), max(int(x0 * w) + 1, int(x1 * w)), max(int(y0 * h) + 1, int(y1 * h))))
    if img.width > width:
        img = img.resize((width, max(1, round(img.height * width / img.width))), Image.LANCZOS)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
