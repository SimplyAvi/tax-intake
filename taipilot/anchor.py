"""Place each value the model read on the page by finding its printed text in the lines Apple Vision reads, not by asking the model where it is.

A value printed more than once (the same amount in boxes 1, 3 and 5; NY in two address blocks) takes the copy under its own box label, or the copy
nearest its own party's address block on forms whose boxes carry no fixed label here. A value whose box label the page prints once, at the start of
its line, is looked for only inside that box: below the label, up to the next box's label below it and the next box's label beside it. A box whose
label has a printed amount under it that matches neither reading, or a text that is a shortened form of the reading (PITTSBURG for PITTSBURGH), is
reported as `differs`, with the printed text; with no copy inside the box the value is `missing`, never outlined on a copy in another box or address
block. Line 2 of a W-2's boxes 15 to 20 is looked for below line 1's figure under the same label, so it is never checked against line 1. On a photo
or fax, a figure beside a label (the next box's) never wins over the figure on the same row under the label itself."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

FOUND, DIFFERS, MISSING = "found", "differs", "missing"
PAD_X, PAD_Y = 5, 3  # thousandths of the page; Vision's boxes are tight on the glyphs
# How far a box reaches below its label, and right of it, when no other box's label closes it first (thousandths of the page). A W-2's employee
# address ends about 95 below its label; box 12's amount starts about 115 right of a "12b" label.
BOX_DEPTH, BOX_REACH = 130, 150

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
# A label starts its line, or is a numbered label after another label on it ("18 Local wages 19 Local income tax"), and a box number is followed
# by a capital or nothing. A box number inside a sentence ("BOX 3 MINUS BOX 4", "Page 1 of 1", "5 years") is not one, nor "Last name" at the end
# of a payroll sheet's "e Employee's first name and initial Last name", whose box holds the whole name under its first words.
LABEL_HEAD = re.compile(r"^\s*(?:\d{1,2}[a-z]?|[a-f])\s+[A-Z]")
NUMBERED = re.compile(r"\d{1,2}[a-z]?(?:\s+[A-Z]|\s*$)")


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


def hits(pattern, lines: list[dict]) -> list[tuple[list[int], bool]]:
    """(box, whether it heads its line) of every match of the label, ordered top to bottom then left to right. A line that holds two labels
    ("18 Local wages 19 Local income tax") gives each its own stretch of the line."""
    out = []
    for x in lines:
        m = pattern.search(x["text"])
        if not m:
            continue
        start = m.start() + (1 if x["text"][m.start()].isspace() else 0)
        nxt = re.search(r"\s\d{1,2}[a-z]?\s+[A-Z]", x["text"][m.end():])
        end = m.end() + nxt.start() if nxt else len(x["text"])
        numbered = bool(NUMBERED.match(x["text"], start))
        head = (numbered or not x["text"][start].isdigit()) and (not x["text"][:start].strip() or bool(numbered and LABEL_HEAD.match(x["text"])))
        out.append((_sub_box(x, start, end) if (start > 0 or nxt) else list(x["box"]), head))
    return sorted(out, key=lambda h: (round(h[0][1] / 8), h[0][0]))


def _shared(b: list[int], label: list[int]) -> int:
    """How much width a line shares with the label itself; zero or less for a line beside it."""
    return min(b[2], label[2]) - max(b[0], label[0])


def _same_row(a: list[int], b: list[int]) -> bool:
    return 2 * (min(a[3], b[3]) - max(a[1], b[1])) >= min(a[3] - a[1], b[3] - b[1])


def under(label: list[int], lines: list[dict], skip: re.Pattern | None = None, box: list[int] | None = None) -> dict | None:
    """The line below a label that sits in its column: the nearest row, and in it the line sharing the most width with the label. With the
    label's box known, only a line inside it.

    The column reaches a little past the label's edges, and there the next box's figure can sit a few thousandths higher than this box's own on a
    photo or fax, enough to fall in a nearer row (box 16's figure beside box 17's label). So a nearest line that shares no width with the label
    gives way to a line on the same row that lies mostly under the label. Same row means their heights overlap by at least half the shorter one: a
    box's own figure beside its label (box 6's, right of "6 Medicare tax withheld") only touches the next label down on a tilted photo, and must not
    give way to it. Mostly under means at least half its width: on a payroll sheet the next box's figure can straddle a short label's edge."""
    best, best_key, column = None, None, []
    for x in lines:
        b = x["box"]
        if box and not inside(b, box):
            continue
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


def trailing_text(line: dict) -> dict:
    """A word after an amount on the same line ("3,894.24 PITTSBURG", box 19 beside box 20 on a phone photo) is cut to the word."""
    m = re.match(r"^\s*[$]?[0-9][0-9,]*\.\d{2}\s+([A-Za-z].*?)\s*$", line["text"])
    if not m:
        return line
    return {"text": m.group(1), "box": _sub_box(line, m.start(1), m.end(1))}


def shortened(printed: str, value: str) -> bool:
    """The printed text and the reading are the same word cut at a different length, as a narrow box prints PITTSBURG for PITTSBURGH. A reader
    glitch changes or garbles letters instead, so the printed text must be plain characters."""
    if not re.fullmatch(r"[\x20-\x7e]+", printed.strip()):
        return False
    a, b = sorted((n(printed), n(value)), key=len)
    return 2 <= len(a) < len(b) and b.startswith(a) and len(a) >= 0.6 * len(b)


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


def own_label(path: str, form_type: str, pages: list[list[dict]]):
    """(page, box, sure) of the printed label of this key's box, or None when the key has no fixed label or the label is not printed. The label
    is sure when its page prints it once, heading its line. Otherwise the label taken may be a box number in a sentence, or on a payroll sheet
    another W-2's: the sheet's labels are taken in reading order, which a missed label or a slightly lower row reorders."""
    pat = _label_pattern(path, form_type)
    if not pat:
        return None
    for pi, lines in enumerate(pages):
        hs = hits(pat, lines)
        if hs:
            idx = _index_of(path)
            box = hs[idx][0] if idx is not None and idx < len(hs) else hs[0][0]
            return pi, box, idx is None and len(hs) == 1 and hs[0][1]
    return None


def box_of(label: list[int], others: list[list[int]]) -> list[int]:
    """The printed box a label heads: down to the next label below it in its own column, then right to the next label beside that stretch.
    Only the sure labels of the form's own keys close a box, so a street number that looks like a label ("3 Park Ave") does not cut one short."""
    nxt = min((o for o in others if o[1] > label[3] - 2 and o[0] < label[2] and o[2] > label[0]), key=lambda o: o[1], default=None)
    top = nxt[1] if nxt else label[3] + BOX_DEPTH
    beside = [o[0] for o in others if o[0] >= label[2] - 5 and o[1] < top - 8 and o[3] > label[1]]  # not the row of labels that closes it
    # The box ends at the middle of the next label: on a tilted photo a long label's box starts higher at one end than at the other, and the
    # amount at the right end of this box sits below where that label starts.
    return [label[0] - 10, label[1] - 5, min(beside + [label[2] + BOX_REACH]), (nxt[1] + nxt[3]) / 2 if nxt else top]


