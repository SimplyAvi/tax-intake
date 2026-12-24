"""Intake, classify, read twice, find each value on the page, check. Everything a file goes through before a preparer sees it."""
from __future__ import annotations

import hashlib
import json
import re
import time
from decimal import Decimal, InvalidOperation

from . import anchor, checks, imaging, ocr, ollama
from .config import Settings
from .forms import FORM_TYPES, TITLES, leaves
from .vault import Vault

CLASSES = [*FORM_TYPES, "other"]

CLASSIFY_PROMPT = """Which kind of tax document is this page? Answer with one value of "form".
- w2: one Form W-2 Wage and Tax Statement
- w2_sheet: a payroll company's page holding two or more W-2s
- 1099int: Form 1099-INT Interest Income
- 1099div: Form 1099-DIV Dividends and Distributions
- 1099nec: Form 1099-NEC Nonemployee Compensation
- 1099r: Form 1099-R Distributions From Pensions, Annuities, Retirement or Profit-Sharing Plans, IRAs, Insurance Contracts, etc.
- 1098: Form 1098 Mortgage Interest Statement, not Form 1098-E, 1098-T or 1098-VLI
- ssa1099: Form SSA-1099 Social Security Benefit Statement
- statement: a page of a consolidated brokerage tax statement (1099-INT and 1099-DIV sections, composite 1099)
- other: anything else, such as a cover page, a letter, instructions, a blank page or a form not listed above (for example Form 1099-B, 1099-G, 1099-K, 1099-SA, 1098-E, 1098-T or 1098-VLI)"""
# Each 1099 has its own line with its printed title. With the four on one line ("the IRS Form 1099 named INT, DIV, NEC or R"), qwen3.8:27b
# answered 1099int for 15 of 21 synthetic 1099-R pages at the 1,024-pixel classify size; with a line each it named all 21. The 1098 and other
# lines name the look-alike forms the app does not read, which the one-line-per-form wording otherwise called 1098.
CLASSIFY_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["form"], "properties": {"form": {"type": "string", "enum": CLASSES}}}

READ_PROMPT = """You are reading {title}. The image{s} may be a clean scan, a phone photo or a fax.
Fill in the JSON from what is printed on it.
- Copy every amount exactly as printed, with its decimal point and cents, as text, for example "1,234.56". Leave out the dollar sign.
- Copy identification numbers exactly as printed.
- If a box is empty, or the form has no such box, use null. Never guess, calculate or copy a value from another box.
- A check box is true only when it is marked.
- Do not read values from the instructions, headings or from other forms."""

AMOUNT_RE = re.compile(r"[^0-9.\-]")


def norm(kind: str, v) -> str | None:
    """A form of the value two reads can be compared in: amounts as numbers, identifiers without punctuation, text without case or spacing."""
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    s = str(v).strip()
    if kind == "money":
        try:
            return str(Decimal(AMOUNT_RE.sub("", s)))
        except InvalidOperation:
            return s.lower()
    if kind in ("tin", "code"):
        return re.sub(r"[^0-9a-z]", "", s.lower())
    return re.sub(r"\s+", " ", s.lower())


