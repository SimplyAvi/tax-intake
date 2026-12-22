"""Run a local vision model over generated documents through Ollama and log every raw answer.

    python -m taibench.bench --data data --model qwen3.8:27b --split heldout --out runs/qwen3.8-27b.jsonl

The log keeps the raw model text, so scoring can be redone without calling the model again.
"""
from __future__ import annotations

import argparse
import base64
import json
import time
import urllib.request
from pathlib import Path

from . import forms, states

PROMPT = """You are reading {title}. The image{s} may be a clean scan, a phone photo or a fax.
Fill in the JSON from what is printed on it.
- Copy every amount exactly as printed, with its decimal point and cents, as text, for example "1,234.56". Leave out the dollar sign.
- Copy identification numbers exactly as printed.
- If a box is empty, or the form has no such box, use null. Never guess, calculate or copy a value from another box.
- A check box is true only when it is marked.
- Do not read values from the instructions, headings or from other forms."""


def chat(host: str, model: str, schema: dict, prompt: str, images: list[bytes], timeout: int = 1800) -> dict:
    body = {"model": model, "stream": False, "think": False, "format": schema, "keep_alive": "60m",
            "options": {"temperature": 0, "seed": 0, "num_ctx": 12288 if len(images) > 1 else 8192, "num_predict": 6000},
            "messages": [{"role": "user", "content": prompt, "images": [base64.b64encode(i).decode() for i in images]}]}
    req = urllib.request.Request(f"{host}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read())
    return {"content": data.get("message", {}).get("content", ""), "seconds": time.time() - t0, "load_seconds": data.get("load_duration", 0) / 1e9,
            "prompt_tokens": data.get("prompt_eval_count"), "output_tokens": data.get("eval_count"), "done_reason": data.get("done_reason")}


def load_manifest(data: Path) -> list[dict]:
    return [json.loads(line) for line in open(data / "manifest.jsonl")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", default="heldout", choices=["heldout", "train", "all"])
    ap.add_argument("--pack", default="federal", help="federal, a state code in lower case such as ny, or all")
    ap.add_argument("--qualities", default="clean,phone,fax")
    ap.add_argument("--out", required=True)
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--rotate", action="store_true", help="read each document in one quality only, rotating through --qualities by document order")
    ap.add_argument("--every", type=int, default=1, help="take every Nth selected document (a sample of a large split)")
    a = ap.parse_args(argv)
    data, out = Path(a.data), Path(a.out)
    states.load_all()
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        done = {(r["doc_id"], r["quality"]) for r in map(json.loads, open(out))}
    docs = [d for d in load_manifest(data) if (a.split == "all" or d["split"] == a.split) and a.pack in ("all", d.get("pack", "federal"))][:: a.every]
    if a.limit:
        docs = docs[: a.limit]
    with open(out, "a") as log:
        quals = a.qualities.split(",")
        for n, d in enumerate(docs, 1):
            for q in ([quals[(n - 1) % len(quals)]] if a.rotate else quals):
                if (d["doc_id"], q) in done:
                    continue
                images = [(data / p).read_bytes() for p in d["images"][q]]
                prompt = PROMPT.format(title=forms.TITLES[d["form_type"]], s="s" if len(images) > 1 else "")
                try:
                    res = chat(a.host, a.model, forms.schema_for(d["form_type"]), prompt, images)
                except Exception as e:  # a failed call is a scored miss, not a reason to stop a multi-hour run
                    res = {"content": "", "seconds": 0.0, "error": repr(e)}
                log.write(json.dumps({"doc_id": d["doc_id"], "form_type": d["form_type"], "layout": d["layout"], "quality": q, "model": a.model,
                                      "pages": len(images), **res}) + "\n")
                log.flush()
            print(f"[{n}/{len(docs)}] {d['doc_id']}", flush=True)


if __name__ == "__main__":
    main()
