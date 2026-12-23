"""Where a check looked: the boxes a finding concerns, so the review page can outline them and the client page can show them together."""
from __future__ import annotations

import json

from .pipeline import data_of

# For a finding on one box, the other boxes whose numbers its rule uses (the rule is in checks.py).
INPUTS = {
    "ss_wages_over_base": ["box7_ss_tips"],
    "ss_tax_rate": ["box3_ss_wages", "box7_ss_tips"],
    "ss_tax_missing": ["box3_ss_wages", "box7_ss_tips"],
    "ss_wages_missing": ["box4_ss_tax"],
    "medicare_tax_rate": ["box5_medicare_wages"],
    "medicare_tax_missing": ["box5_medicare_wages"],
    "medicare_wages_missing": ["box6_medicare_tax"],
    "r_taxable_over_gross": ["box1_gross_distribution"],
    "r_withheld_over_gross": ["box1_gross_distribution"],
    "part_over_whole": ["box1a_ordinary_dividends"],
    "ssa_net": ["box3_benefits_paid", "box4_benefits_repaid"],
}


def inputs_of(code: str | None, path: str) -> list[str]:
    """The boxes (on the same form, or the same W-2 of a payroll sheet) whose numbers the check named by `code` uses for the box at `path`."""
    prefix = path.rpartition(".")[0] + "." if "." in path else ""
    return [prefix + k for k in INPUTS.get(code or "", [])]


def doc_check_boxes(finding) -> list[tuple[int, str]]:
    """Boxes for a finding that belongs to one document: its own box first, then the boxes its rule used."""
    if not finding["doc_id"] or not finding["path"]:
        return []
    return [(finding["doc_id"], finding["path"])] + [(finding["doc_id"], p) for p in inputs_of(finding["code"], finding["path"])]


def client_check_boxes(vault, client_id: int, finding) -> list[tuple[int, str | None]]:
    """Boxes for a check across a client's documents. A missing form has none; unread pages are the whole page (no box); a duplicate is the payer and first amount of each copy."""
    if finding["code"] == "manual_entry":
        return [(d["id"], None) for d in vault.q("SELECT id FROM docs WHERE client_id=? AND form_type='other'", (client_id,))]
    if finding["code"] != "duplicate_form":
        return []
    out = []
    for d in vault.q("SELECT id, form_type FROM docs WHERE client_id=? AND form_type NOT IN ('other','w2_sheet','statement')", (client_id,)):
        data = data_of(vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (d["id"],)))
        payer_key = next((k for k in ("employer_ein", "payer_tin", "lender_tin") if data.get(k)), None)
        amount_key = next((k for k in ("box1_wages", "box1_interest_income", "box1_gross_distribution", "box1_nonemployee_compensation") if data.get(k)), None)
        if payer_key and amount_key and str(data[payer_key]) in finding["message"]:
            out += [(d["id"], payer_key), (d["id"], amount_key)]
    return out


def as_query(boxes: list[tuple[int, str | None]], doc_id: int) -> str:
    """The `show` parameter of the review page: the paths in `boxes` that belong to `doc_id`."""
    return ",".join(p for d, p in boxes if d == doc_id and p)


def page_of(page_ids_json: str, index: int | None) -> int | None:
    ids = json.loads(page_ids_json)
    return ids[index or 0] if ids and 0 <= (index or 0) < len(ids) else (ids[0] if ids else None)
