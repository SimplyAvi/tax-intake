"""Score bench logs and write the results report.

    python -m taibench.report --data data --runs runs/*.jsonl --out docs/results.md --json docs/results.json
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

from . import bench, forms, score, states


def load(data: Path, run_files: list[str], pack: str = "federal", rotate: bool = False, samples: dict | None = None, qualities=("clean", "phone", "fax"),
         split: str = "heldout"):
    """-> {model: [(meta, rows)]} for every logged answer, scored against ground truth.

    With `rotate` or `samples` ({model: every}), rows outside the sample that run declared (left over from stopped runs) are dropped."""
    declared = {}
    if rotate or samples:
        listing = list(map(json.loads, open(data / "manifest.jsonl")))
        for model in {json.loads(line)["model"] for f in run_files for line in open(f)}:
            declared[model] = {(d["doc_id"], q) for d, qs in bench.selection(listing, split, pack, (samples or {}).get(model, 1), rotate, qualities) for q in qs}
    states.load_all()  # state forms must be registered before their documents are scored
    manifest = {d["doc_id"]: d for d in map(json.loads, open(data / "manifest.jsonl"))}
    truths, per_model = {}, defaultdict(list)
    for f in run_files:
        for line in open(f):
            r = json.loads(line)
            if declared and (r["doc_id"], r["quality"]) not in declared[r["model"]]:
                continue
            d = manifest[r["doc_id"]]
            if r["doc_id"] not in truths:
                truths[r["doc_id"]] = json.load(open(data / d["truth"]))["fields"]
            rows = score.score_doc(r["form_type"], truths[r["doc_id"]], score.parse_answer(r["content"]))
            meta = {"doc_id": r["doc_id"], "form_type": r["form_type"], "layout": r["layout"], "quality": r["quality"], "split": d["split"], "pack": d.get("pack", "federal"), "seconds": r["seconds"],
                    "pages": r["pages"], "valid_json": score.parse_answer(r["content"]) is not None, "error": r.get("error")}
            per_model[r["model"]].append((meta, rows))
    return per_model


def pct(n, d):
    return "n/a" if not d else f"{100 * n / d:.2f}%"


def table(groups: dict, first: str, order=None) -> str:
    out = [f"| {first} | images | core fields right | all filled right | invented in blank boxes | sec per page |", "|---|---|---|---|---|---|"]
    for k in sorted(groups, key=order) if order else sorted(groups):
        s = groups[k]
        out.append(f"| {k} | {s['docs']} | {s['core_right']}/{s['core_filled']} ({pct(s['core_right'], s['core_filled'])}) | "
                   f"{s['filled_right']}/{s['filled']} ({pct(s['filled_right'], s['filled'])}) | {s['invented']} of {s['blank']} | {s['median_sec_per_page']:.1f} |")
    return "\n".join(out)


def build(per_model: dict, split: str = "heldout", pack: str = "federal") -> tuple[str, dict]:
    md, summary = ["# Results" + ("" if pack == "federal" else f" ({pack} pack)"), ""], {}
    for model, items in sorted(per_model.items()):
        items = [x for x in items if x[0]["split"] == split and pack in ("all", x[0]["pack"])]
        if not items:
            continue
        allrows = [r for _, rows in items for r in rows]
        s = score.summarize(allrows)
        g = score.gate(s)
        by_form = score.group(items, lambda m: m["form_type"])
        by_quality = score.group(items, lambda m: m["quality"])
        by_fq = score.group(items, lambda m: f"{m['form_type']} / {m['quality']}")
        boxes = defaultdict(lambda: defaultdict(int))
        for _, rows in items:
            for r in rows:
                boxes[r["box"]][r["outcome"]] += 1
        invalid = sum(not m["valid_json"] for m, _ in items)
        summary[model] = {"split": split, "pack": pack, "documents": len({m["doc_id"] for m, _ in items}), "images": len(items), "gate": g, "totals": s,
                          "invalid_json": invalid, "by_form": by_form, "by_quality": by_quality}
        verdict = "PASS" if g["pass"] else "FAIL"
        md += [f"## {model}: {verdict}", "",
               f"Held-out set: {len(items)} images. Core fields right: {s['core_right']}/{s['core_filled']} = {pct(s['core_right'], s['core_filled'])} "
               f"(gate {score.PASS_RATE:.1%}). Values invented in blank boxes: {s['invented']} of {s['blank']} blank boxes. Unparseable answers: {invalid}.", "",
               "### By form type", "", table(by_form, "form"), "", "### By image quality", "", table(by_quality, "quality"), "",
               "### By form type and image quality", "", table(by_fq, "form / quality"), "", "### By box", "",
               "| box | right | wrong | missed | invented | blank ok |", "|---|---|---|---|---|---|"]
        for b, c in sorted(boxes.items(), key=lambda kv: -(kv[1]["wrong"] + kv[1]["missed"] + kv[1]["invented"])):
            md.append(f"| {b} | {c['right']} | {c['wrong']} | {c['missed']} | {c['invented']} | {c['blank_ok']} |")
        md.append("")
    return "\n".join(md), summary


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--split", default="heldout")
    ap.add_argument("--pack", default="federal", help="federal, a state code in lower case such as ny, or all")
    ap.add_argument("--rotate", action="store_true", help="the runs read one quality per document (bench --rotate); drop log rows outside that sample")
    ap.add_argument("--sample", action="append", default=[], metavar="MODEL=EVERY", help="a model's bench --every value; repeat per model")
    ap.add_argument("--out")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    md, summary = build(load(Path(a.data), a.runs, a.pack, a.rotate, {k: int(v) for k, v in (x.split('=') for x in a.sample)}, split=a.split), a.split, a.pack)
    if a.out:
        Path(a.out).write_text(md)
    if a.json:
        Path(a.json).write_text(json.dumps(summary, indent=1))
    print(md[:3000])


if __name__ == "__main__":
    main()
