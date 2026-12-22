"""Code checks on what the model read. Plain rules, no model: each finding names the field it concerns.

A finding has level "error" (cannot be right as read) or "warn" (unusual, a person should look). Every finding flags its field for
one-by-one confirmation in the review screen.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from .config import SS_WAGE_BASE
from .forms import TITLES, leaves

SS_RATE = Decimal("0.062")
MEDICARE_RATE = Decimal("0.0145")
ADDL_MEDICARE_RATE = Decimal("0.009")
ADDL_MEDICARE_THRESHOLD = Decimal("200000")
TOLERANCE = Decimal("0.02")  # employers round each pay period, so a year's tax can sit a cent or two off the rate

STATES = set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY "
             "AS GU MP PR VI".split())
# W-2 box 12 codes. TA, TP and TT are the 2026 codes for tax-favored tips, overtime pay and the like.
BOX12 = set("A B C D E F G H J K L M N P Q R S T V W Y Z AA BB DD EE FF GG HH II TA TP TT".split())
# 1099-R box 7 codes.
R_CODES = set("1 2 3 4 5 6 7 8 9 A B C D E F G H J K L M N P Q R S T U W Y".split())
# Treasury tipped occupation codes (irs.gov/TTOC, 71 codes), printed in W-2 box 14b and 1099-NEC box 1c.
TTOC = {f"{c}{n:02d}" for c, last in ((1, 10), (2, 11), (3, 4), (4, 9), (5, 10), (6, 11), (7, 6), (8, 10)) for n in range(1, last + 1)}
EIN_PREFIXES = {f"{n:02d}" for n in (*range(1, 7), *range(10, 17), *range(20, 28), *range(30, 49), *range(50, 69), *range(71, 78), *range(80, 89), *range(90, 96), 98, 99)}
ITIN_GROUPS = {f"{n:02d}" for n in (*range(50, 66), *range(70, 89), *range(90, 93), *range(94, 100))}

EIN_ONLY = {"employer_ein"}
SSN_ONLY = {"employee_ssn", "beneficiary_ssn"}


@dataclass(frozen=True)
class Finding:
    path: str | None
    level: str
    code: str
    message: str


def money(v) -> Decimal | None:
    if v is None or str(v).strip() == "":
        return None
    s = str(v).replace("$", "").replace(",", "").replace(" ", "")
    if not re.fullmatch(r"-?\d+(\.\d{1,2})?", s):
        raise ValueError(v)
    return Decimal(s)


def _cents(d: Decimal) -> Decimal:
    return d.quantize(Decimal("0.01"), ROUND_HALF_UP)


def check_tin(key: str, v: str) -> Finding | None:
    s = v.strip()
    if re.fullmatch(r"[Xx*]{3}-[Xx*]{2}-\d{4}|[Xx*]{2}-[Xx*]{3}\d{4}", s):
        return None  # a form may print the recipient's number truncated
    if key in EIN_ONLY or (key not in SSN_ONLY and re.fullmatch(r"\d{2}-\d{7}", s)):
        if not re.fullmatch(r"\d{2}-\d{7}", s):
            return Finding(key, "error", "ein_format", f"'{s}' is not an employer ID number (00-0000000)")
        if s[:2] not in EIN_PREFIXES:
            return Finding(key, "warn", "ein_prefix", f"{s[:2]} is not a prefix the IRS issues")
        return None
    m = re.fullmatch(r"(\d{3})-(\d{2})-(\d{4})", s)
    if not m:
        return Finding(key, "error", "ssn_format", f"'{s}' is not a social security number (000-00-0000)")
    area, group, serial = m.groups()
    if area in ("000", "666") or group == "00" or serial == "0000":
        return Finding(key, "error", "ssn_invalid", "this social security number has a part that is never issued")
    if area[0] == "9" and group not in ITIN_GROUPS:
        return Finding(key, "error", "ssn_invalid", "numbers starting with 9 are individual taxpayer numbers with a middle part the IRS does not issue")
    return None


def _form_tins(form_type: str, data: dict):
    for path, _, kind, val in leaves(form_type, data):
        if kind == "tin" and val not in (None, ""):
            yield path, val


def _each_w2(form_type: str, data: dict):
    if form_type == "w2":
        yield "", data
    elif form_type == "w2_sheet":
        for i, item in enumerate(data.get("w2s") or []):
            yield f"w2s[{i}].", item


def check_w2(p: str, w: dict) -> list[Finding]:
    out: list[Finding] = []

    def f(key, level, code, msg):
        out.append(Finding(p + key, level, code, msg))

    def val(key):
        try:
            return money(w.get(key))
        except ValueError:
            return None

    box3, box4, box5, box6, box7 = (val(k) for k in ("box3_ss_wages", "box4_ss_tax", "box5_medicare_wages", "box6_medicare_tax", "box7_ss_tips"))
    base = Decimal(SS_WAGE_BASE)
    # Social security tax covers wages and reported tips together, and the two together stop at the base.
    ss_pay = None if box3 is None and box7 is None else (box3 or Decimal(0)) + (box7 or Decimal(0))
    if ss_pay is not None and ss_pay > base:
        f("box3_ss_wages", "error", "ss_wages_over_base", f"boxes 3 and 7 together are above the 2026 social security wage base of {base:,.2f}")
    if ss_pay is not None and box4 is not None:
        want = _cents(SS_RATE * min(ss_pay, base))
        if abs(box4 - want) > TOLERANCE:
            f("box4_ss_tax", "error", "ss_tax_rate", f"box 4 should be 6.2% of boxes 3 and 7 together (up to {base:,.2f}), which is {want:,.2f}; read {box4:,.2f}")
    elif ss_pay is not None and ss_pay > 0 and box4 is None:
        f("box4_ss_tax", "warn", "ss_tax_missing", "box 3 or 7 has an amount but box 4 is blank")
    elif box4 is not None and ss_pay is None:
        f("box3_ss_wages", "warn", "ss_wages_missing", "box 4 has tax but boxes 3 and 7 are blank")
    if box5 is not None and box6 is not None:
        want = _cents(MEDICARE_RATE * box5)
        want_addl = want + _cents(ADDL_MEDICARE_RATE * max(box5 - ADDL_MEDICARE_THRESHOLD, Decimal(0)))
        if min(abs(box6 - want), abs(box6 - want_addl)) > TOLERANCE:
            f("box6_medicare_tax", "error", "medicare_tax_rate", f"box 6 should be 1.45% of box 5, which is {want:,.2f}; read {box6:,.2f}")
    elif box5 is not None and box5 > 0 and box6 is None:
        f("box6_medicare_tax", "warn", "medicare_tax_missing", "box 5 has wages but box 6 is blank")
    elif box6 is not None and box5 is None:
        f("box5_medicare_wages", "warn", "medicare_wages_missing", "box 6 has tax but box 5 is blank")
    for s in "abcd":
        code, amt = w.get(f"box12{s}_code"), w.get(f"box12{s}_amount")
        if code and str(code).strip().upper() not in BOX12:
            f(f"box12{s}_code", "error", "box12_code", f"'{code}' is not a box 12 code")
        elif code and amt in (None, ""):
            f(f"box12{s}_amount", "warn", "box12_amount_missing", f"box 12{s} has code {code} but no amount")
        elif amt not in (None, "") and not code:
            f(f"box12{s}_code", "warn", "box12_code_missing", f"box 12{s} has an amount but no code")
    check_ttoc(out, p + "box14b_tipped_occupation_codes", w.get("box14b_tipped_occupation_codes"))
    return out


def check_ttoc(out: list[Finding], path: str, value) -> None:
    for code in re.split(r"[,;\s]+", str(value or "").strip()):
        if code and code not in TTOC:
            out.append(Finding(path, "warn", "ttoc_code", f"'{code}' is not a Treasury tipped occupation code"))


def check_r(d: dict) -> list[Finding]:
    out: list[Finding] = []
    c = d.get("box7a_distribution_codes")
    if c:
        chars = list(str(c).replace(" ", "").upper())
        if not 1 <= len(chars) <= 2 or any(ch not in R_CODES for ch in chars) or len(set(chars)) != len(chars):
            out.append(Finding("box7a_distribution_codes", "error", "r_code", f"'{c}' is not a valid box 7 code or pair of codes"))
    else:
        out.append(Finding("box7a_distribution_codes", "warn", "r_code_missing", "box 7 has no distribution code"))
    try:
        g, t, w = (money(d.get(k)) for k in ("box1_gross_distribution", "box2a_taxable_amount", "box4_federal_withheld"))
    except ValueError:
        return out
    if g is not None and t is not None and t > g:
        out.append(Finding("box2a_taxable_amount", "error", "r_taxable_over_gross", "the taxable amount is more than the gross distribution"))
    if g is not None and w is not None and w > g:
        out.append(Finding("box4_federal_withheld", "error", "r_withheld_over_gross", "tax withheld is more than the gross distribution"))
    return out


def check_pair(d: dict, big: str, small: str, msg: str) -> list[Finding]:
    try:
        b, s = money(d.get(big)), money(d.get(small))
    except ValueError:
        return []
    return [Finding(small, "error", "part_over_whole", msg)] if b is not None and s is not None and s > b else []


def check_ssa(d: dict) -> list[Finding]:
    try:
        paid, back, net = (money(d.get(k)) for k in ("box3_benefits_paid", "box4_benefits_repaid", "box5_net_benefits"))
    except ValueError:
        return []
    if paid is not None and net is not None and abs(paid - (back or Decimal(0)) - net) > TOLERANCE:
        return [Finding("box5_net_benefits", "error", "ssa_net", f"box 5 should be box 3 minus box 4, which is {paid - (back or 0):,.2f}")]
    return []


def format_findings(form_type: str, data: dict) -> list[Finding]:
    out: list[Finding] = []
    for path, _, kind, val in leaves(form_type, data):
        key = path.rsplit(".", 1)[-1]
        if val in (None, ""):
            continue
        if kind == "money":
            try:
                money(val)
            except ValueError:
                out.append(Finding(path, "error", "amount_format", f"'{val}' is not an amount like 1,234.56"))
        elif key.endswith("_zip") and not re.fullmatch(r"\d{5}(-\d{4})?", str(val).strip()):
            out.append(Finding(path, "error", "zip_format", f"'{val}' is not a ZIP code"))
        elif (key in ("state1_code", "state2_code") or key.endswith("_state") and len(str(val)) <= 2) and str(val).strip().upper() not in STATES:
            out.append(Finding(path, "error", "state_code", f"'{val}' is not a state or territory code"))
    return out


def check_document(form_type: str, data: dict) -> list[Finding]:
    """All findings for one document's read values."""
    out = format_findings(form_type, data)
    for path, val in _form_tins(form_type, data):
        f = check_tin(path.rsplit(".", 1)[-1], str(val))
        if f:
            out.append(Finding(path, f.level, f.code, f.message))
    for prefix, w in _each_w2(form_type, data):
        out += check_w2(prefix, w)
    if form_type == "1099nec":
        check_ttoc(out, "box1c_ttoc", data.get("box1c_ttoc"))
    if form_type == "1099r":
        out += check_r(data)
    elif form_type == "1099div":
        out += check_pair(data, "box1a_ordinary_dividends", "box1b_qualified_dividends", "qualified dividends are more than total ordinary dividends")
    elif form_type == "ssa1099":
        out += check_ssa(data)
    elif form_type == "statement":
        for sec in ("form_1099_int", "form_1099_div"):
            sub = data.get(sec)
            if sub and sec == "form_1099_div":
                out += [Finding(f"{sec}.{f.path}", f.level, f.code, f.message) for f in
                        check_pair(sub, "box1a_ordinary_dividends", "box1b_qualified_dividends", "qualified dividends are more than total ordinary dividends")]
    return out


