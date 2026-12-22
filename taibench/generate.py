"""Generate the synthetic document set: ground truth plus clean, phone and fax renders of every page.

    python -m taibench.generate --out data --count 1000 --seed 2026
"""
from __future__ import annotations

import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from . import degrade, forms, render_html, render_pdf

HOLDOUT_EVERY = 5  # every fifth document of each layout is held out: exactly 20% of every layout


def plan(count: int) -> list[dict]:
    """Allocate `count` documents over the layouts by their shares (largest remainder), and assign splits."""
    total = sum(w for *_, w in forms.LAYOUTS)
    raw = [count * w / total for *_, w in forms.LAYOUTS]
    n = [int(x) for x in raw]
    for i in sorted(range(len(raw)), key=lambda i: raw[i] - n[i], reverse=True)[: count - sum(n)]:
        n[i] += 1
    docs = []
    for (ft, layout, _), k in zip(forms.LAYOUTS, n):
        for j in range(k):
            docs.append({"form_type": ft, "layout": layout, "split": "heldout" if j % HOLDOUT_EVERY == HOLDOUT_EVERY - 1 else "train"})
    for i, d in enumerate(docs):
        d["doc_id"] = f"{i:04d}-{d['layout']}"
    return docs


def build_one(args: tuple) -> dict:
    spec, out_dir, seed = args
    rng = random.Random(f"{seed}/{spec['doc_id']}")
    ft, layout = spec["form_type"], spec["layout"]
    truth, meta = forms.make_truth(ft, layout, rng)
    if layout in render_pdf.BLANKS:
        pages = render_pdf.rasterize(render_pdf.fill(layout, truth, meta), layout)
    else:
        pages = render_pdf.rasterize(render_html.RENDERERS[layout](truth, meta, rng)[0], None)
    d = Path(out_dir) / spec["doc_id"]
    d.mkdir(parents=True, exist_ok=True)
    images = {}
    for q in degrade.QUALITIES:
        qrng = random.Random(f"{seed}/{spec['doc_id']}/{q}")
        images[q] = []
        for p, page in enumerate(pages, 1):
            data, ext = degrade.encode(q, degrade.apply(q, page, qrng, p, len(pages)), qrng)
            name = f"{q}-p{p}.{ext}"
            (d / name).write_bytes(data)
            images[q].append(f"{spec['doc_id']}/{name}")
    (d / "truth.json").write_text(json.dumps({"doc_id": spec["doc_id"], "form_type": ft, "layout": layout, "fields": truth}, indent=1))
    return {**spec, "truth": f"{spec['doc_id']}/truth.json", "images": images, "seed": seed}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--count", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", help="comma-separated layouts to build")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    specs = plan(a.count)
    if a.only:
        specs = [s for s in specs if s["layout"] in a.only.split(",")]
    for layout in {s["layout"] for s in specs if s["layout"] in render_pdf.BLANKS}:
        render_pdf.blank_path(layout)  # download before the workers start
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(build_one, [(s, str(out), a.seed) for s in specs], chunksize=4))
    manifest = out / "manifest.jsonl"
    if a.only and manifest.exists():  # a partial rebuild replaces its own rows and keeps the rest
        keep = {r["doc_id"]: r for r in map(json.loads, open(manifest))}
        keep.update({r["doc_id"]: r for r in rows})
        rows = [keep[k] for k in sorted(keep)]
    with open(manifest, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"wrote {len(rows)} documents to {out}")


if __name__ == "__main__":
    main()
