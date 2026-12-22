"""Where each document value lands on the return: form, line, value, and how it got there.

Only four operations move a value: `copy` (one box to one line), `sum` (several boxes to one line), `share` (a stated
percentage of a box, such as the rented part of a two-family house) and `cap` (a statutory ceiling, such as New York's
$20,000 pension exclusion per person). Text lines (names, EINs, VINs, dates) are copies. Lines that need arithmetic
beyond these, such as mileage dollars, a business's net profit or the taxable part of Social Security, are listed in
`computed` with the reason, because the approved depth stops before tax computation.

Amounts on New York State forms are whole dollars: the cents boxes come with zeros preprinted, so `put` rounds them
(see `dollars`). Federal and other states' lines keep cents.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from taibench.forms import m

from .catalog import FORMS
from .household import MILEAGE, Household
from .persona import YEAR, num
from .rules import Need, forms_needed

PENSION_EXCLUSION, PENSION_EXCLUSION_AGE = 20_000, 59.5
MCTMT_THRESHOLD = 150_000
MCTMT_ZONES = {1: ("New York", "Kings", "Queens", "Bronx", "Richmond"), 2: ("Dutchess", "Nassau", "Orange", "Putnam", "Rockland", "Suffolk", "Westchester")}
NY_529_CAP = (5_000, 10_000)
STUDENT_LOAN_CAP = 2_500


@dataclass
class Line:
    value: str
    op: str
    sources: list[str]


@dataclass
class Routing:
    needs: list[Need]
    lines: dict[str, dict[str, Line]] = field(default_factory=dict)
    computed: dict[str, list[tuple[str, str]]] = field(default_factory=dict)

    def put(self, form: str, line: str, value, op: str, sources):
        if not isinstance(value, str) and value is not None and whole_dollars(form):
            value = dollars(value)
            text = f"{value:,}"
        else:
            text = value if isinstance(value, str) else m(value or 0)
        if value in (None, "", 0, 0.0):
            return
        self.lines.setdefault(form, {})[line] = Line(text, op, list(sources))

    def note(self, form: str, line: str, why: str):
        self.computed.setdefault(form, []).append((line, why))


def whole_dollars(form: str) -> bool:
    return form in FORMS and FORMS[form].issuer == "New York State"


def dollars(x: float) -> int:
    """Whole dollars by New York's rule: under 50 cents drops, 50 cents or more goes up ($1.39 is $1, $2.50 is $3).
    The IT-201 and IT-203 instructions apply it to every credit form and schedule filed with the return, and IT-2,
    IT-1099-R and IT-214 print it too. A loss rounds by its size. Decimal with ROUND_HALF_UP, because Python's round()
    sends a half to the even dollar and would make $2.50 into $2."""
    d = int(Decimal(str(abs(x))).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return d if x >= 0 else -d


def _sum(r: Routing, form: str, line: str, pairs: list[tuple[str, float]]):
    pairs = [(src, v) for src, v in pairs if v]
    if pairs:
        r.put(form, line, sum(v for _, v in pairs), "copy" if len(pairs) == 1 else "sum", [s for s, _ in pairs])


def _signed(r: Routing, form: str, line: str, pairs: list[tuple[str, float]]):
    """Like _sum for amounts that may be negative, written with a leading minus as Form 8949 column (g) takes them."""
    if pairs:
        total = sum(v for _, v in pairs)
        r.put(form, line, f"{'-' if total < 0 else ''}{m(abs(total))}", "copy" if len(pairs) == 1 else "sum", [s for s, _ in pairs])


def _count(v) -> str:
    return f"{int(num(v)):,}"


def _w2(h: Household, r: Routing, forms: set[str]):
    w2 = h.of("w2")
    _sum(r, "1040", "1a", [(f"{d.id}.box1", d.n("box1_wages")) for d in w2])
    _sum(r, "1040", "1z", [(f"{d.id}.box1", d.n("box1_wages")) for d in w2])
    _sum(r, "1040", "25a", [(f"{d.id}.box2", d.n("box2_federal_withheld")) for d in w2])
    if "2441" in forms:
        _sum(r, "2441", "12", [(f"{d.id}.box10", d.n("box10_dependent_care")) for d in w2])
    if "8889" in forms:
        _sum(r, "8889", "9", [(f"{d.id}.box12 W", h.w2_codes(d).get("W", 0)) for d in w2])
    if "8959" in forms:
        _sum(r, "8959", "1", [(f"{d.id}.box5", d.n("box5_medicare_wages")) for d in w2])
        _sum(r, "8959", "19", [(f"{d.id}.box6", d.n("box6_medicare_tax")) for d in w2])
    if "Schedule 1-A" in forms:
        tips = [d for d in w2 if h.w2_codes(d).get("TP")]
        overtime = [d for d in w2 if h.w2_codes(d).get("TT")]
        for line, docs, code in (("4", tips, "TP"), ("16", overtime, "TT")):
            for row, d in zip("abcde", docs):
                r.put("Schedule 1-A", f"{line}{row}(i)", d.truth["employer_name"], "copy", [f"{d.id}.c"])
                r.put("Schedule 1-A", f"{line}{row}(ii)", d.truth["employer_ein"], "copy", [f"{d.id}.b"])
                r.put("Schedule 1-A", f"{line}{row}(iii)", h.w2_codes(d)[code], "copy", [f"{d.id}.box12 {code}"])
    ny = "IT-201" if "IT-201" in forms else "IT-203" if "IT-203" in forms else None
    if not ny:
        return
    nys = [(f"{d.id}.box17", tax) for d in w2 for code, _, tax in h.w2_states(d) if code == "NY"]
    nys += [(f"{d.id}.box14", d.n("box14_state_tax")) for d in h.of("1099r") if str(d.truth.get("box15_state_id") or "").startswith("NY")]
    nys += [(f"{d.id}.box12", d.n("box12_state_tax")) for d in h.of("1099g") if d.truth.get("box11a_state") == "NY"]
    local = {"NYC": [], "YONKERS": []}
    for d in w2:
        name, tax = h.w2_locality(d)
        if name in local:
            local[name].append((f"{d.id}.box19", tax))
    withholding = {"IT-201": ("72", "73", "74"), "IT-203": ("62", "63", "64")}[ny]
    # Each W-2 and 1099-R goes onto IT-2 or IT-1099-R in whole dollars and these lines take those forms' totals, so
    # every record rounds before the sum: $760.55 and $699.55 enter as $761 and $700, a total of $1,461, not $1,460.
    whole = lambda pairs: [(src, dollars(v)) for src, v in pairs]
    _sum(r, ny, withholding[0], whole(nys))
    _sum(r, ny, withholding[1], whole(local["NYC"]))
    _sum(r, ny, withholding[2], whole(local["YONKERS"]))
    if ny == "IT-201":
        _sum(r, ny, "1", [(f"{d.id}.box1", d.n("box1_wages")) for d in w2])
        _sum(r, ny, "21", [(f"{d.id}.box14 414H", h.w2_414h(d)) for d in w2])
    else:
        _sum(r, ny, "1 federal", [(f"{d.id}.box1", d.n("box1_wages")) for d in w2])
        all_in_ny = not num(h.facts.get("outside_ny_days")) and not num(h.facts.get("home_days")) and h.ny == "Nonresident"
        if all_in_ny:
            _sum(r, ny, "1 New York State", [(f"{d.id}.box16", w) for d in w2 for code, w, _ in h.w2_states(d) if code == "NY"])
        else:
            r.note(ny, "1 New York State", "allocated by work days (IT-203-B) or by residence period")


def _investments(h: Household, r: Routing, forms: set[str]):
    ints = h.interest_docs()
    divs = h.dividend_docs()
    boxes = lambda d, t: [(f"{d.id}.box{b}", num(t.get(k))) for b, k in (("1", "box1_interest_income"), ("3", "box3_us_savings_bond_interest")) if num(t.get(k))]
    interest = [x for d, t in ints for x in boxes(d, t)]
    _sum(r, "1040", "2b", interest)
    _sum(r, "1040", "3a", [(f"{d.id}.1b", num(t.get("box1b_qualified_dividends"))) for d, t in divs])
    _sum(r, "1040", "3b", [(f"{d.id}.1a", num(t.get("box1a_ordinary_dividends"))) for d, t in divs])
    if "Schedule B" in forms:
        for i, (d, t) in enumerate([(d, t) for d, t in ints if boxes(d, t)], 1):
            r.put("Schedule B", f"1 payer {i}", h.payer(d), "copy", [f"{d.id}.payer_name"])
            _sum(r, "Schedule B", f"1 amount {i}", boxes(d, t))
        _sum(r, "Schedule B", "2", interest)
        rows = [(d, num(t.get("box1a_ordinary_dividends"))) for d, t in divs if num(t.get("box1a_ordinary_dividends"))]
        for i, (d, v) in enumerate(rows, 1):
            r.put("Schedule B", f"5 payer {i}", h.payer(d), "copy", [f"{d.id}.1a"])
            r.put("Schedule B", f"5 amount {i}", v, "copy", [f"{d.id}.1a"])
        _sum(r, "Schedule B", "6", [(f"{d.id}.1a", v) for d, v in rows])
    cap_dist = [(f"{d.id}.2a", num(t.get("box2a_capital_gain"))) for d, t in divs]
    if "Schedule D" in forms:
        _sum(r, "Schedule D", "13", cap_dist)
        r.note("1040", "7a", "net gain or loss from Schedule D")
    else:
        _sum(r, "1040", "7a", cap_dist)
    rows = {"A": [], "D": []}
    for d in h.of("1099b"):
        box = d.truth.get("form_8949_box")
        adj = -num(h.facts.get("rsu_basis_adjustment")) if h.facts.get("rsu_basis_adjustment") and not num(d.truth.get("box1e_cost_basis")) else 0
        code = "B" if adj else "W" if d.n("box1g_wash_sale_disallowed") else None
        adj = adj or d.n("box1g_wash_sale_disallowed")
        rows.setdefault(box, []).append((d, code, adj))
    for box, items in rows.items():
        on_8949 = [x for x in items if x[1]]
        direct = [x for x in items if not x[1]]
        for n, (d, code, adj) in enumerate(on_8949, 1):
            t = d.truth
            for col, val in (("a", t["box1a_description"]), ("b", t["box1b_date_acquired"]), ("c", t["box1c_date_sold"]), ("d", d.n("box1d_proceeds")),
                             ("e", t["box1e_cost_basis"]), ("f", code)):
                r.put("8949", f"{box}{n}({col})", val, "copy" if col != "f" else "code", [f"{d.id}.{col}"])
            _signed(r, "8949", f"{box}{n}(g)", [(f"{d.id}.1g" if code == "W" else "facts.rsu_basis_adjustment", adj)])
        part = {"A": "1", "D": "8"}.get(box)
        if part and on_8949:
            _sum(r, "Schedule D", f"{part}b(d)", [(f"{d.id}.1d", d.n("box1d_proceeds")) for d, _, _ in on_8949])
            _signed(r, "Schedule D", f"{part}b(e)", [(f"{d.id}.1e", d.n("box1e_cost_basis")) for d, _, _ in on_8949])
            _signed(r, "Schedule D", f"{part}b(g)", [(f"8949.{box}{n}(g)", a) for n, (_, _, a) in enumerate(on_8949, 1)])
        if part and direct:
            _sum(r, "Schedule D", f"{part}a(d)", [(f"{d.id}.1d", d.n("box1d_proceeds")) for d, _, _ in direct])
            _sum(r, "Schedule D", f"{part}a(e)", [(f"{d.id}.1e", d.n("box1e_cost_basis")) for d, _, _ in direct])
    if "IT-201" in forms:
        _sum(r, "IT-201", "2", interest)
        _sum(r, "IT-201", "3", [(f"{d.id}.1a", num(t.get("box1a_ordinary_dividends"))) for d, t in divs])
        _sum(r, "IT-201", "28", [(f"{d.id}.box3", num(t.get("box3_us_savings_bond_interest"))) for d, t in ints])
        if "Schedule D" not in forms:
            _sum(r, "IT-201", "7", cap_dist)


def _retirement(h: Household, r: Routing, forms: set[str]):
    rs = h.of("1099r")
    iras = [d for d in rs if d.truth.get("box7b_ira_sep_simple")]
    pensions = [d for d in rs if not d.truth.get("box7b_ira_sep_simple")]
    taxable = lambda d: d.n("box2a_taxable_amount") or d.n("box1_gross_distribution")
    _sum(r, "1040", "4a", [(f"{d.id}.box1", d.n("box1_gross_distribution")) for d in iras])
    if "8606" in forms:
        r.note("1040", "4b", "taxable part from Form 8606")
        conversions = [d for d in iras] if h.facts.get("roth_conversion") else []
        _sum(r, "8606", "8", [(f"{d.id}.box1", d.n("box1_gross_distribution")) for d in conversions])
        for line, key in (("1", "ira_nondeductible_contribution"), ("2", "ira_basis_prior"), ("6", "ira_value_year_end")):
            if key in h.facts:
                r.put("8606", line, m(num(h.facts[key])), "copy", [f"facts.{key}"])
    else:
        _sum(r, "1040", "4b", [(f"{d.id}.box2a", taxable(d)) for d in iras])
    _sum(r, "1040", "5a", [(f"{d.id}.box1", d.n("box1_gross_distribution")) for d in pensions])
    _sum(r, "1040", "5b", [(f"{d.id}.box2a", taxable(d)) for d in pensions])
    _sum(r, "1040", "6a", [(f"{d.id}.box5", d.n("box5_net_benefits")) for d in h.of("ssa1099")])
    if h.of("ssa1099"):
        r.note("1040", "6b", "taxable Social Security from the worksheet")
    if "IT-201" not in forms:
        return
    if "8606" not in forms:
        _sum(r, "IT-201", "9", [(f"{d.id}.box2a", taxable(d)) for d in iras])
    _sum(r, "IT-201", "10", [(f"{d.id}.box2a", taxable(d)) for d in pensions])
    public = [d for d in rs if d.use.get("kind") == "ny_public_pension"]
    _sum(r, "IT-201", "26", [(f"{d.id}.box2a", taxable(d)) for d in public])
    excluded = []
    for who in h.filers:
        mine = [d for d in rs if d.owner == who and d not in public]
        if mine and h.age(who) >= PENSION_EXCLUSION_AGE:
            excluded.append((who, min(PENSION_EXCLUSION, sum(taxable(d) for d in mine)), [f"{d.id}.box2a" for d in mine]))
    if excluded:
        r.put("IT-201", "29", sum(v for _, v, _ in excluded), "cap", [s for _, _, ss in excluded for s in ss])
    if h.of("ssa1099"):
        r.note("IT-201", "27", "equals the taxable Social Security on IT-201 line 15")


def _withholding_1099(h: Household, r: Routing):
    pairs = [(f"{d.id}.box4", d.n("box4_federal_withheld")) for d in h.of("1099r", "1099int", "1099div", "1099g", "1099nec", "1099b", "1099k")]
    pairs += [(f"{d.id}.box6", d.n("box6_voluntary_withholding")) for d in h.of("ssa1099")]
    _sum(r, "1040", "25b", pairs)
    if "federal_estimated_payments" in h.facts:
        r.put("1040", "26", num(h.facts["federal_estimated_payments"]), "copy", ["facts.federal_estimated_payments"])


def _business(h: Household, r: Routing, forms: set[str]):
    for b in h.businesses():
        form = "Schedule C" if b.owner == "taxpayer" else f"Schedule C ({b.owner})"
        if form not in forms:
            continue
        L = b.ledger
        if L:
            for line, key in (("C", "business_name"), ("A", "principal_activity"), ("B", "business_code")):
                if L.truth.get(key) and not (key == "business_name" and L.truth[key] == h.people[b.owner]["first"] + " " + h.people[b.owner]["last"]):
                    r.put(form, line, L.truth[key], "copy", [f"{L.id}.{key}"])
        receipts = [(f"{d.id}.{'box1' if d.form_type == '1099nec' else 'box1a'}", d.n("box1_nonemployee_compensation") + d.n("box1a_gross_amount")) for d in b.docs]
        if L:
            receipts.append((f"{L.id}.receipts_not_on_1099", L.n("receipts_not_on_1099")))
        _sum(r, form, "1", receipts)
        if L:
            for line, key in (("2", "returns_allowances"), ("8", "advertising"), ("10", "commissions_fees"), ("11", "contract_labor"), ("15", "insurance"),
                              ("17", "legal_professional"), ("18", "office_expense"), ("20a", "equipment_rent"), ("20b", "other_rent"), ("21", "repairs"),
                              ("22", "supplies"), ("23", "taxes_licenses"), ("24a", "travel"), ("25", "utilities"), ("35", "inventory_begin"),
                              ("36", "purchases"), ("41", "inventory_end")):
                if L.n(key):
                    r.put(form, line, L.n(key), "copy", [f"{L.id}.{key}"])
            _sum(r, form, "27b", [(f"{L.id}.{k}", L.n(k)) for k in ("software_subscriptions", "phone_internet")])
            if L.n("meals"):
                r.note(form, "24b", "deductible meals are 50% of the amount spent")
            if num(L.truth.get("office_sqft")):
                r.put(form, "30(a)", _count(L.truth["home_total_sqft"]), "copy", [f"{L.id}.home_total_sqft"])
                r.put(form, "30(b)", _count(L.truth["office_sqft"]), "copy", [f"{L.id}.office_sqft"])
                r.note(form, "30", "simplified home office: $5 a square foot, limited to the business's income")
            if L.n("sep_contribution"):
                r.put("Schedule 1", "16", L.n("sep_contribution"), "copy", [f"{L.id}.sep_contribution"])
            if L.n("health_insurance"):
                r.put("Schedule 1", "17", L.n("health_insurance"), "copy", [f"{L.id}.health_insurance"])
            if L.n("equipment_purchases") and "4562" in forms:
                r.put("4562", "2", L.n("equipment_purchases"), "copy", [f"{L.id}.equipment_purchases"])
                r.note(form, "13", "section 179 deduction from Form 4562")
        if b.mileage:
            M = b.mileage
            miles = num(M.truth["business_miles_jan_jun"]) + num(M.truth["business_miles_jul_dec"])
            src = [f"{M.id}.business_miles_jan_jun", f"{M.id}.business_miles_jul_dec"]
            if "4562" in forms:
                r.put("4562", "30(a)", f"{int(miles):,}", "sum", src)
            else:
                r.put(form, "43", M.truth["placed_in_service"], "copy", [f"{M.id}.placed_in_service"])
                r.put(form, "44a", f"{int(miles):,}", "sum", src)
                r.put(form, "44b", _count(M.truth.get("commuting_miles")), "copy", [f"{M.id}.commuting_miles"])
                r.put(form, "44c", _count(M.truth.get("other_miles")), "copy", [f"{M.id}.other_miles"])
            r.note(form, "9", f"business miles at {MILEAGE[0] * 100:g} and {MILEAGE[1] * 100:g} cents, plus parking and tolls")
        r.note(form, "31", "net profit")
        if "Schedule 1-A" in forms:
            tipped = [d for d in b.docs if d.n("box1b_cash_tips") or d.n("box1c_cash_tips")]
            for col, d in zip(("vi", "viii", "x"), tipped):
                nxt = {"vi": "vii", "viii": "ix", "x": "xi"}[col]
                r.put("Schedule 1-A", f"6a({col})", d.truth.get("payer_tin") or d.truth.get("filer_tin"), "copy", [f"{d.id}.payer_tin"])
                r.put("Schedule 1-A", f"6a({nxt})", d.n("box1b_cash_tips") + d.n("box1c_cash_tips"), "copy", [f"{d.id}.box1b"])
    if "Schedule SE" in forms:
        r.note("Schedule SE", "2", "net profit from Schedule C or F")
    if "IT-201" in forms and h.businesses():
        r.note("IT-201", "6", "business income from federal Schedule 1 line 3")
        zone = next((z for z, counties in MCTMT_ZONES.items() if h.p["address"].get("county") in counties), None)
        if zone and any(v > MCTMT_THRESHOLD for v in h.se_earnings().values()):
            r.note("IT-201", "54a" if zone == 1 else "54b", f"MCTMT zone {zone}: Schedule SE line 6 earnings over $150,000")


def _farm(h: Household, r: Routing, forms: set[str]):
    if "Schedule F" not in forms:
        return
    for f in h.of("farm_ledger"):
        r.put("Schedule F", "A", f.truth.get("principal_product"), "copy", [f"{f.id}.principal_product"])
        r.put("Schedule F", "B", f.truth.get("business_code"), "copy", [f"{f.id}.business_code"])
        for line, key in (("2", "sales_raised"), ("7", "custom_hire_income"), ("11", "chemicals"), ("14", "depreciation"), ("16", "feed"),
                          ("17", "fertilizers"), ("18", "freight"), ("19", "fuel"), ("20", "insurance"), ("22", "labor_hired"), ("25", "repairs"),
                          ("26", "seeds"), ("28", "supplies"), ("29", "taxes"), ("30", "utilities"), ("31", "veterinary")):
            r.put("Schedule F", line, f.n(key), "copy", [f"{f.id}.{key}"])
        if "IT-217" in forms:
            r.put("IT-217", "10", f.n("school_taxes_paid"), "copy", [f"{f.id}.school_taxes_paid"])
    ag = [(f"{d.id}.box7", d.n("box7_agriculture_payments")) for d in h.of("1099g")]
    _sum(r, "Schedule F", "4a", ag)
    _sum(r, "Schedule F", "4b", ag)
    r.note("Schedule F", "34", "net farm profit")


def _rental(h: Household, r: Routing, forms: set[str]):
    for rent, loans in h.rentals():
        t = rent.truth
        r.put("Schedule E", "1a", t["property_address"], "copy", [f"{rent.id}.property_address"])
        r.put("Schedule E", "2 fair rental days", t.get("rented_days"), "copy", [f"{rent.id}.rented_days"])
        r.put("Schedule E", "2 personal use days", t.get("personal_days") if t.get("personal_days") not in ("0", 0) else None, "copy", [f"{rent.id}.personal_days"])
        for line, key in (("3", "rents_received"), ("5", "advertising"), ("7", "cleaning_maintenance"), ("9", "insurance"), ("10", "legal_professional"),
                          ("11", "management_fees"), ("14", "repairs"), ("15", "supplies"), ("17", "utilities"), ("18", "depreciation"), ("19", "hoa_fees")):
            r.put("Schedule E", line, rent.n(key), "copy", [f"{rent.id}.{key}"])
        interest = [(d, h.rental_share(d)) for d in loans]
        r.put("Schedule E", "12", sum(d.n("box1_mortgage_interest") * s for d, s in interest), "share" if any(s < 1 for _, s in interest) else "copy",
              [f"{d.id}.box1" for d, _ in interest])
        taxes = [(f"{d.id}.box10", h.real_estate_tax(d) * s) for d, s in interest] + [(f"{rent.id}.taxes", rent.n("taxes"))]
        taxes = [x for x in taxes if x[1]]
        if taxes:
            r.put("Schedule E", "16", sum(v for _, v in taxes), "share" if any(s < 1 for _, s in interest) else "copy" if len(taxes) == 1 else "sum",
                  [s for s, _ in taxes])
        r.note("Schedule E", "21", "income or loss for the property")


def _itemized(h: Household, r: Routing, forms: set[str]):
    if "Schedule A" in forms:
        pairs = [(f"{d.id}.box17", tax) for d in h.of("w2") for _, _, tax in h.w2_states(d)]
        pairs += [(f"{d.id}.box19", h.w2_locality(d)[1]) for d in h.of("w2")]
        pairs += [(f"{d.id}.box14", d.n("box14_state_tax")) for d in h.of("1099r")]
        pairs += [(f"{d.id}.box12", d.n("box12_state_tax")) for d in h.of("1099g")]
        if "ny_estimated_payments" in h.facts:
            pairs.append(("facts.ny_estimated_payments", num(h.facts["ny_estimated_payments"])))
        _sum(r, "Schedule A", "5a", pairs)
        home = [d for d in h.of("1098") if h.rental_share(d) < 1]
        for line, value in (("5b", h.real_estate_tax), ("8a", lambda d: d.n("box1_mortgage_interest"))):
            vals = [(d, value(d) * (1 - h.rental_share(d))) for d in home if value(d)]
            if vals:
                r.put("Schedule A", line, sum(v for _, v in vals), "share" if any(h.rental_share(d) for d, _ in vals) else "copy" if len(vals) == 1 else "sum",
                      [f"{d.id}.{'box10' if line == '5b' else 'box1'}" for d, _ in vals])
        if h.facts.get("charity_cash"):
            r.put("Schedule A", "11", num(h.facts["charity_cash"]), "copy", ["facts.charity_cash"])
        r.note("Schedule A", "5e", "state and local tax cap of $40,400, phased down above $505,000 of MAGI")
    if "IT-196" in forms:
        r.note("IT-196", "all", "federal itemized amounts without the SALT cap and without income taxes; 2026 form not yet posted")


def _student_loan(h: Household, r: Routing):
    # Married filing separately bars the deduction, so a separate filer's 1098-E lands on no line.
    loans = [(f"{d.id}.box1", d.n("box1_student_loan_interest")) for d in h.of("1098e")]
    if loans and h.status != "married_separate":
        paid = sum(v for _, v in loans)
        op = "cap" if paid > STUDENT_LOAN_CAP else "copy" if len(loans) == 1 else "sum"
        r.put("Student loan interest worksheet", "1", min(paid, STUDENT_LOAN_CAP), op, [s for s, _ in loans])
        r.note("Schedule 1", "21", "student loan interest deduction from the worksheet, phased out from MAGI of $85,000 ($175,000 joint)")


def _credits(h: Household, r: Routing, forms: set[str]):
    if "2441" in forms:
        for n, d in enumerate(h.of("care_statement"), 1):
            r.put("2441", f"1a provider {n}", d.truth["provider_name"], "copy", [f"{d.id}.provider_name"])
            r.put("2441", f"1c provider {n}", d.truth["provider_tin"], "copy", [f"{d.id}.provider_tin"])
            r.put("2441", f"1e provider {n}", d.n("amount_paid"), "copy", [f"{d.id}.amount_paid"])
    if "8863" in forms:
        for d in h.of("1098t"):
            student = h.people[d.owner]
            r.put("8863", "20", f"{student['first']} {student['last']}", "copy", [f"{d.id}.student_name"])
            r.put("8863", "21", d.truth["student_tin"], "copy", [f"{d.id}.student_tin"])
            r.put("8863", "22a(1)", d.truth["filer_name"], "copy", [f"{d.id}.filer_name"])
            r.note("8863", "27", "adjusted qualified expenses: tuition less scholarships, up to $4,000")
    if "8889" in forms:
        cov = str(h.facts.get("hsa_coverage", ""))
        r.put("8889", "1", "Self-only" if cov.lower().startswith("self") else "Family" if cov else None, "copy", ["facts.hsa_coverage"])
        if "hsa_personal_contributions" in h.facts:
            r.put("8889", "2", num(h.facts["hsa_personal_contributions"]), "copy", ["facts.hsa_personal_contributions"])
        _sum(r, "8889", "14a", [(f"{d.id}.box1", d.n("box1_gross_distribution")) for d in h.of("1099sa")])
        if "hsa_qualified_medical" in h.facts:
            r.put("8889", "15", num(h.facts["hsa_qualified_medical"]), "copy", ["facts.hsa_qualified_medical"])
        r.note("8889", "13", "HSA deduction: the smaller of line 2 and the limit left after employer contributions")
    if "8962" in forms:
        for d in h.of("1095a"):
            for col, key in (("a", "total_premium"), ("b", "total_slcsp"), ("f", "total_aptc")):
                r.put("8962", f"11({col})", d.n(key), "copy", [f"{d.id}.{key}"])
        r.note("8962", "11(e)", "premium tax credit allowed depends on household income")
    if "Schedule 1-A" in forms:
        for row, d in zip("ab", [d for d in h.of("1098vli") if d.truth.get("box6_original_use") and d.truth.get("box7_us_final_assembly")]):
            r.put("Schedule 1-A", f"28{row}(i)", d.truth["box2d_vin"], "copy", [f"{d.id}.box2d"])
            r.put("Schedule 1-A", f"28{row}(iii)", d.n("box1_interest"), "copy", [f"{d.id}.box1"])
    if "Schedule 1" in forms:
        _sum(r, "Schedule 1", "7", [(f"{d.id}.box1", d.n("box1_unemployment")) for d in h.of("1099g")])
        if "IT-201" in forms:
            _sum(r, "IT-201", "14", [(f"{d.id}.box1", d.n("box1_unemployment")) for d in h.of("1099g")])
    if "IT-201" in forms:
        if "nys_529_contributions" in h.facts:
            v = num(h.facts["nys_529_contributions"])
            cap = NY_529_CAP[1 if h.mfj else 0]
            r.put("IT-201", "30", min(v, cap), "cap" if v > cap else "copy", ["facts.nys_529_contributions"])
        if "ny_estimated_payments" in h.facts:
            r.put("IT-201", "75", num(h.facts["ny_estimated_payments"]), "copy", ["facts.ny_estimated_payments"])
    if "IT-214" in forms:
        # Line 7 lists each person 65 or older on January 1 of the next year; one such person raises the most the credit
        # can be from $75 to $375.
        for who in h.filers:
            b = h.born(who)
            if b <= date(YEAR + 1 - 65, 1, 1):
                r.put("IT-214", "7 date of birth" if who == "taxpayer" else "7 spouse date of birth", f"{b.month:02d}{b.day:02d}{b.year}", "copy",
                      [f"{who}.dob"])
        r.note("IT-214", "8", "federal adjusted gross income under federal rules even with no federal return")
        if "rent_paid_year" in h.facts:
            r.put("IT-214", "11", num(h.facts["rent_paid_year"]), "copy", ["facts.rent_paid_year"])
    if "NYC-210" in forms and "months_at_residence" in h.facts:
        r.put("NYC-210", "2", str(h.facts["months_at_residence"]), "copy", ["facts.months_at_residence"])


def _city(h: Household, r: Routing, forms: set[str]):
    """City income taxes, all computed: where each lands on the 2026 IT-201 and IT-203 (their instructions name the lines).
    A nonresident who only works in New York City owes no city tax, so a commuter's IT-203 has none of these lines."""
    if "IT-201" in forms and h.nyc == "Full year":
        r.note("IT-201", "47a", "New York City resident tax on New York City taxable income")
    if h.nyc == "Part year":
        for form, line in (("IT-201", "50"), ("IT-203", "51")):
            if form in forms:
                r.note(form, line, "part-year New York City resident tax from IT-360.1")
    if "IT-201" in forms and h.yonkers == "Full year":
        r.note("IT-201", "55", "Yonkers resident income tax surcharge, 16.75% of net New York State tax")


def route(p: dict, docs: list[dict]) -> Routing:
    h = Household(p, docs)
    needs = forms_needed(p, docs)
    forms = {n.form for n in needs}
    r = Routing(needs)
    if "1040" in forms:
        _w2(h, r, forms)
        _investments(h, r, forms)
        _retirement(h, r, forms)
        _withholding_1099(h, r)
        _business(h, r, forms)
        _farm(h, r, forms)
        _rental(h, r, forms)
        _itemized(h, r, forms)
        _student_loan(h, r)
    _credits(h, r, forms)
    _city(h, r, forms)
    return r