def form_counts(docs: list[dict]) -> Counter:
    """Count each form type; a payroll sheet also counts as the W-2s it holds, a brokerage statement as its 1099 sections, and each under its own type."""
    c: Counter = Counter()
    for d in docs:
        t, data = d["form_type"], d["data"]
        if t == "w2_sheet":
            c["w2"] += len(data.get("w2s") or [])
            c[t] += 1
        elif t == "statement":
            c[t] += 1
            for sec, name in (("form_1099_int", "1099int"), ("form_1099_div", "1099div")):
                if any(v not in (None, False, "") for v in (data.get(sec) or {}).values()):
                    c[name] += 1
        elif t != "other":
            c[t] += 1
    return c


def client_findings(docs: list[dict], expected: dict, other_pages: int) -> list[Finding]:
    """Checks across a client's documents: expected forms that did not arrive, pages that need typing by hand, duplicates."""
    out: list[Finding] = []
    have = form_counts(docs)
    for t, n in sorted(expected.items()):
        if have[t] < n:
            out.append(Finding(None, "error", "missing_form", f"expected {n} of {TITLES.get(t, t)}, received {have[t]}"))
    if other_pages:
        out.append(Finding(None, "warn", "manual_entry", f"{other_pages} page(s) could not be classified and need manual entry"))
    keys = Counter()
    for d in docs:
        for prefix, w in (_each_w2(d["form_type"], d["data"]) if d["form_type"] in ("w2", "w2_sheet") else [("", d["data"])]):
            ident = (d["form_type"] == "w2_sheet" and "w2" or d["form_type"], w.get("employer_ein") or w.get("payer_tin") or w.get("lender_tin"),
                     w.get("box1_wages") or w.get("box1_interest_income") or w.get("box1_gross_distribution") or w.get("box1_nonemployee_compensation"))
            if ident[1] and ident[2]:
                keys[ident] += 1
    for (t, payer, amt), n in keys.items():
        if n > 1:
            out.append(Finding(None, "warn", "duplicate_form", f"{n} {t.upper()} forms from payer {payer} show the same first amount: a duplicate upload?"))
    return out
