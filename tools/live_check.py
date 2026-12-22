"""Run one synthetic document through the app's real pipeline against the real model, and score it against the ground truth.

    python tools/live_check.py --data data --doc-id 0005-w2_2026 --out evidence-folder

Needs Ollama on 127.0.0.1 with the model pulled and a bench data set (python -m taibench.generate). Fake people only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from taipilot import config, forms, pipeline  # noqa: E402
from taipilot.vault import Vault  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--doc-id", required=True)
    ap.add_argument("--quality", default="clean")
    ap.add_argument("--model", default="qwen3.8:27b")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    rows = {r["doc_id"]: r for r in map(json.loads, open(Path(a.data) / "manifest.jsonl"))}
    row = rows[a.doc_id]
    truth = json.loads((Path(a.data) / row["truth"]).read_text())["fields"]
    img_path = Path(a.data) / row["images"][a.quality][0]
    a.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        s = config.Settings(home=Path(td) / "home", model=a.model).validate()
        v = Vault(s)
        v.create("live check passphrase")
        cid = pipeline.client_id_for(v, "Live check")
        fid, _ = pipeline.ingest(v, cid, img_path.name, img_path.read_bytes(), "upload", "live-check")
        t0 = time.time()
        pipeline.process_file(v, s, fid)
        seconds = time.time() - t0
        doc = v.one("SELECT * FROM docs")
        fields = v.q("SELECT * FROM fields ORDER BY ord")
        truth_leaves = {p: val for p, _, _, val in forms.leaves(row["form_type"], truth)}
        right = wrong = 0
        misses = []
        for f in fields:
            want, got = truth_leaves.get(f["path"]), f["value_read"]
            if want in (None, False, "") and got in (None, "", "false"):
                continue
            if pipeline.norm(f["kind"], want) == pipeline.norm(f["kind"], got):
                right += 1
            else:
                wrong += 1
                misses.append({"path": f["path"], "want": want, "got": got})
        flagged = [{"path": f["path"], "flags": [x["msg"] for x in json.loads(f["flags"])]} for f in fields if f["flags"] != "[]"]
        boxes = {f["path"]: json.loads(f["bbox"]) for f in fields if f["bbox"]}
        img = Image.open(img_path).convert("RGB")
        d = ImageDraw.Draw(img)
        w, h = img.size
        for path, (x1, y1, x2, y2) in boxes.items():
            d.rectangle([x1 * w / 1000, y1 * h / 1000, x2 * w / 1000, y2 * h / 1000], outline=(224, 38, 45), width=3)
        img.save(a.out / f"{a.doc_id}-boxes.png")
        report = {"doc_id": a.doc_id, "quality": a.quality, "model": a.model, "classified_as": doc["form_type"], "expected_form": row["form_type"], "seconds": round(seconds, 1),
                  "fields_right": right, "fields_wrong": wrong, "misses": misses, "flagged": flagged, "boxes_returned": len(boxes), "filled_fields": right + wrong}
        (a.out / f"{a.doc_id}-live.json").write_text(json.dumps(report, indent=2))
        print(json.dumps(report, indent=2))
        v.lock()


if __name__ == "__main__":
    main()
