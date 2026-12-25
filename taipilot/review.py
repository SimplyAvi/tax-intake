"""What a preparer does on the review screen: confirm, correct, approve. Each step is written to the audit log with preparer and time."""
from __future__ import annotations

import json

from .pipeline import data_of, flags_sig, norm, recheck_doc
from .vault import Vault


class ReviewError(Exception):
    pass


def effective(row) -> str | None:
    return row["value_final"] if row["value_final"] is not None or row["corrected"] else row["value_read"]


def needs_confirm(row) -> bool:
    flags = json.loads(row["flags"])
    return bool(flags) and row["confirmed_sig"] != flags_sig(flags)


def _editable_doc(vault: Vault, doc_id: int):
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    if doc is None:
        raise ReviewError("no such document")
    if doc["status"] != "review":
        raise ReviewError("this document is not open for review")
    return doc


def confirm_field(vault: Vault, preparer: str, doc_id: int, path: str) -> None:
    doc = _editable_doc(vault, doc_id)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path=?", (doc_id, path))
    if row is None:
        raise ReviewError("no such field")
    sig = flags_sig(json.loads(row["flags"]))
    with vault.tx() as c:
        c.execute("UPDATE fields SET confirmed_sig=? WHERE id=?", (sig, row["id"]))
        vault.audit(preparer, "confirm_field", doc["client_id"], doc_id, path, new=effective(row), conn=c)


def correct_field(vault: Vault, preparer: str, doc_id: int, path: str, value: str | None) -> None:
    doc = _editable_doc(vault, doc_id)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path=?", (doc_id, path))
    if row is None:
        raise ReviewError("no such field")
    value = (value or "").strip() or None
    old = effective(row)
    if value == old:
        return confirm_field(vault, preparer, doc_id, path)
    with vault.tx() as c:
        c.execute("UPDATE fields SET value_final=?, corrected=1 WHERE id=?", (value, row["id"]))
        vault.audit(preparer, "correct_field", doc["client_id"], doc_id, path, old=old, new=value, conn=c)
    recheck_doc(vault, doc_id)
    # The preparer typed this value, so it counts as confirmed against the flags it has now; other fields the edit newly flagged ask again.
    row = vault.one("SELECT flags FROM fields WHERE doc_id=? AND path=?", (doc_id, path))
    vault.x("UPDATE fields SET confirmed_sig=? WHERE doc_id=? AND path=?", (flags_sig(json.loads(row["flags"])), doc_id, path))


def use_printed_text(vault: Vault, preparer: str, doc_id: int, path: str) -> None:
    """Take the text printed under the box label as the value, for a field where it matches neither reading."""
    _editable_doc(vault, doc_id)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path=?", (doc_id, path))
    if row is None or row["match"] != "differs" or not row["printed"]:
        raise ReviewError("this field has no different printed text to use")
    correct_field(vault, preparer, doc_id, path, row["printed"])


def use_other_reading(vault: Vault, preparer: str, doc_id: int, path: str) -> None:
    """Take the model's other reading of this box: the second pass when the first is shown, the first when the second is."""
    _editable_doc(vault, doc_id)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path=?", (doc_id, path))
    if row is None:
        raise ReviewError("no such field")
    other = other_reading(row)
    if other is None:
        raise ReviewError("this field has no other reading to use")
    correct_field(vault, preparer, doc_id, path, other)


def other_reading(row) -> str | None:
    """The reading of the two that is not the value now shown, when the two differ."""
    shown = effective(row)
    for v in (row["value_alt"], row["value_read"]):
        if v and v != shown and row["value_alt"] != row["value_read"]:
            return v
    return None


def corrections(vault: Vault, doc_id: int) -> dict[str, dict]:
    """Who typed each box's latest correction and when, from the audit log. Reading the form again or typing it by hand makes new fields with
    corrected=0 and only a correction sets it, so for a field marked corrected the latest entry here is the one that made the value shown."""
    out: dict[str, dict] = {}
    for a in vault.q("SELECT path, preparer, ts FROM audit WHERE doc_id=? AND action='correct_field' ORDER BY id", (doc_id,)):
        out[a["path"]] = {"by": a["preparer"], "at": a["ts"]}
    return out


def typed_by_hand(vault: Vault, doc_id: int) -> bool:
    """A page the model could not classify, whose form a person picked to type its boxes: the model read none of its values."""
    last = vault.one("SELECT action FROM audit WHERE doc_id=? AND action IN ('manual_entry_type', 'change_form_type') ORDER BY id DESC LIMIT 1", (doc_id,))
    return bool(last) and last["action"] == "manual_entry_type"


def model_reads(row) -> list[str | None]:
    """What the model read in this box: its first reading, and its second when that one differs. None is a blank reading."""
    reads = [row["value_read"]]
    if norm(row["kind"], row["value_alt"]) != norm(row["kind"], row["value_read"]):
        reads.append(row["value_alt"])
    return reads


def approve_doc(vault: Vault, preparer: str, doc_id: int) -> int:
    """Approve every field of a document. Refused while a flagged field is still unconfirmed. Returns the number of fields approved."""
    doc = _editable_doc(vault, doc_id)
    rows = vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (doc_id,))
    pending = [r["label"] for r in rows if needs_confirm(r)]
    if pending:
        raise ReviewError(f"{len(pending)} flagged field(s) must be confirmed first, starting with: {pending[0]}")
    with vault.tx() as c:
        for r in rows:
            c.execute("UPDATE fields SET approved=1, value_final=? WHERE id=?", (effective(r), r["id"]))
            vault.audit(preparer, "approve_field", doc["client_id"], doc_id, r["path"], new=effective(r), conn=c)
        c.execute("UPDATE docs SET status='approved', approved_by=?, approved_at=strftime('%s','now') WHERE id=?", (preparer, doc_id))
        vault.audit(preparer, "approve_document", doc["client_id"], doc_id, new=f"{len(rows)} fields", conn=c)
    return len(rows)


def reopen_doc(vault: Vault, preparer: str, doc_id: int) -> None:
    doc = vault.one("SELECT * FROM docs WHERE id=?", (doc_id,))
    if doc is None or doc["status"] != "approved":
        raise ReviewError("only an approved document can be reopened")
    with vault.tx() as c:
        c.execute("UPDATE fields SET approved=0 WHERE doc_id=?", (doc_id,))
        c.execute("UPDATE docs SET status='review', approved_by=NULL, approved_at=NULL WHERE id=?", (doc_id,))
        vault.audit(preparer, "reopen_document", doc["client_id"], doc_id, conn=c)


def doc_data(vault: Vault, doc_id: int) -> dict:
    return data_of(vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (doc_id,)))
