"""Measure a text reader against the bench's held-out documents: for each value the bench says a page prints, how often anchor.place finds it on the
reader's lines (found), finds different printed text in its box (differs) or does not find it (missing), and the seconds each page takes on CPU.

The values stand in for a perfect model read: the bench's true values. What is measured is therefore the reader's share, not the model's.

    python tools/bench_ocr.py --data data --reader rapidocr --out runs/ocr-rapidocr.json
Readers: vision (macOS only), rapidocr, tesseract. Pass --every 5 to take every fifth held-out document, for a quick run."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

from taipilot import forms
from taipilot import anchor, ocr, ocr_linux
from taipilot.pipeline import to_text


def reader(name: str):
    if name == "vision":
        bin_dir = Path(tempfile.gettempdir()) / "bench-ocr-bin"
        return lambda image, suffix: ocr.read_lines(bin_dir, image, suffix)
    if name == "rapidocr":
        return lambda image, suffix: ocr_linux.rapidocr_lines(image)
    if name == "tesseract":
        return lambda image, suffix: ocr_linux.tesseract_lines(image)
    raise SystemExit(f"unknown reader {name}")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, type=Path)
    ap.add_argument("--reader", required=True, choices=["vision", "rapidocr", "tesseract"])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--every", type=int, default=1, help="take every Nth held-out document")
    ap.add_argument("--save-lines", type=Path, help="keep each page's lines here, for reading a failure")
    a = ap.parse_args(argv)
    read = reader(a.reader)
    rows = [json.loads(line) for line in open(a.data / "manifest.jsonl")]
    held = [r for r in rows if r["split"] == "heldout"][:: a.every]
    tally: dict[str, Counter] = defaultdict(Counter)
    seconds: dict[str, list[float]] = defaultdict(list)
    by_form: dict[str, Counter] = defaultdict(Counter)
    failures = Counter()
    for r in held:
        truth = json.loads((a.data / r["truth"]).read_text())["fields"]
        for q, paths in r["images"].items():
            pages = []
            for path in paths:
                image = (a.data / path).read_bytes()
                t = time.perf_counter()
                try:
                    lines = read(image, ".jpg" if path.endswith(".jpg") else ".png")
                except Exception as e:  # a page the reader cannot read counts as every value missing
                    lines = []
                    failures[f"{q} {type(e).__name__}"] += 1
                seconds[q].append(time.perf_counter() - t)
                pages.append(lines)
                if a.save_lines:
                    a.save_lines.mkdir(parents=True, exist_ok=True)
                    (a.save_lines / f"{path.replace('/', '__')}.json").write_text(json.dumps(lines))
            items = [anchor.Item(p, k, to_text(v), None) for p, _, k, v in forms.leaves(r["form_type"], truth) if k != "bool" and v not in (None, "", False)]
            res = anchor.place(r["form_type"], items, pages)
            for it in items:
                m = res[it.path].match if it.path in res else anchor.MISSING
                tally[q][m] += 1
                by_form[f"{r['form_type']} {q}"][m] += 1
    out = {"reader": a.reader, "documents": len(held), "qualities": {}, "by_form_quality": {k: dict(v) for k, v in sorted(by_form.items())},
           "failures": dict(failures)}
    for q in forms_qualities(tally):
        c, s = tally[q], seconds[q]
        total = sum(c.values())
        out["qualities"][q] = {"values": total, "found": c[anchor.FOUND], "differs": c[anchor.DIFFERS], "missing": c[anchor.MISSING],
                               "found_share": round(c[anchor.FOUND] / total, 4), "pages": len(s), "seconds_per_page": round(sum(s) / len(s), 3)}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=1))
    print(json.dumps(out["qualities"], indent=1))


def forms_qualities(tally):
    return [q for q in ("clean", "phone", "fax") if q in tally]


if __name__ == "__main__":
    sys.exit(main())
