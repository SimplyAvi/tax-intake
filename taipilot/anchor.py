"""Place each value the model read on the page by finding its printed text in the lines Apple Vision reads, not by asking the model where it is.

A value printed more than once (the same amount in boxes 1, 3 and 5; NY in two address blocks) takes the copy under its own box label, or the copy
nearest its own party's address block on forms whose boxes carry no fixed label here. A box whose label has a printed amount under it that matches
neither reading is reported as `differs`, with the printed text, instead of outlining some other copy of the value. Line 2 of a W-2's boxes 15 to 20
is looked for below line 1's figure under the same label, so it is never checked against line 1. On a photo or fax, a figure beside a label (the
next box's) never wins over the figure on the same row under the label itself."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

FOUND, DIFFERS, MISSING = "found", "differs", "missing"
PAD_X, PAD_Y = 5, 3  # thousandths of the page; Vision's boxes are tight on the glyphs

# The start of each W-2 box's printed label, for the keys that carry no box number of their own.
W2_LABEL = {
    "employee_ssn": "a Employee", "employer_ein": "b Employer", "employer_name": "c Employer", "employer_street": "c Employer", "employer_city": "c Employer",
    "employer_state": "c Employer", "employer_zip": "c Employer", "control_number": "d Control", "employee_first_name": "e Employee",
    "employee_last_name": "Last name", "employee_street": "e Employee", "employee_city": "e Employee", "employee_state": "e Employee",
    "employee_zip": "e Employee", "state1_code": "15 State", "state1_employer_id": "15 State", "state2_code": "15 State", "state2_employer_id": "15 State",
}
PARTIES = ("payer", "recipient", "lender", "borrower", "beneficiary", "employer", "employee", "broker")
# After a character-for-character misread such as O for 0, a number is still the same number.
LOOKALIKE = str.maketrans({"O": "0", "o": "0", "D": "0", "l": "1", "I": "1", "|": "1", "i": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "g": "9", "q": "9"})
AMOUNT_LINE = re.compile(r"^[\s$]*[0-9OolI|SBZ][0-9OolI|SBZ.,\s]*$")
TIN_LINE = re.compile(r"^[\s0-9OolI|SBZ-]{7,}$")
# Only a printed figure that is whole (cents on an amount, nine digits on an identification number) can contradict a reading; a torn one is a reader glitch.
CLEAN_FIGURE = {"money": re.compile(r"-?\d{1,3}(,\d{3})*\.\d{2}|-?\d+\.\d{2}"), "tin": re.compile(r"\d{2}-\d{7}|\d{3}-\d{2}-\d{4}|\d{9}")}
BOX_NUMBER = re.compile(r"^box(\d+[a-z]?)_")
# A W-2 prints boxes 15 to 20 on two rows under one label each; these keys are the second row's.
W2_LINE2 = re.compile(r"(?:state|local|locality)2(?:_|$)")


def n(s) -> str:
    return re.sub(r"[^0-9a-z]", "", str(s).lower())


def digits(s: str) -> str:
    return re.sub(r"[^0-9]", "", str(s).translate(LOOKALIKE))


@dataclass
class Placement:
    page: int
    box: list[int] | None
    match: str
    printed: str | None = None


@dataclass
class Item:
    path: str
    kind: str
    read: str | None
    alt: str | None


def _pad(b):
    return [max(0, b[0] - PAD_X), max(0, b[1] - PAD_Y), min(1000, b[2] + PAD_X), min(1000, b[3] + PAD_Y)]


def _sub_box(line, start, end):
    b, total = line["box"], max(len(line["text"]), 1)
    return [round(b[0] + (b[2] - b[0]) * start / total), b[1], round(b[0] + (b[2] - b[0]) * end / total), b[3]]


def copies(value: str, lines: list[dict], page: int) -> list[dict]:
    """Every place `value` is printed: a whole line, or a stretch of a line bounded by non-alphanumerics."""
    pat = re.compile(r"(?<![0-9A-Za-z])" + re.escape(value.strip()) + r"(?![0-9A-Za-z])", re.I)
    out = []
    for x in lines:
        if n(x["text"]) == n(value):
            out.append({"page": page, "box": x["box"], "text": x["text"], "whole": True})
        elif (m := pat.search(x["text"])):
            out.append({"page": page, "box": _sub_box(x, m.start(), m.end()), "text": x["text"], "whole": False})
    return out


def _label_pattern(key: str, form_type: str):
    """A regex that finds the printed label of a box in a line, or None when the key has no fixed label."""
    leaf = key.rsplit(".", 1)[-1]
    if form_type in ("w2", "w2_sheet") and leaf in W2_LABEL:
        return re.compile(r"(?:^|\s)" + re.escape(W2_LABEL[leaf]), re.I)
    if (m := BOX_NUMBER.match(leaf)):
        num = m.group(1)
        if form_type in ("w2", "w2_sheet") and leaf.startswith(("box12", "box13", "box14")) and num[:2] in ("12", "13", "14"):
            return re.compile(r"(?:^|\s)" + re.escape(num) + r"(?![0-9])", re.I)
        return re.compile(r"(?:^|\s)" + re.escape(num) + r"\s+[A-Za-z]", re.I)
    return None


def labels(pattern, lines: list[dict]) -> list[list[int]]:
    """Boxes of the printed label, ordered top to bottom then left to right. A line that holds two labels ("18 Local wages 19 Local income tax")
    gives each its own stretch of the line."""
    out = []
    for x in lines:
        m = pattern.search(x["text"])
        if not m:
            continue
        start = m.start() + (1 if x["text"][m.start()].isspace() else 0)
        nxt = re.search(r"\s\d{1,2}[a-z]?\s+[A-Z]", x["text"][m.end():])
        end = m.end() + nxt.start() if nxt else len(x["text"])
        out.append(_sub_box(x, start, end) if (start > 0 or nxt) else list(x["box"]))
    return sorted(out, key=lambda b: (round(b[1] / 8), b[0]))


def _shared(b: list[int], label: list[int]) -> int:
    """How much width a line shares with the label itself; zero or less for a line beside it."""
    return min(b[2], label[2]) - max(b[0], label[0])


def _same_row(a: list[int], b: list[int]) -> bool:
    return 2 * (min(a[3], b[3]) - max(a[1], b[1])) >= min(a[3] - a[1], b[3] - b[1])


def under(label: list[int], lines: list[dict], skip: re.Pattern | None = None) -> dict | None:
    """The line below a label that sits in its column: the nearest row, and in it the line sharing the most width with the label.

    The column reaches a little past the label's edges, and there the next box's figure can sit a few thousandths higher than this box's own on a
    photo or fax, enough to fall in a nearer row (box 16's figure beside box 17's label). So a nearest line that shares no width with the label
    gives way to a line on the same row that lies mostly under the label. Same row means their heights overlap by at least half the shorter one: a
    box's own figure beside its label (box 6's, right of "6 Medicare tax withheld") only touches the next label down on a tilted photo, and must not
    give way to it. Mostly under means at least half its width: on a payroll sheet the next box's figure can straddle a short label's edge."""
    best, best_key, column = None, None, []
    for x in lines:
        b = x["box"]
        overlap = min(b[2], label[2] + 40) - max(b[0], label[0] - 20)
        gap = b[1] - label[3]
        if overlap <= 0.3 * (b[2] - b[0]) or not -8 <= gap <= 110 or b[1] <= label[1]:
            continue
        if skip and skip.search(x["text"]):
            continue
        column.append(x)
        key = (round(gap / 15), -_shared(b, label))
        if best_key is None or key < best_key:
            best, best_key = x, key
    if best and _shared(best["box"], label) <= 0:
        b = best["box"]
        row = [x for x in column if _same_row(x["box"], b) and 2 * _shared(x["box"], label) >= x["box"][2] - x["box"][0]]
        if row:
            return max(row, key=lambda x: _shared(x["box"], label))
    return best


def below_first_row(label: list[int], lines: list[dict], skip: re.Pattern | None = None) -> list[int]:
    """Where line 2 of a W-2's boxes 15 to 20 starts: a flat label at the foot of line 1's figure, so whatever looks under it, or picks the copy
    nearest below it, reaches the second row and never line 1's figure. Line 1's figure is one that shares width with the label itself, and the
    flat label spans only that shared width: under() also reaches a little past the label's edges, where the next box's figure can sit a few
    thousandths higher than this box's on a photo or fax and win. With nothing printed under the label, the label itself."""
    first = under(label, [x for x in lines if min(x["box"][2], label[2]) > max(x["box"][0], label[0])], skip)
    if not first:
        return label
    b = first["box"]
    return [max(label[0], b[0]), b[3], min(label[2], b[2]), b[3]]