def to_text(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def set_path(data: dict, path: str, value) -> None:
    node, parts = data, re.findall(r"[^.\[\]]+|\[\d+\]", path)
    for i, part in enumerate(parts):
        last = i == len(parts) - 1
        nxt = parts[i + 1] if not last else None
        key = int(part[1:-1]) if part.startswith("[") else part
        if isinstance(key, int):
            while len(node) <= key:
                node.append({})
            if last:
                node[key] = value
            else:
                node = node[key]
        else:
            if last:
                node[key] = value
            else:
                node = node.setdefault(key, [] if nxt and nxt.startswith("[") else {})


def data_of(rows) -> dict:
    """Rebuild the nested document from its field rows, using each field's final value, else the value read."""
    d: dict = {}
    for r in rows:
        v = r["value_final"] if r["value_final"] is not None or r["corrected"] else r["value_read"]
        if r["kind"] == "bool" and v is not None:
            v = v == "true"
        set_path(d, r["path"], v)
    return d


def flags_sig(flags) -> str:
    return hashlib.sha1(json.dumps(flags, sort_keys=True).encode()).hexdigest()


def ingest(vault: Vault, client_id: int, name: str, data: bytes, source: str, preparer: str) -> tuple[int | None, str]:
    """Split a file into pages and queue it. Returns (file id, note); a file already received for this client returns (None, note)."""
    pages = imaging.split_pages(name, data)
    digest = imaging.sha256(data)
    if vault.one("SELECT 1 FROM files WHERE client_id=? AND sha256=?", (client_id, digest)):
        return None, f"{name} was already received for this client"
    with vault.tx() as c:
        fid = c.execute("INSERT INTO files(client_id,name,kind,sha256,source,created) VALUES(?,?,?,?,?,?)",
                        (client_id, name, imaging.kind_of(name), digest, source, time.time())).lastrowid
        for i, p in enumerate(pages):
            c.execute("INSERT INTO pages(file_id,idx,mime,image,w,h) VALUES(?,?,?,?,?,?)", (fid, i, p.mime, p.data, p.w, p.h))
        vault.audit(preparer, "upload", client_id=client_id, new=f"{name} ({len(pages)} pages, {source})", conn=c)
    return fid, f"{name}: {len(pages)} page(s) queued"


def client_id_for(vault: Vault, name: str) -> int:
    name = name.strip() or "Unassigned"
    row = vault.one("SELECT id FROM clients WHERE name=?", (name,))
    return row["id"] if row else vault.x("INSERT INTO clients(name,created) VALUES(?,?)", (name, time.time()))


def classify_page(s: Settings, image: bytes) -> str:
    small = imaging.scaled_png(image, s.classify_side)
    return ollama.chat(s.ollama_host, s.model, CLASSIFY_SCHEMA, CLASSIFY_PROMPT, [small]).get("form", "other")


def read_pass(s: Settings, form_type: str, images: list[bytes], scale: int) -> dict:
    from .forms import schema_for
    prompt = READ_PROMPT.format(title=TITLES[form_type] if form_type != "w2_sheet" else "a payroll company's page of W-2 Wage and Tax Statements",
                                s="s" if len(images) > 1 else "")
    scaled = [imaging.scaled_png(i, scale) for i in images]
    out = ollama.chat(s.ollama_host, s.model, schema_for(form_type), prompt, scaled)
    return out if isinstance(out, dict) else {}


def printed_flag(row) -> dict | None:
    """A field whose printed text under its box label is neither of the two readings is flagged like a disagreement until the value is the printed text."""
    if row["match"] != anchor.DIFFERS or not row["printed"]:
        return None
    effective = row["value_final"] if row["value_final"] is not None or row["corrected"] else row["value_read"]
    if norm(row["kind"], effective) == norm(row["kind"], row["printed"]):
        return None
    seen = " and ".join(dict.fromkeys(f"{v}" for v in (row["value_read"], row["value_alt"]) if v)) or "blank"
    return {"kind": "printed", "level": "warn", "printed": row["printed"], "msg": f"the printed text reads {row['printed']}, not {seen}"}


def _flags_for(kind_flags: dict, finds: list[checks.Finding]) -> dict[str, list]:
    out: dict[str, list] = {}
    for path, why in kind_flags.items():
        out.setdefault(path, []).append({"kind": "differ", "level": "warn", "msg": why})
    for f in finds:
        if f.path:
            out.setdefault(f.path, []).append({"kind": "check", "level": f.level, "msg": f.message, "code": f.code})
    return out


def recheck_doc(vault: Vault, doc_id: int) -> None:
    """Re-run the checks over the current values and update each field's flags. A field confirmed earlier asks again only if its flags changed."""
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    rows = vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (doc_id,))
    finds = checks.check_document(doc["form_type"], data_of(rows))
    differ = {r["path"]: f"the two reads differ: {r['value_read'] or 'blank'} and {r['value_alt'] or 'blank'}"
              for r in rows if r["flags"] and any(f["kind"] == "differ" for f in json.loads(r["flags"]))}
    flags = _flags_for(differ, finds)
    for r in rows:
        if (f := printed_flag(r)):
            flags.setdefault(r["path"], []).insert(0, f)
    with vault.tx() as c:
        for r in rows:
            c.execute("UPDATE fields SET flags=? WHERE id=?", (json.dumps(flags.get(r["path"], [])), r["id"]))
        c.execute("DELETE FROM findings WHERE doc_id=?", (doc_id,))
        for f in finds:
            c.execute("INSERT INTO findings(client_id,doc_id,path,level,code,message) VALUES(?,?,?,?,?,?)", (doc["client_id"], doc_id, f.path, f.level, f.code, f.message))
    refresh_client(vault, doc["client_id"])


