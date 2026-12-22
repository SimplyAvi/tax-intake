"""The weekly counts report: how many, never who or how much. Only whole numbers and form-type names appear in it."""
from __future__ import annotations

import json
import time
from datetime import datetime

from .forms import TITLES
from .vault import Vault

WEEK = 7 * 24 * 3600


def weekly(vault: Vault, now: float | None = None) -> dict:
    now = now or time.time()
    since = now - WEEK

    def n(sql, *a):
        return vault.one(sql, a)[0]

    by_type = {r["form_type"]: r["n"] for r in vault.q("SELECT form_type, count(*) n FROM docs WHERE created>=? GROUP BY form_type", (since,))}
    actions = {r["action"]: r["n"] for r in vault.q("SELECT action, count(*) n FROM audit WHERE ts>=? GROUP BY action", (since,))}
    return {
        "week_ending": datetime.fromtimestamp(now).strftime("%Y-%m-%d"),
        "files_received": n("SELECT count(*) FROM files WHERE created>=?", since),
        "pages_received": n("SELECT count(*) FROM pages p JOIN files f ON f.id=p.file_id WHERE f.created>=?", since),
        "documents_by_form": {TITLES[k]: v for k, v in sorted(by_type.items())},
        "pages_sent_to_manual_entry": n("SELECT count(*) FROM docs WHERE created>=? AND (status='manual' OR EXISTS (SELECT 1 FROM audit a WHERE a.doc_id=docs.id AND a.action='manual_entry_type'))", since),
        "fields_read": n("SELECT count(*) FROM fields f JOIN docs d ON d.id=f.doc_id WHERE d.created>=? AND f.value_read IS NOT NULL", since),
        "fields_flagged": n("SELECT count(*) FROM fields f JOIN docs d ON d.id=f.doc_id WHERE d.created>=? AND f.flags!='[]'", since),
        "fields_corrected": actions.get("correct_field", 0),
        "fields_approved": actions.get("approve_field", 0),
        "documents_approved": actions.get("approve_document", 0),
        "files_failed": n("SELECT count(*) FROM files WHERE created>=? AND status='error'", since),
        "sign_ins": actions.get("sign_in", 0),
        "failed_sign_ins": actions.get("sign_in_failed", 0),
        "exports": actions.get("export", 0),
    }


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
