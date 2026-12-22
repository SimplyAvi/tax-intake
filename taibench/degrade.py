"""Turn a clean page render into the three qualities clients bring: scan, phone photo and fax."""
from __future__ import annotations

import io
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

QUALITIES = ("clean", "phone", "fax")
LONG_SIDE = 1800


def _fit(img: Image.Image, long_side: int) -> Image.Image:
    s = long_side / max(img.size)
    return img.resize((round(img.width * s), round(img.height * s)), Image.LANCZOS) if s < 1 else img


def clean(img: Image.Image, rng: random.Random) -> Image.Image:
    return _fit(img.convert("RGB"), LONG_SIDE)


def _perspective_coeffs(dst, src):
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    sol = np.linalg.solve(np.array(a, float), np.array(src, float).reshape(8))
    return sol.tolist()


def phone(img: Image.Image, rng: random.Random) -> Image.Image:
    """Photo of a page on a table: tilt, uneven light with a shadow band, blur, sensor noise, JPEG artefacts."""
    page = _fit(img.convert("RGB"), 1500)
    w, h = page.size
    pad = int(0.09 * max(w, h))
    cw, ch = w + 2 * pad, h + 2 * pad
    table = tuple(int(c) for c in (rng.randint(60, 120), rng.randint(45, 95), rng.randint(35, 80)))
    canvas = Image.new("RGB", (cw, ch), table)
    canvas.paste(page, (pad, pad))
    j = 0.045 * max(w, h)
    corners = [(pad, pad), (pad + w, pad), (pad + w, pad + h), (pad, pad + h)]
    moved = [(x + rng.uniform(-j, j), y + rng.uniform(-j, j)) for x, y in corners]
    # Image.transform maps each output pixel back to a source pixel, so solve moved -> original.
    canvas = canvas.transform((cw, ch), Image.PERSPECTIVE, _perspective_coeffs(moved, corners), Image.BICUBIC, fillcolor=table)
    canvas = canvas.rotate(rng.uniform(-3, 3), resample=Image.BICUBIC, fillcolor=table)
    arr = np.asarray(canvas, dtype=np.float32)
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    ang = rng.uniform(0, 2 * np.pi)
    grad = (np.cos(ang) * (xx / cw - 0.5) + np.sin(ang) * (yy / ch - 0.5)) * rng.uniform(0.25, 0.5)
    vign = 1 - 0.25 * (((xx / cw - 0.5) ** 2 + (yy / ch - 0.5) ** 2) * 2)
    shade = 1 + grad
    if rng.random() < 0.6:
        c, wid = rng.uniform(0.2, 0.8), rng.uniform(0.05, 0.12)
        shade = shade - 0.22 * np.exp(-(((xx * np.cos(ang) + yy * np.sin(ang)) / (cw + ch) - c) ** 2) / (wid ** 2))
    arr = arr * (shade * vign)[..., None] * np.array([1.0, rng.uniform(0.95, 1.0), rng.uniform(0.85, 0.97)], dtype=np.float32)
    arr += np.random.default_rng(rng.randrange(2 ** 32)).normal(0, rng.uniform(2.5, 6), arr.shape).astype(np.float32)
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(rng.uniform(0.6, 1.3)))
    return _fit(out, 1600)


def fax(img: Image.Image, rng: random.Random, page: int = 1, pages: int = 1) -> Image.Image:
    """Fine-mode fax: 1728 pixels wide, 1 bit, banding, speckle and a transmission header line."""
    g = img.convert("L")
    g = g.resize((1728, round(g.height * 1728 / g.width)), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.9))
    g = g.rotate(rng.uniform(-0.6, 0.6), resample=Image.BICUBIC, fillcolor=255)
    a = np.asarray(g, dtype=np.float32)
    r = np.random.default_rng(rng.randrange(2 ** 32))
    a = a + r.normal(0, 12, a.shape) + r.normal(0, 8, (a.shape[0], 1))  # per-scan-line gain drift makes the horizontal banding
    bw = (a > rng.uniform(135, 175)).astype(np.uint8) * 255
    speck = r.random(bw.shape)
    bw[speck < 0.0004] = 0
    bw[speck > 0.9996] = 255
    for _ in range(rng.randint(0, 3)):
        y = rng.randrange(bw.shape[0])
        bw[y] = 255 if rng.random() < 0.5 else bw[y]
    out = Image.fromarray(bw, "L")
    d = ImageDraw.Draw(out)
    d.text((20, 6), f"FROM: 555-0142   TO: 555-0199   DEC 21 2026 02:{rng.randint(10, 59)} PM   P.{page}/{pages}", fill=0, font=ImageFont.load_default(size=22))
    return out.convert("1").convert("RGB")


APPLY = {"clean": clean, "phone": phone}


def apply(quality: str, img: Image.Image, rng: random.Random, page: int = 1, pages: int = 1) -> Image.Image:
    if quality == "fax":
        return fax(img, rng, page, pages)
    return APPLY[quality](img, rng)


def encode(quality: str, img: Image.Image, rng: random.Random) -> tuple[bytes, str]:
    buf = io.BytesIO()
    if quality == "phone":
        img.save(buf, "JPEG", quality=rng.randint(55, 78))
        return buf.getvalue(), "jpg"
    if quality == "fax":
        img.convert("1").save(buf, "PNG", optimize=True)
        return buf.getvalue(), "png"
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue(), "png"
