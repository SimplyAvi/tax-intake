"""The weekly counts report: how many, never who or how much. Only whole numbers and form-type names appear in it."""
from __future__ import annotations

import json
import time
from datetime import datetime

from .forms import TITLES, box_of
from .vault import Vault

WEEK = 7 * 24 * 3600


def weekly(vault: Vault, now: float | None = None) -> dict:
    now = now or time.time()
    since = now - WEEK

    def n(sql, *a):
        return vault.one(sql, a)[0]

    by_type = {r["form_type"]: r["n"] for r in vault.q("SELECT form_type, count(*) n FROM docs WHERE created>=? GROUP BY form_type", (since,))}
    actions = {r["action"]: r["n"] for r in vault.q("SELECT action, count(*) n FROM audit WHERE ts>=? GROUP BY action", (since,))}
    corrected = {}
    for r in vault.q("SELECT d.form_type, a.path FROM audit a JOIN docs d ON d.id=a.doc_id WHERE a.action='correct_field' AND a.ts>=?", (since,)):
        key = f"{TITLES[r['form_type']]} {box_of(r['path'])}"
        corrected[key] = corrected.get(key, 0) + 1
    # Minutes from a client's first upload this week to their last approval, listed longest first with no name or number to tell clients apart.
    spans = sorted(((r["last"] - r["first"]) / 60 for r in vault.q(
        """SELECT (SELECT min(created) FROM files f WHERE f.client_id=d.client_id AND f.created>=?) first, max(a.ts) last
           FROM audit a JOIN docs d ON d.id=a.doc_id WHERE a.action='approve_document' AND a.ts>=? GROUP BY d.client_id""", (since, since))
        if r["first"] is not None), reverse=True)
    return {
        "week_ending": datetime.fromtimestamp(now).strftime("%Y-%m-%d"),
        "files_received": n("SELECT count(*) FROM files WHERE created>=?", since),
        "pages_received": n("SELECT count(*) FROM pages p JOIN files f ON f.id=p.file_id WHERE f.created>=?", since),
        "documents_by_form": {TITLES[k]: v for k, v in sorted(by_type.items())},
        "pages_sent_to_manual_entry": n("SELECT count(*) FROM docs WHERE created>=? AND (status='manual' OR EXISTS (SELECT 1 FROM audit a WHERE a.doc_id=docs.id AND a.action='manual_entry_type'))", since),
        "fields_read": n("SELECT count(*) FROM fields f JOIN docs d ON d.id=f.doc_id WHERE d.created>=? AND f.value_read IS NOT NULL", since),
        "fields_flagged": n("SELECT count(*) FROM fields f JOIN docs d ON d.id=f.doc_id WHERE d.created>=? AND f.flags!='[]'", since),
        "fields_corrected": actions.get("correct_field", 0),
        "fields_corrected_by_form_and_box": dict(sorted(corrected.items())),
        "minutes_per_approved_client": {f"client {i}": max(0, round(m)) for i, m in enumerate(spans, 1)},
        "fields_approved": actions.get("approve_field", 0),
        "documents_approved": actions.get("approve_document", 0),
        "files_failed": n("SELECT count(*) FROM files WHERE created>=? AND status='error'", since),
        "sign_ins": actions.get("sign_in", 0),
        "failed_sign_ins": actions.get("sign_in_failed", 0),
        "exports": actions.get("export", 0),
    }


def bars(counts: dict) -> list[dict]:
    """Rows for a bar chart: name, count and the bar's length in percent of the longest."""
    top = max(counts.values(), default=0)
    return [{"name": k, "n": n, "pct": round(100 * n / top) if top else 0} for k, n in counts.items()]


def tiles(rep: dict) -> list[dict]:
    docs = sum(rep["documents_by_form"].values())
    return [{"label": "Files received", "n": rep["files_received"]}, {"label": "Pages received", "n": rep["pages_received"]},
            {"label": "Documents read", "n": docs}, {"label": "Values read", "n": rep["fields_read"]},
            {"label": "Values flagged", "n": rep["fields_flagged"], "tone": "warn" if rep["fields_flagged"] else ""},
            {"label": "Values corrected", "n": rep["fields_corrected"]}, {"label": "Documents approved", "n": rep["documents_approved"], "tone": "good" if rep["documents_approved"] else ""},
            {"label": "Entry sheets exported", "n": rep["exports"]}]


def render(rep: dict) -> str:
    lines = [f"Tax intake weekly counts, week ending {rep['week_ending']}", ""]
    for k, v in rep.items():
        if k == "week_ending":
            continue
        if isinstance(v, dict):
            lines.append(f"{k.replace('_', ' ')}:")
            lines += [f"  {name}: {count}" for name, count in v.items()] or ["  none"]
        else:
            lines.append(f"{k.replace('_', ' ')}: {v}")
    return "\n".join(lines) + "\n"


def write(vault: Vault, reports_dir, now: float | None = None):
    rep = weekly(vault, now)
    reports_dir.mkdir(parents=True, exist_ok=True)
    p = reports_dir / f"weekly-{rep['week_ending']}.txt"
    p.write_text(render(rep))
    (reports_dir / f"weekly-{rep['week_ending']}.json").write_text(json.dumps(rep, indent=2))
    return p, rep