def refresh_client(vault: Vault, client_id: int) -> None:
    docs = []
    for d in vault.q("SELECT * FROM docs WHERE client_id=? AND status!='error'", (client_id,)):
        if d["form_type"] != "other":
            docs.append({"form_type": d["form_type"], "data": data_of(vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (d["id"],)))})
    expected = json.loads(vault.one("SELECT expected FROM clients WHERE id=?", (client_id,))["expected"])
    other = vault.one("SELECT count(*) n FROM pages p JOIN files f ON f.id=p.file_id WHERE f.client_id=? AND p.form_class='other' AND "
                      "NOT EXISTS (SELECT 1 FROM docs d WHERE d.id=p.doc_id AND d.form_type!='other')", (client_id,))["n"]
    finds = checks.client_findings(docs, expected, other)
    with vault.tx() as c:
        c.execute("DELETE FROM findings WHERE client_id=? AND doc_id IS NULL", (client_id,))
        for f in finds:
            c.execute("INSERT INTO findings(client_id,doc_id,path,level,code,message) VALUES(?,?,?,?,?,?)", (client_id, None, f.path, f.level, f.code, f.message))


def store_fields(vault: Vault, doc_id: int, form_type: str, a: dict, b: dict, places: dict[str, anchor.Placement]) -> None:
    """Insert one row per field. The first read is the value shown; a differing second read is kept and flags the field. A field also keeps the page
    and box of its printed text and whether it was found, differs from the printed text, or is not on the page."""
    la = {p: (label, kind, v) for p, label, kind, v in leaves(form_type, a)}
    lb = {p: (label, kind, v) for p, label, kind, v in leaves(form_type, b)}
    order = list(la) + [p for p in lb if p not in la]
    with vault.tx() as c:
        for n, path in enumerate(order):
            label, kind, va = la.get(path, lb.get(path))[0], la.get(path, lb.get(path))[1], la.get(path, (0, 0, None))[2]
            vb = lb.get(path, (0, 0, None))[2]
            differ = norm(kind, va) != norm(kind, vb)
            flags = [{"kind": "differ", "level": "warn", "msg": f"the two reads differ: {to_text(va) or 'blank'} and {to_text(vb) or 'blank'}"}] if differ else []
            pl = places.get(path)
            row = {"match": pl.match if pl else None, "printed": pl.printed if pl else None, "kind": kind, "value_read": to_text(va), "value_alt": to_text(vb),
                   "value_final": None, "corrected": 0}
            if (f := printed_flag(row)):
                flags.insert(0, f)
            c.execute("INSERT INTO fields(doc_id,path,label,kind,ord,value_read,value_alt,flags,bbox,page,match,printed) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                      (doc_id, path, label, kind, n, to_text(va), to_text(vb), json.dumps(flags), json.dumps(pl.box) if pl and pl.box else None,
                       pl.page if pl else None, row["match"], row["printed"]))


def place_values(s: Settings, form_type: str, vault: Vault, page_ids: list[int], a: dict, b: dict) -> dict[str, anchor.Placement]:
    """Find each value read on its page by its printed text, reading every page with the text reader the settings name. Best effort: review works without."""
    la = {p: (kind, v) for p, _, kind, v in leaves(form_type, a)}
    lb = {p: v for p, _, _, v in leaves(form_type, b)}
    items = []
    for path, (kind, va) in la.items():
        vb = lb.get(path)
        alt = to_text(vb) if norm(kind, va) != norm(kind, vb) else None
        items.append(anchor.Item(path, kind, to_text(va) if va not in (None, "", False) else None, alt))
    try:
        pages = []
        for pid in page_ids:
            p = vault.one("SELECT mime, image FROM pages WHERE id=?", (pid,))
            pages.append(ocr.read_lines(s.home / "bin", p["image"], ".jpg" if p["mime"] == "image/jpeg" else ".png", s.text_reader))
        return anchor.place(form_type, items, pages)
    except (ocr.OcrUnavailable, ValueError):
        return {}  # outlines are a convenience; reading and review must not fail without them


def group_pages(pages: list) -> list[tuple[str, list]]:
    """Consecutive brokerage-statement pages are one document; every other page is its own."""
    groups: list[tuple[str, list]] = []
    for p in pages:
        if groups and p["form_class"] == "statement" and groups[-1][0] == "statement":
            groups[-1][1].append(p)
        else:
            groups.append((p["form_class"], [p]))
    return groups


def read_doc(vault: Vault, s: Settings, doc_id: int) -> None:
    """Read a document's pages against its form type, twice at two scales, and put it up for review. Fields of an earlier read are replaced."""
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    form_type, ids = doc["form_type"], json.loads(doc["page_ids"])
    images = [vault.one("SELECT image FROM pages WHERE id=?", (pid,))["image"] for pid in ids]
    a = read_pass(s, form_type, images, s.scales[0])
    b = read_pass(s, form_type, images, s.scales[1])
    places = place_values(s, form_type, vault, ids, a, b) if s.locate else {}
    with vault.tx() as c:
        for table in ("fields", "findings"):
            c.execute(f"DELETE FROM {table} WHERE doc_id=?", (doc_id,))
    store_fields(vault, doc_id, form_type, a, b, places)
    recheck_doc(vault, doc_id)
    vault.x("UPDATE docs SET status='review' WHERE id=?", (doc_id,))


