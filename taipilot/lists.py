"""The client lists: names split into last and first, client numbers, search, the filters, A to Z letters and pages of 12."""
from __future__ import annotations

import re
import string
from dataclasses import dataclass

PAGE_SIZE = 12
STATUSES = {"review": "To review", "flags": "Has flags", "ready": "Ready to hand off", "none": "No documents"}


def number(cid: int) -> str:
    """The client number a person reads and types: C-0042."""
    return f"C-{cid:04d}"


def split_name(name: str) -> tuple[str, str]:
    """(last, first). Clients are typed as "Pat Example" (last word is the last name) or "Example, Pat"; a suffix such as Jr stays with the last name."""
    name = " ".join(name.split())
    if "," in name:
        last, _, first = name.partition(",")
        return last.strip(), first.strip()
    parts = name.split(" ")
    if len(parts) > 1 and parts[-1].rstrip(".").lower() in ("jr", "sr", "ii", "iii", "iv") and len(parts) > 2:
        return " ".join(parts[-2:]), " ".join(parts[:-2])
    return (parts[-1], " ".join(parts[:-1])) if len(parts) > 1 else (name, "")


def matches(query: str, cid: int, name: str) -> bool:
    """Every word of the query must be found. "Okafor, Dana" puts the words before the comma in the last name and those after it in the first;
    other queries look for each word anywhere in the name or the client number (42, 0042 and C-0042 all find client 42)."""
    q = " ".join(query.lower().split())
    if not q:
        return True
    last, first = (s.lower() for s in split_name(name))
    if "," in q:
        ql, _, qf = q.partition(",")
        return all(w in last for w in ql.split()) and all(w in first for w in qf.split())
    num = number(cid).lower()
    for w in q.split():
        digits = w[2:] if w.startswith("c-") else w
        if digits.isdigit() and (int(digits) == cid or digits == num[2:]):
            continue
        if w not in last and w not in first:
            return False
    return True


def client_id_of(text: str) -> str:
    """The id behind "42", "#42", "0042" or "C-0042"; anything else stays as typed and matches no client."""
    s = text.strip().lstrip("#")
    s = s[2:] if s.lower().startswith("c-") else s
    return str(int(s)) if s.isdigit() else s


@dataclass
class Row:
    id: int
    name: str
    last: str
    first: str
    number: str
    docs: int
    open_docs: int
    approved: int
    flagged: int
    queued: int
    forms: list[str]
    people: list[str]
    activity: float | None
    status: str  # one of STATUSES: where the client stands


def status_of(docs: int, open_docs: int, approved: int, flagged: int) -> str:
    if docs == 0:
        return "none"
    if flagged:
        return "flags"
    if open_docs:
        return "review"
    return "ready" if approved == docs else "review"


def prepared_by(people: str | None) -> list[str]:
    """The preparers assigned to a client; a client with only a reviewer assigned shows the reviewer."""
    by_role: dict[str, list[str]] = {}
    for item in (people or "").split(","):
        if item:
            role, _, name = item.partition(":")
            by_role.setdefault(role, []).append(name)
    return sorted(by_role.get("preparer") or by_role.get("reviewer") or [])


def rows_for(vault, preparer_id: int) -> list[Row]:
    """The clients assigned to this person, with the counts every list column and filter reads."""
    out = []
    for c in vault.q("""SELECT c.id, c.name,
        (SELECT count(*) FROM docs d WHERE d.client_id=c.id) docs,
        (SELECT count(*) FROM docs d WHERE d.client_id=c.id AND d.status IN ('review','manual')) open_docs,
        (SELECT count(*) FROM docs d WHERE d.client_id=c.id AND d.status='approved') approved,
        (SELECT count(*) FROM fields f JOIN docs d ON d.id=f.doc_id WHERE d.client_id=c.id AND f.flags!='[]' AND f.approved=0 AND d.status='review') flagged,
        (SELECT count(*) FROM files f WHERE f.client_id=c.id AND f.status IN ('queued','working')) queued,
        (SELECT group_concat(DISTINCT d.form_type) FROM docs d WHERE d.client_id=c.id) forms,
        (SELECT group_concat(p.role||':'||p.username) FROM assignments a2 JOIN preparers p ON p.id=a2.preparer_id WHERE a2.client_id=c.id AND p.role IN ('preparer','reviewer') AND p.active=1) people,
        (SELECT max(f.created) FROM files f WHERE f.client_id=c.id) activity
        FROM clients c JOIN assignments a ON a.client_id=c.id AND a.preparer_id=? ORDER BY c.name""", (preparer_id,)):
        last, first = split_name(c["name"])
        out.append(Row(c["id"], c["name"], last, first, number(c["id"]), c["docs"], c["open_docs"], c["approved"], c["flagged"], c["queued"],
                       (c["forms"] or "").split(",") if c["forms"] else [], prepared_by(c["people"]), c["activity"],
                       status_of(c["docs"], c["open_docs"], c["approved"], c["flagged"])))
    out.sort(key=lambda r: (r.last.lower(), r.first.lower(), r.id))
    return out


def letter_of(row: Row) -> str:
    ch = row.last[:1].upper()
    return ch if ch in string.ascii_uppercase else "#"


def query_from(params) -> dict:
    """The list's own query parameters, cleaned: anything else in the address is ignored."""
    def s(k):
        return str(params.get(k, "")).strip()
    page = s("page")
    return {"q": s("q"), "preparer": s("preparer"), "form": s("form"), "status": s("status") if s("status") in STATUSES else "",
            "letter": s("letter").upper()[:1] if re.fullmatch(r"[A-Za-z#]", s("letter")) else "", "page": int(page) if page.isdigit() and int(page) > 0 else 1}


def apply(rows: list[Row], f: dict) -> dict:
    """Filter, count each status and letter over what the other filters leave, and cut the page. Counts ignore the status and letter filters themselves
    so a tab shows how many clients it would give."""
    base = [r for r in rows if matches(f["q"], r.id, r.name) and (not f["preparer"] or f["preparer"] in r.people) and (not f["form"] or f["form"] in r.forms)]
    counts = {k: sum(1 for r in base if r.status == k) for k in STATUSES}
    in_status = [r for r in base if not f["status"] or r.status == f["status"]]
    letters = {letter_of(r) for r in in_status}
    shown = [r for r in in_status if not f["letter"] or letter_of(r) == f["letter"]]
    pages = max(1, -(-len(shown) // PAGE_SIZE))
    page = min(f["page"], pages)
    return {"rows": shown[(page - 1) * PAGE_SIZE: page * PAGE_SIZE], "matching": len(shown), "all": len(rows), "counts": counts, "everything": len(base),
            "letters": letters, "page": page, "pages": pages, "first": (page - 1) * PAGE_SIZE + 1 if shown else 0, "last": min(page * PAGE_SIZE, len(shown)),
            "people": sorted({p for r in rows for p in r.people}), "forms": sorted({t for r in rows for t in r.forms})}