def leading_figure(line: dict) -> dict:
    """A figure followed by a word on the same line ("5,428.70 NYC", box 19 beside box 20) is cut to the figure."""
    m = re.match(r"^(\s*[$]?[0-9OolI|SBZ][0-9OolI|SBZ.,]*)\s+[A-Za-z]{2,}", line["text"])
    if not m:
        return line
    return {"text": m.group(1).strip(), "box": _sub_box(line, m.start(1), m.end(1))}


def _copies_anywhere(value: str, pages: list[list[dict]]) -> list[dict]:
    """Copies of a value on any page. A value printed on several lines ("NYPFL 150.02" over "NYSDI 31.20") is found where its first line is."""
    first = next((p.strip() for p in value.splitlines() if p.strip()), value)
    out = []
    for pi, lines in enumerate(pages):
        out += copies(first, lines, pi)
    return out


def _party(path: str) -> str | None:
    p = path.rsplit(".", 1)[-1].split("_")[0]
    return p if p in PARTIES else None


def _addr_line_ok(path: str, cand: dict, zip_value: str | None) -> bool:
    """A city, state or ZIP is printed on the line that ends the address ("Rego Park, NY 11374"), never on the name line that may repeat it."""
    leaf = path.rsplit(".", 1)[-1]
    if not leaf.endswith(("_city", "_state", "_zip")):
        return True
    if zip_value and n(zip_value) and n(zip_value) in n(cand["text"]):
        return True
    return bool(re.search(r"[A-Za-z]\W+[A-Z]{2}\W+\d{5}", cand["text"]))