def inside(b: list[int], box: list[int]) -> bool:
    """Whether printed text belongs to a box. Its middle, not its edge, must be right of the box's left side: the box to the left prints its
    amount flush against the line between them, which a tilted photo moves under this box's label."""
    return (b[0] + b[2]) / 2 >= box[0] and b[0] < box[2] and box[1] <= b[1] and (b[1] + b[3]) / 2 < box[3]


def place(form_type: str, items: list[Item], pages: list[list[dict]]) -> dict[str, Placement]:
    """One Placement per item that has a value; page indexes count from 0."""
    zips = {_party(i.path): i.read for i in items if i.path.endswith("_zip") and i.read}
    owned = {i.path: own_label(i.path, form_type, pages) for i in items}
    page_labels: dict[int, list[list[int]]] = {}
    for lab in owned.values():
        if lab and lab[2] and lab[1] not in page_labels.setdefault(lab[0], []):
            page_labels[lab[0]].append(lab[1])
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
        lab = owned[it.path]
        label = lab[:2] if lab else None
        box = box_of(lab[1], [b for b in page_labels[lab[0]] if b != lab[1]]) if lab and lab[2] else None
        if lab and form_type in ("w2", "w2_sheet") and W2_LINE2.search(it.path.rsplit(".", 1)[-1]):
            label = (lab[0], below_first_row(lab[1], pages[lab[0]], _label_pattern(it.path, form_type)))
        out[it.path] = _one(form_type, it, vals, cands, pages, zips, singles, taken, label, box)
    return out


def _one(form_type, it: Item, vals, cands, pages, zips, singles, taken, label, box) -> Placement:
    pat = _label_pattern(it.path, form_type)
    party = _party(it.path)
    if party and it.path.rsplit(".", 1)[-1].endswith(("_city", "_state", "_zip")):
        cands = [c for c in cands if _addr_line_ok(it.path, c, zips.get(party))] or cands
    if box:
        cands = [c for c in cands if c["page"] == label[0] and inside(c["box"], box)]
    # An amount or number with a printed figure under its label: that figure is the answer, whatever else the page prints.
    if label and it.kind in ("money", "tin"):
        pi, lb = label
        u = under(lb, pages[pi], skip=pat, box=box)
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
        u = under(lb, pages[pi], skip=pat, box=box)
        u = leading_figure(u) if u and it.kind == "money" else u
        if u and any(_close(u["text"], v) for v in vals):
            return Placement(pi, _pad(u["box"]), FOUND)
    if cands:
        return _choose(it, cands, label, singles.get(party or "", []), taken)
    if label and it.kind in ("text", "code"):
        pi, lb = label
        u = under(lb, pages[pi], skip=pat, box=box)
        u = trailing_text(u) if u else u
        if box and u and any(shortened(u["text"], v) for v in vals):
            return Placement(pi, _pad(u["box"]), DIFFERS, u["text"].strip())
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