def process_file(vault: Vault, s: Settings, file_id: int) -> None:
    """Classify the file's new pages, make them documents, and read every document of the file still waiting to be read: new ones, ones a failed
    run left unfinished, and ones a preparer gave another form type."""
    f = vault.one("SELECT * FROM files WHERE id=?", (file_id,))
    vault.x("UPDATE files SET status='working', error=NULL WHERE id=?", (file_id,))
    try:
        pages = vault.q("SELECT id, idx, form_class, image FROM pages WHERE file_id=? ORDER BY idx", (file_id,))
        for p in pages:
            if p["form_class"] is None:
                cls = classify_page(s, p["image"])
                vault.x("UPDATE pages SET form_class=? WHERE id=?", (cls, p["id"]))
        pages = vault.q("SELECT id, idx, form_class, image FROM pages WHERE file_id=? AND doc_id IS NULL ORDER BY idx", (file_id,))
        for form_type, group in group_pages(pages):
            ids = [p["id"] for p in group]
            status = "manual" if form_type == "other" else "reading"
            doc_id = vault.x("INSERT INTO docs(client_id,file_id,form_type,status,page_ids,model,created) VALUES(?,?,?,?,?,?,?)",
                             (f["client_id"], file_id, form_type, status, json.dumps(ids), s.model, time.time()))
            vault.x(f"UPDATE pages SET doc_id=? WHERE id IN ({','.join('?' * len(ids))})", (doc_id, *ids))
        for d in vault.q("SELECT id FROM docs WHERE file_id=? AND status='reading' ORDER BY id", (file_id,)):
            read_doc(vault, s, d["id"])
        refresh_client(vault, f["client_id"])
        # A preparer may change a form type while this file is being read; that document waits in 'reading', so the file goes back in the queue
        # instead of being marked done. One statement, so a change made at the same moment cannot fall between the check and the update.
        vault.x("UPDATE files SET status=CASE WHEN EXISTS (SELECT 1 FROM docs WHERE file_id=? AND status='reading') THEN 'queued' ELSE 'done' END WHERE id=?",
                (file_id, file_id))
    except Exception as e:
        vault.x("UPDATE files SET status='error', error=? WHERE id=?", (str(e)[:300], file_id))
        raise


def set_manual_type(vault: Vault, doc_id: int, form_type: str, preparer: str) -> None:
    """A page the model called 'other': the preparer picks the form and types its boxes by hand."""
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    if doc["status"] != "manual" or form_type not in FORM_TYPES:
        raise ValueError("this document is not waiting for manual entry")
    n = 0
    with vault.tx() as c:
        c.execute("UPDATE docs SET form_type=?, status='review' WHERE id=?", (form_type, doc_id))
        for path, label, kind, _ in leaves(form_type, {} if form_type != "w2_sheet" else {"w2s": [{}]}):
            c.execute("INSERT INTO fields(doc_id,path,label,kind,ord) VALUES(?,?,?,?,?)", (doc_id, path, label, kind, n))
            n += 1
        vault.audit(preparer, "manual_entry_type", doc["client_id"], doc_id, new=form_type, conn=c)
    recheck_doc(vault, doc_id)


def change_type(vault: Vault, doc_id: int, form_type: str, preparer: str) -> None:
    """The preparer says the page is another form: it is queued to be read again against that form's boxes. What was read, corrected and
    confirmed under the old type is dropped, because those boxes belong to the wrong form. A page waiting for manual entry can be read this way too."""
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    if doc is not None and doc["status"] == "reading" and doc["form_type"] == form_type:
        return  # the same request sent twice, as a double click on the button does
    if doc is None or doc["status"] not in ("review", "manual"):
        raise ValueError("only a form waiting for review or manual entry can change its type; reopen an approved form first")
    if form_type not in FORM_TYPES or form_type == doc["form_type"]:
        raise ValueError("pick a different form type")
    with vault.tx() as c:
        for table in ("fields", "findings"):
            c.execute(f"DELETE FROM {table} WHERE doc_id=?", (doc_id,))
        c.execute("UPDATE docs SET form_type=?, status='reading' WHERE id=?", (form_type, doc_id))
        c.execute("UPDATE files SET status='queued', error=NULL WHERE id=? AND status!='working'", (doc["file_id"],))
        vault.audit(preparer, "change_form_type", doc["client_id"], doc_id, old=doc["form_type"], new=form_type, conn=c)
    refresh_client(vault, doc["client_id"])