def place(form_type: str, items: list[Item], pages: list[list[dict]]) -> dict[str, Placement]:
    """One Placement per item that has a value; page indexes count from 0."""
    zips = {_party(i.path): i.read for i in items if i.path.endswith("_zip") and i.read}
    out: dict[str, Placement] = {}
    taken: set[tuple] = set()
    singles: dict[str, list[dict]] = {}  # the party's fields that are printed once, to find where the party's address block is
    prepared = []
    for it in items:
        if it.kind == "bool" or (not it.read and not it.alt):
            continue  # a check box has no printed text to find
        vals = [v for v in (it.read, it.alt) if v]
        cands: list[dict] = []
        for v in vals:
            cands += _copies_anywhere(v, pages)
        prepared.append((it, vals, cands))
        if (p := _party(it.path)) and len(cands) == 1:
            singles.setdefault(p, []).append(cands[0])
    for it, vals, cands in prepared:
        out[it.path] = _one(form_type, it, vals, cands, pages, zips, singles, taken)
    return out


def _one(form_type, it: Item, vals, cands, pages, zips, singles, taken) -> Placement:
    pat = _label_pattern(it.path, form_type)
    label = None
    if pat:
        for pi, lines in enumerate(pages):
            ls = labels(pat, lines)
            if ls:
                idx = _index_of(it.path)
                lb = ls[idx] if idx is not None and idx < len(ls) else ls[0]
                if form_type in ("w2", "w2_sheet") and W2_LINE2.search(it.path.rsplit(".", 1)[-1]):
                    lb = below_first_row(lb, lines, pat)
                label = (pi, lb)
                break
    party = _party(it.path)
    if party and it.path.rsplit(".", 1)[-1].endswith(("_city", "_state", "_zip")):
        cands = [c for c in cands if _addr_line_ok(it.path, c, zips.get(party))] or cands
    # An amount or number with a printed figure under its label: that figure is the answer, whatever else the page prints.
    if label and it.kind in ("money", "tin"):
        pi, lb = label
        u = under(lb, pages[pi], skip=pat)
        u = leading_figure(u) if u and it.kind == "money" else u
        shape = AMOUNT_LINE if it.kind == "money" else TIN_LINE
        if u and shape.match(u["text"]) and re.search(r"[0-9]", u["text"]):
            if any(digits(u["text"]) == digits(v) and digits(v) for v in vals):
                return Placement(pi, _pad(u["box"]), FOUND)
            clean = re.sub(r"\s+", "", u["text"].translate(LOOKALIKE)).lstrip("$")
            if CLEAN_FIGURE[it.kind].fullmatch(clean):
                return Placement(pi, _pad(u["box"]), DIFFERS, clean)
    if label and it.kind in ("money", "tin"):
        # Under the label there is a reader glitch ("1,924.8ął" for 1,924.89): close enough to a reading, with no clean figure to contradict it.
        pi, lb = label
        u = under(lb, pages[pi], skip=pat)
        u = leading_figure(u) if u and it.kind == "money" else u
        if u and any(_close(u["text"], v) for v in vals):
            return Placement(pi, _pad(u["box"]), FOUND)
    if cands:
        return _choose(it, cands, label, singles.get(party or "", []), taken)
    if label and it.kind in ("text", "code"):
        pi, lb = label
        u = under(lb, pages[pi], skip=pat)
        if u and any(SequenceMatcher(None, n(u["text"]), n(v)).ratio() >= 0.88 for v in vals):
            return Placement(pi, _pad(u["box"]), FOUND)
    return Placement(0, None, MISSING)


def _close(printed: str, value: str) -> bool:
    a, b = digits(re.sub(r"[^\x20-\x7e]", "", printed)), digits(value)
    return bool(a and b) and SequenceMatcher(None, a, b).ratio() >= 0.85


def _index_of(path: str) -> int | None:
    m = re.search(r"\[(\d+)\]", path)
    return int(m.group(1)) if m else None


def _choose(it: Item, cands: list[dict], label, singles: list[dict], taken: set) -> Placement:
    if len(cands) > 1:
        whole = [c for c in cands if c["whole"]]
        pool = whole or cands
        free = [c for c in pool if (c["page"], tuple(c["box"])) not in taken] or pool
        if label:
            pi, lb = label
            on_page = [c for c in free if c["page"] == pi] or free
            below = [c for c in on_page if c["box"][1] >= lb[1] - 5] or on_page
            pick = min(below, key=lambda c: abs(c["box"][1] - lb[3]) + 0.5 * max(0, lb[0] - c["box"][2]) + 0.5 * max(0, c["box"][0] - (lb[2] + 120)))
        elif singles:
            ay = sum(s["box"][1] for s in singles) / len(singles)
            pick = min(free, key=lambda c: abs(c["box"][1] - ay))
        else:
            pick = free[0]
    else:
        pick = cands[0]
    taken.add((pick["page"], tuple(pick["box"])))
    return Placement(pick["page"], _pad(pick["box"]), FOUND)
