"""Run each persona through intake the way a preparer would: read every document, decide which forms the household must
file, route each box to its line, and check the result against the persona's answer key.

    python -m taxsim.simulate                          # all 25, reading each document's ground truth
    python -m taxsim.simulate --only 04 --show         # also print one persona's forms and line routing
    python -m taxsim.simulate --reader ollama --model qwen3-vl:8b-instruct --quality clean
                                                       # read the rendered packets (python -m taxsim.packet) with a local model

Each run writes data/personas/<persona>/simulation.json and worksheet.md (gitignored). The exit status is 1 when any
persona's forms or lines differ from its answer key, so the truth reader doubles as a check of rules and routing, and a
model reader shows which reading errors reach a return.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from taibench import forms, score
from taibench.forms import MONEY

from . import persona as P
from .catalog import FORMS
from .packet import OUT
from .routing import Routing, route


def _readable_money(v) -> bool:
    try:
        P.num(v)
        return True
    except ValueError:
        return False


def _set(doc: dict, path: str, value):
    """Set a leaf by its iter_leaves path. Persona documents have flat paths (box1) or one section deep (form_1099_int.box1);
    a brokerage statement with no 1099-INT section holds None there, so the section is made when the model read one."""
    *parents, leaf = path.split(".")
    for key in parents:
        if doc.get(key) is None:
            doc[key] = {}
        doc = doc[key]
    doc[leaf] = value


class OllamaReader:
    """Reads a rendered packet with a local vision model through Ollama, as the bench does, and keeps each raw answer
    in a log so a rerun scores and routes again without calling the model."""

    def __init__(self, host: str, model: str, quality: str, data: Path, log: Path):
        from taibench import bench
        self.bench, self.host, self.model, self.quality, self.data, self.log = bench, host, model, quality, data, log
        self.cache = {}
        if log.exists():
            self.cache = {(r["persona"], r["doc_id"]): r for r in map(json.loads, log.open())}

    def read(self, p: dict, docs: list[dict]) -> tuple[list[dict], list[dict]]:
        pkey = P.key(p)
        packet = self.data / pkey / "packet.json"
        if not packet.exists():
            sys.exit(f"{pkey}: no rendered packet at {packet}; run python -m taxsim.packet --only {p['id']:02d} first")
        images = {e["id"]: e["images"][self.quality] for e in json.loads(packet.read_text())["documents"]}
        read, scores = [], []
        for d in docs:
            raw = self.cache.get((pkey, d["id"]))
            if raw is None:
                pages = [(self.data / path).read_bytes() for path in images[d["id"]]]
                prompt = self.bench.PROMPT.format(title=forms.TITLES[d["form_type"]], s="s" if len(pages) > 1 else "")
                try:
                    res = self.bench.chat(self.host, self.model, forms.schema_for(d["form_type"]), prompt, pages)
                except Exception as e:  # a failed call is a document the preparer could not read, not a reason to stop the run
                    res = {"content": "", "seconds": 0.0, "error": repr(e)}
                raw = {"persona": pkey, "doc_id": d["id"], "form_type": d["form_type"], "quality": self.quality, "model": self.model, **res}
                with self.log.open("a") as f:
                    f.write(json.dumps(raw) + "\n")
                self.cache[(pkey, d["id"])] = raw
            answer = score.parse_answer(raw["content"])
            rows = score.score_doc(d["form_type"], d["truth"], answer)
            # Routing reads amounts as numbers; an amount the model wrote in a form no parser accepts is left blank, which
            # is how a preparer would treat a box they cannot read.
            got = json.loads(json.dumps(d["truth"]))
            unreadable = []
            for path, _, f in forms.iter_leaves(d["form_type"], d["truth"]):
                v = score._get(answer, path) if answer is not None else None
                if f.kind == MONEY and not _readable_money(v):
                    unreadable.append(path)
                    v = None
                _set(got, path, v)
            read.append({**d, "truth": got})
            scores.append({"doc_id": d["id"], "form_type": d["form_type"], "parsed": answer is not None, "unreadable": unreadable,
                           "seconds": round(raw.get("seconds", 0.0), 1), **score.summarize(rows),
                           "wrong": [r["box"] for r in rows if r["outcome"] in ("wrong", "missed", "invented")]})
        return read, scores


def check(p: dict, r: Routing) -> dict:
    """Differences between a routing and the persona's answer key; empty lists mean the run matched."""
    exp = p["expected"]
    required = {n.form for n in r.needs if n.required}
    conditional = {n.form for n in r.needs if not n.required}
    lines = []
    for form, want in exp.get("lines", {}).items():
        for line, value in want.items():
            got = r.lines.get(form, {}).get(line)
            if got is None or got.value != value:
                lines.append({"form": form, "line": line, "expected": value, "got": got.value if got else None})
    cited = {s.split(".")[0] for form in r.lines.values() for ln in form.values() for s in ln.sources}
    return {"missing_forms": sorted(set(exp["forms"]) - required), "extra_forms": sorted(required - set(exp["forms"])),
            "missing_conditional": sorted(set(exp.get("conditional", [])) - conditional),
            "extra_conditional": sorted(conditional - set(exp.get("conditional", []))),
            "lines": lines, "routed_but_should_not_be": sorted(cited & set(exp.get("not_routed", [])))}


def problems(c: dict) -> int:
    return sum(len(v) for v in c.values())


