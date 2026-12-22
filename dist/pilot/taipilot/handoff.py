"""Hand-off: the per-client entry sheet, as CSV and PDF, in the screen order of the firm's tax software."""
from __future__ import annotations

import csv
import logging
import io
import json
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .forms import TITLES, box_of
from .review import effective
from .vault import Vault

_BASE = json.loads((Path(__file__).parent / "profiles.json").read_text())
log = logging.getLogger("taipilot.handoff")
PROFILES: dict = {}
SOFTWARE: dict = {}
PROFILES_ERROR: dict = {"msg": None}


def _shape_error(data) -> str | None:
    if not isinstance(data, dict):
        return "the top level must be an object"
    for k, v in data.items():
        if k.startswith("_"):
            continue
        if not isinstance(v, dict) or not isinstance(v.get("first", {}), dict) or not isinstance(v.get("name", ""), str):
            return f"'{k}' must be an object with a name and a 'first' object"
        if any(not isinstance(l, list) or any(not isinstance(x, str) for x in l) for l in v.get("first", {}).values()):
            return f"each list under '{k}' / 'first' must be a list of field names"
    return None


def use_profiles(override: Path | None = None) -> None:
    """Load the shipped screen orders, then the firm's own file from the data folder when there is one. An override replaces the listed
    form lists of a software and may add a software; it lives outside the app folder so a reinstall keeps it. Changed in place so
    modules holding these dicts see the new orders."""
    merged = json.loads(json.dumps(_BASE))
    PROFILES_ERROR["msg"] = None
    custom: dict = {}
    if override and override.is_file():
        try:
            custom = json.loads(override.read_text())
            err = _shape_error(custom)
        except (OSError, ValueError) as e:
            err = str(e)
        if err:  # a typo in the firm's file must not stop the app: keep the shipped orders and say why on the page
            PROFILES_ERROR["msg"] = f"{override.name} in the data folder was not used: {err}. The built-in screen orders are in use."
            log.warning(PROFILES_ERROR["msg"])
            custom = {}
        for k, v in custom.items():
            if k.startswith("_"):
                continue
            mine = merged.setdefault(k, {"name": v.get("name", k), "first": {}})
            mine["name"] = v.get("name", mine["name"])
            mine["first"].update(v.get("first", {}))
    PROFILES.clear(); PROFILES.update(merged)
    SOFTWARE.clear(); SOFTWARE.update({k: v["name"] for k, v in PROFILES.items() if not k.startswith("_")})


use_profiles()


def screen_order(software: str, form_type: str, paths: list[str]) -> list[str]:
    """Paths moved into the software's screen order: the profile's first keys, then everything else as printed.

    A payroll sheet holds several W-2s; each W-2's fields keep together, ordered by the W-2 profile."""
    if software not in SOFTWARE:
        raise KeyError(software)
    first = PROFILES[software]["first"].get("w2" if form_type == "w2_sheet" else form_type, [])
    groups: dict[str, list[str]] = {}
    for p in paths:
        groups.setdefault(p.rsplit(".", 1)[0] if "." in p and p.startswith("w2s[") else "", []).append(p)
    out = []
    for _, group in groups.items():
        by_key = {box_of(p): p for p in group}
        head = [by_key[k] for k in first if k in by_key]
        out += head + [p for p in group if p not in head]
    return out


def sheet(vault: Vault, client_id: int, software: str) -> dict:
    """Approved documents with their filled fields in screen order, and the documents left out because they are not approved yet."""
    docs, left_out = [], []
    n_of: dict[str, int] = {}
    for d in vault.q("SELECT * FROM docs WHERE client_id=? ORDER BY id", (client_id,)):
        if d["status"] != "approved":
            left_out.append({"id": d["id"], "form": TITLES[d["form_type"]], "status": d["status"]})
            continue
        rows = {r["path"]: r for r in vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (d["id"],))}
        n_of[d["form_type"]] = n_of.get(d["form_type"], 0) + 1
        fields = [{"path": p, "label": rows[p]["label"], "box": box_of(p), "value": effective(rows[p])}
                  for p in screen_order(software, d["form_type"], list(rows)) if effective(rows[p]) not in (None, "", "false")]
        docs.append({"id": d["id"], "form": TITLES[d["form_type"]], "form_type": d["form_type"], "number": n_of[d["form_type"]], "fields": fields})
    return {"docs": docs, "left_out": left_out}


def to_csv(client: str, software: str, sh: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["client", "software", "form", "form_number", "screen_order", "box", "field", "value"])
    for d in sh["docs"]:
        for i, f in enumerate(d["fields"], 1):
            w.writerow([client, SOFTWARE[software], d["form"], d["number"], i, f["box"], f["label"], f["value"]])
    return buf.getvalue()


def to_pdf(client: str, software: str, preparer: str, sh: dict) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch, topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                            title=f"Entry sheet - {client}")
    st = getSampleStyleSheet()
    story = [Paragraph(f"Entry sheet: {client}", st["Title"]),
             Paragraph(f"Screen order: {SOFTWARE[software]} &nbsp;&middot;&nbsp; prepared by {preparer} &nbsp;&middot;&nbsp; {datetime.now():%Y-%m-%d %H:%M}", st["Normal"]),
             Paragraph("This sheet holds full identification numbers. Print it only when needed and delete or shred it after entry.", st["Italic"]),
             Spacer(1, 10)]
    for d in sh["docs"]:
        story.append(Paragraph(f"{d['form']} #{d['number']}", st["Heading2"]))
        # A plain string in a table cell never wraps, so a long label would print over its value; a Paragraph wraps inside the column.
        cell = ParagraphStyle("cell", parent=st["Normal"], fontSize=9, leading=11)
        rows = [["#", "Field", "Value"]] + [[str(i), Paragraph(escape(f["label"]), cell), f["value"]] for i, f in enumerate(d["fields"], 1)]
        t = Table(rows, colWidths=[0.4 * inch, 4.0 * inch, 2.6 * inch], repeatRows=1)
        t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
                               ("FONTNAME", (2, 1), (2, -1), "Courier"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [t, Spacer(1, 8)]
    if not sh["docs"]:
        story.append(Paragraph("No approved documents yet.", st["Normal"]))
    if sh["left_out"]:
        story.append(Paragraph("Not included: not approved yet", st["Heading3"]))
        story += [Paragraph(f"{x['form']} ({x['status']})", st["Normal"]) for x in sh["left_out"]]
    doc.build(story)
    return buf.getvalue()