def worksheet(p: dict, docs: list[dict], r: Routing, c: dict, scores: list[dict] | None) -> str:
    """The run as a preparer's worksheet: documents in, forms to file with their official links, and each routed line."""
    out = [f"# {p['name']}", "", p["summary"], ""]
    out += ["## Documents", "", "| Document | Form type | Belongs to |", "|---|---|---|"]
    out += [f"| `{d['id']}` | {forms.TITLES[d['form_type']]} | {d['owner']} |" for d in docs]
    out += ["", "## Forms to file", "", "| Form | Needed | Why | 2026 form |", "|---|---|---|---|"]
    for n in r.needs:
        f = FORMS[n.form]
        link = f"[{f.status}]({f.pdf})" if f.pdf else f"{f.status}, see [{f.issuer}]({f.about})"
        out.append(f"| {n.form} {f.title} | {'required' if n.required else 'if it applies'} | {n.reason} | {link} |")
    out += ["", "## Line routing", "", "Each value is moved from a document box or questionnaire answer; nothing here computes tax.", ""]
    for form, lines in r.lines.items():
        out += [f"### {form}", "", "| Line | Value | How | From |", "|---|---|---|---|"]
        out += [f"| {ln} | {v.value} | {v.op} | {', '.join(f'`{s}`' for s in v.sources)} |" for ln, v in lines.items()]
        out.append("")
    if r.computed:
        out += ["## Lines left to compute", "", "| Form | Line | Why it is not routed |", "|---|---|---|"]
        out += [f"| {form} | {ln} | {why} |" for form, notes in r.computed.items() for ln, why in notes]
        out.append("")
    if scores is not None:
        out += ["## Reading", "", "| Document | Filled fields right | Boxes wrong, missed or invented |", "|---|---|---|"]
        out += [f"| `{s['doc_id']}` | {s['filled_right']} of {s['filled']} | {', '.join(s['wrong']) or 'none'} |" for s in scores]
        out.append("")
    out += ["## Answer key", ""]
    if not problems(c):
        out.append("Forms and every expected line match the answer key.")
    else:
        out += [f"- {k.replace('_', ' ').capitalize()}: {', '.join(v)}" for k, v in c.items() if v and k != "lines"]
        if c["lines"]:
            out += [""] * bool(out[-1]) + ["| Form | Line | Answer key | This run |", "|---|---|---|---|"]
            out += [f"| {d['form']} | {d['line']} | {d['expected']} | {d['got'] or 'blank'} |" for d in c["lines"]]
    return "\n".join(out) + "\n"


def _as_json(r: Routing) -> dict:
    return {"forms": [{"form": n.form, "required": n.required, "reason": n.reason} for n in r.needs],
            "lines": {form: {ln: vars(v) for ln, v in lines.items()} for form, lines in r.lines.items()},
            "computed": {form: [{"line": ln, "why": why} for ln, why in notes] for form, notes in r.computed.items()}}


def run(p: dict, reader=None, out: Path = OUT) -> dict:
    truth = P.documents(p)
    docs, scores = reader.read(p, truth) if reader else (truth, None)
    r = route(p, docs)
    c = check(p, r)
    pkey = P.key(p)
    (out / pkey).mkdir(parents=True, exist_ok=True)
    result = {"persona": pkey, "name": p["name"], "reader": "truth" if reader is None else f"{reader.model} on {reader.quality} scans",
              "documents": [{"id": d["id"], "form_type": d["form_type"], "owner": d["owner"]} for d in truth], **_as_json(r), "reading": scores,
              "check": c}
    (out / pkey / "simulation.json").write_text(json.dumps(result, indent=1))
    (out / pkey / "worksheet.md").write_text(worksheet(p, truth, r, c, scores))
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", nargs="*", help="persona ids, such as 01 05")
    ap.add_argument("--show", action="store_true", help="print each persona's worksheet")
    ap.add_argument("--reader", choices=["truth", "ollama"], default="truth")
    ap.add_argument("--model", default="qwen3-vl:8b-instruct")
    ap.add_argument("--quality", default="clean", choices=["clean", "phone", "fax"])
    ap.add_argument("--host", default="http://localhost:11434")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--log", help="where the model reader keeps raw answers; default runs/taxsim-<model>-<quality>.jsonl")
    a = ap.parse_args(argv)
    out = Path(a.out)
    reader = None
    if a.reader == "ollama":
        log = Path(a.log) if a.log else P.ROOT / "runs" / f"taxsim-{a.model.replace(':', '-').replace('/', '-')}-{a.quality}.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        reader = OllamaReader(a.host, a.model, a.quality, out, log)
    failed = 0
    print(f"{'persona':34} {'docs':>4} {'forms':>5} {'lines':>5} {'to compute':>10}  answer key")
    for p in P.all_personas():
        if a.only and f"{p['id']:02d}" not in a.only:
            continue
        res = run(p, reader, out)
        n = problems(res["check"])
        failed += n > 0
        read = ""
        if res["reading"] is not None:
            right = sum(s["filled_right"] for s in res["reading"])
            filled = sum(s["filled"] for s in res["reading"])
            read = f"  read {right}/{filled} fields right"
        print(f"{res['persona']:34} {len(res['documents']):>4} {len(res['forms']):>5} {sum(map(len, res['lines'].values())):>5} "
              f"{sum(map(len, res['computed'].values())):>10}  {'match' if not n else f'{n} differences'}{read}")
        if a.show:
            print((out / res["persona"] / "worksheet.md").read_text())
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
