"""New York pack: NYS and NYC boxes on the federal forms, plus IT-2, IT-1099-R and the IT-201 lines they feed.

All people are fake. The tax math follows the published 2025 NYS and NYC resident rate schedules closely enough to make the
IT-201 lines agree with the W-2s and 1099s of the same household; it is test data, not tax advice.
"""
from __future__ import annotations

import random
import re
from decimal import ROUND_HALF_UP, Decimal

from .. import forms, render_pdf
from ..forms import BOOL, CODE, MONEY, TEXT, TIN, F, m
from ..people import Fake

CODE_ = "NY"
NYC_BOROUGHS = [("New York", "NY", "10001"), ("Brooklyn", "NY", "11201"), ("Astoria", "NY", "11102"), ("Bronx", "NY", "10451"), ("Staten Island", "NY", "10301")]
OTHER = [("Yonkers", "NY", "10701"), ("Albany", "NY", "12203"), ("Buffalo", "NY", "14202"), ("Rochester", "NY", "14604"), ("Syracuse", "NY", "13202")]
CITIES = NYC_BOROUGHS * 3 + OTHER  # about two thirds of the fake residents live in the five boroughs
NYC_CITY_NAMES = {c[0] for c in NYC_BOROUGHS}
# Year paths, not current_forms/: the department points current_forms/ at each new year's form and has republished it there.
URLS = {"it2": "https://www.tax.ny.gov/pdf/2026/inc/it2_2026_fill_in.pdf", "it1099r": "https://www.tax.ny.gov/pdf/2026/inc/it1099r_2026_fill_in.pdf",
        "it201": "https://www.tax.ny.gov/pdf/2025/inc/it201_2025_fill_in.pdf"}  # the 2026 IT-201 is not published yet


def is_nyc(city: str) -> bool:
    return city in NYC_CITY_NAMES


# ---------------------------------------------------------------- tax schedules (2025 resident rates)
def _bracket_tax(x: float, steps: list[tuple[float, float]]) -> float:
    tax, lo = 0.0, 0.0
    for hi, rate in steps:
        if x > lo:
            tax += (min(x, hi) - lo) * rate
        lo = hi
    return tax


NYS_SINGLE = [(8500, .04), (11700, .045), (13900, .0525), (80650, .055), (215400, .06), (1077550, .0685), (5e9, .0965)]
NYS_MFJ = [(17150, .04), (23600, .045), (27900, .0525), (161550, .055), (323200, .06), (2155350, .0685), (5e9, .0965)]
NYC_SINGLE = [(12000, .03078), (25000, .03762), (50000, .03819), (5e9, .03876)]
NYC_MFJ = [(21600, .03078), (45000, .03762), (90000, .03819), (5e9, .03876)]


def nys_tax(x, mfj=False):
    return round(_bracket_tax(x, NYS_MFJ if mfj else NYS_SINGLE))


def nyc_tax(x, mfj=False):
    return round(_bracket_tax(x, NYC_MFJ if mfj else NYC_SINGLE))


# ---------------------------------------------------------------- hooks that fill NY boxes on the federal forms
def _ny_id(rng):
    return f"{rng.randint(10, 99)}-{rng.randint(1000000, 9999999)}"


def _w2_hook(t, per, emp, wages, rng):
    rate = 0.035 if wages < 20000 else 0.045 if wages < 50000 else 0.052 if wages < 100000 else 0.06
    nys = wages * rate * rng.uniform(0.9, 1.1)
    t.update(state1_code="NY", state1_employer_id=_ny_id(rng), box16_state1_wages=m(wages), box17_state1_tax=m(nys))
    city = per["addr_city"]
    if is_nyc(city):
        t.update(box18_local1_wages=m(wages), box19_local1_tax=m(nyc_tax(wages) * rng.uniform(0.92, 1.02)), box20_locality1="NYC")
    elif city == "Yonkers":
        t.update(box18_local1_wages=m(wages), box19_local1_tax=m(nys * 0.1675), box20_locality1="YONKERS")
    lines = []
    if rng.random() < 0.8:
        lines.append(f"NYPFL {rng.uniform(150, 411):.2f}")
    if rng.random() < 0.7:
        lines.append("NYSDI 31.20")
    if lines:
        t["box14a_other"] = "\n".join(lines)


def _r_hook(t, per, gross, rng):
    if rng.random() < 0.75:
        t.update(box14_state_tax=m(gross * rng.uniform(0.02, 0.05)), box15_state_id=f"NY/{_ny_id(rng)}", box16_state_distribution=m(gross))
        if is_nyc(per["addr_city"]) and rng.random() < 0.4:
            t.update(box17_local_tax=m(gross * rng.uniform(0.01, 0.034)), box18_locality="NYC", box19_local_distribution=m(gross))


def _nec_hook(t, per, amt, rng):
    if rng.random() < 0.2:
        t.update(box5_state_tax=m(amt * 0.04), box6_state_no=f"NY-{rng.randint(10000, 99999)}", box7_state_income=m(amt))


HOOKS = {"w2": _w2_hook, "r": _r_hook, "nec": _nec_hook}


# ---------------------------------------------------------------- IT-2 (summary of W-2 statements, two per page)
IT2_ITEM = [F("employee_ssn", "Box a employee's social security number", TIN), F("employer_ein", "Box b employer identification number", TIN),
            F("employer_name", "Employer's name"), F("employer_street", "Employer's street address"), F("employer_city", "Employer's city"),
            F("employer_state", "Employer's state"), F("employer_zip", "Employer's ZIP code"),
            F("box1_wages", "Box 1 wages, tips, other compensation", MONEY), F("box8_allocated_tips", "Box 8 allocated tips", MONEY),
            F("box10_dependent_care", "Box 10 dependent care benefits", MONEY), F("box11_nonqualified_plans", "Box 11 nonqualified plans", MONEY)]
for _s in "abcd":
    IT2_ITEM += [F(f"box12{_s}_code", f"Box 12{_s} code", CODE), F(f"box12{_s}_amount", f"Box 12{_s} amount", MONEY)]
IT2_ITEM += [F("box13_statutory_employee", "Box 13 statutory employee", BOOL), F("box13_retirement_plan", "Box 13 retirement plan", BOOL),
             F("box13_third_party_sick_pay", "Box 13 third-party sick pay", BOOL)]
for _s in "abcd":
    IT2_ITEM += [F(f"box14{_s}_amount", f"Box 14{_s} amount", MONEY), F(f"box14{_s}_description", f"Box 14{_s} description")]
IT2_ITEM += [F("box16a_nys_wages", "Box 16a NYS wages, tips, etc.", MONEY), F("box17a_nys_tax", "Box 17a NYS income tax withheld", MONEY),
             F("box15b_other_state", "Box 15b other state"), F("box16b_other_state_wages", "Box 16b other state wages", MONEY),
             F("box17b_other_state_tax", "Box 17b other state income tax withheld", MONEY)]
for _s in "ab":
    IT2_ITEM += [F(f"box18{_s}_local_wages", f"Box 18 local wages, locality {_s}", MONEY), F(f"box19{_s}_local_tax", f"Box 19 local income tax withheld, locality {_s}", MONEY),
                 F(f"box20{_s}_locality", f"Box 20 locality name, locality {_s}")]

IT2_FROM_W2 = {"employee_ssn": "employee_ssn", "employer_ein": "employer_ein", "employer_name": "employer_name", "box1_wages": "box1_wages",
               "box8_allocated_tips": "box8_allocated_tips", "box10_dependent_care": "box10_dependent_care", "box11_nonqualified_plans": "box11_nonqualified_plans",
               "box13_statutory_employee": "box13_statutory_employee", "box13_retirement_plan": "box13_retirement_plan",
               "box13_third_party_sick_pay": "box13_third_party_sick_pay", "box16a_nys_wages": "box16_state1_wages", "box17a_nys_tax": "box17_state1_tax",
               "box18a_local_wages": "box18_local1_wages", "box19a_local_tax": "box19_local1_tax", "box20a_locality": "box20_locality1"}


def _whole(item: dict, fields) -> dict:
    """IT-2 and IT-1099-R take whole dollars (zeros are preprinted): drop under 50 cents, round 50 to 99 up."""
    for f in fields:
        if f.kind == MONEY and item[f.key]:
            item[f.key] = str(int(Decimal(item[f.key].replace(",", "")).quantize(Decimal(1), rounding=ROUND_HALF_UP)))
    return item


def _it2_item(w2: dict, meta: dict) -> dict:
    it = forms.blank(IT2_ITEM)
    for k, src in IT2_FROM_W2.items():
        it[k] = w2[src]
    emp = meta["employer"]
    it.update(employer_street=emp["addr_street"], employer_city=emp["addr_city"], employer_state=emp["addr_state"], employer_zip=emp["addr_zip"])
    for s in "abcd":
        it[f"box12{s}_code"], it[f"box12{s}_amount"] = w2[f"box12{s}_code"], w2[f"box12{s}_amount"]
    for s, line in zip("abcd", (w2["box14a_other"] or "").split("\n")):
        desc, _, amt = line.rpartition(" ")
        it[f"box14{s}_description"], it[f"box14{s}_amount"] = desc, amt
    return _whole(it, IT2_ITEM)


# ---------------------------------------------------------------- IT-1099-R (summary of federal 1099-R statements, two per page)
IT1099R_ITEM = [F("recipient_ssn", "Recipient's identification number", TIN), F("payer_name", "Payer's name"), *forms.addr_fields("payer", "Payer's"),
                F("payer_ein", "Box B payer's federal identification number", TIN), F("account_number", "Box C account number"),
                F("box1_gross_distribution", "Box 1 gross distribution", MONEY), F("box2a_taxable_amount", "Box 2a taxable amount", MONEY),
                F("box2b_taxable_amount_not_determined", "Box 2b taxable amount not determined", BOOL), F("box2b_total_distribution", "Box 2b total distribution", BOOL),
                F("box3_capital_gain", "Box 3 capital gain included in box 2a", MONEY), F("box7_distribution_codes", "Box 7 distribution code(s)", CODE),
                F("box9a_percentage_of_total", "Box 9a percentage of total distribution"), F("box9b_total_employee_contributions", "Box 9b total employee contributions", MONEY),
                F("box10_irr_amount", "Box 10 amount allocable to IRR within 5 years", MONEY), F("box11_first_year_roth", "Box 11 first year of designated Roth contribution"),
                F("box14_state_tax", "Box 14 state tax withheld (New York)", MONEY), F("box16_state_distribution", "Box 16 state distribution", MONEY),
                F("box17a_local_tax", "Box 17 local tax withheld, locality a", MONEY), F("box17b_local_tax", "Box 17 local tax withheld, locality b", MONEY),
                F("box18a_locality", "Box 18 locality name, locality a"), F("box18b_locality", "Box 18 locality name, locality b"),
                F("box19a_local_distribution", "Box 19 local distribution, locality a", MONEY), F("box19b_local_distribution", "Box 19 local distribution, locality b", MONEY)]
IT1099R_TOP = [F("taxpayer_name", "Name(s) as shown on return"), F("taxpayer_ssn", "Identifying number as shown on return", TIN)]
IT1099R_FROM_R = {"recipient_ssn": "recipient_tin", "payer_name": "payer_name", **{f"payer_{k}": f"payer_{k}" for k, _ in forms.ADDR_PARTS}, "payer_ein": "payer_tin", "account_number": "account_number",
                  "box1_gross_distribution": "box1_gross_distribution", "box2a_taxable_amount": "box2a_taxable_amount",
                  "box2b_taxable_amount_not_determined": "box2b_taxable_amount_not_determined", "box2b_total_distribution": "box2b_total_distribution",
                  "box3_capital_gain": "box3_capital_gain", "box7_distribution_codes": "box7a_distribution_codes", "box9a_percentage_of_total": "box9a_percentage_of_total",
                  "box9b_total_employee_contributions": "box9b_total_employee_contributions", "box10_irr_amount": "box10_irr_amount",
                  "box14_state_tax": "box14_state_tax", "box16_state_distribution": "box16_state_distribution", "box17a_local_tax": "box17_local_tax",
                  "box18a_locality": "box18_locality", "box19a_local_distribution": "box19_local_distribution"}


def _it1099r_item(r: dict) -> dict:
    it = forms.blank(IT1099R_ITEM)
    for k, src in IT1099R_FROM_R.items():
        it[k] = r[src]
    return _whole(it, IT1099R_ITEM)


# ---------------------------------------------------------------- IT-201 lines 1 to 61
_LINES = [("1", "wages_salaries_tips"), ("2", "taxable_interest"), ("3", "ordinary_dividends"), ("4", "taxable_refunds"), ("5", "alimony_received"),
          ("6", "business_income"), ("7", "capital_gain"), ("8", "other_gains"), ("9", "taxable_ira_distributions"), ("10", "taxable_pensions_annuities"),
          ("11", "rental_royalty_partnership_income"), ("12", "rental_real_estate_included_in_11"), ("13", "farm_income"), ("14", "unemployment_compensation"),
          ("15", "taxable_social_security"), ("16", "other_income"), ("17", "total_federal_income"), ("18", "federal_adjustments"), ("19", "federal_agi"),
          ("20", "interest_on_other_state_bonds"), ("21", "public_employee_414h"), ("22", "ny_529_distributions"), ("23", "other_additions"),
          ("24", "total_additions"), ("25", "taxable_refunds_subtraction"), ("26", "government_pensions"), ("27", "taxable_social_security_subtraction"),
          ("28", "us_government_bond_interest"), ("29", "pension_annuity_exclusion"), ("30", "ny_529_deduction"), ("31", "other_subtractions"),
          ("32", "total_subtractions"), ("33", "ny_agi"), ("34", "standard_or_itemized_deduction"), ("35", "income_after_deduction"), ("36", "dependent_exemption"),
          ("37", "taxable_income"), ("38", "taxable_income_page3"), ("39", "nys_tax"), ("40", "nys_household_credit"), ("41", "resident_credit"),
          ("42", "other_nys_credits"), ("43", "total_nys_credits"), ("44", "nys_tax_after_credits"), ("45", "net_other_nys_taxes"), ("46", "total_nys_taxes"),
          ("47", "nyc_taxable_income"), ("47a", "nyc_resident_tax"), ("48", "nyc_household_credit"), ("49", "nyc_tax_after_household_credit"),
          ("50", "part_year_nyc_resident_tax"), ("51", "other_nyc_taxes"), ("52", "nyc_subtotal"), ("53", "nyc_nonrefundable_credits"), ("54", "net_nyc_resident_tax"),
          ("54a", "mctmt_base_zone1"), ("54b", "mctmt_base_zone2"), ("54c", "mctmt_zone1"), ("54d", "mctmt_zone2"), ("54e", "total_mctmt"),
          ("55", "yonkers_resident_surcharge"), ("56", "yonkers_nonresident_earnings_tax"), ("57", "part_year_yonkers_tax"), ("58", "total_nyc_yonkers_mctmt"),
          ("59", "sales_or_use_tax"), ("60", "voluntary_contributions"), ("61", "total_ny_taxes")]
IT201 = [F("taxpayer_name", "Names as shown on page 1"), F("taxpayer_ssn", "Your social security number", TIN)] + [F(f"line{n}_{k}", f"Line {n}", MONEY) for n, k in _LINES]
LINE_KEY = {n: f"line{n}_{k}" for n, k in _LINES}


def _sum(*xs):
    return sum(x for x in xs if x)


def _num(v):
    return float(str(v).replace(",", "")) if v else 0.0


def _it201(hh: dict) -> dict:
    t = forms.blank(IT201)
    me, mfj = hh["me"], hh["mfj"]
    L = {}
    w2 = [d["truth"] for d in hh["docs"] if d["kind"] == "w2"]
    rs = [d["truth"] for d in hh["docs"] if d["kind"] == "r"]
    ints = [d["truth"] for d in hh["docs"] if d["kind"] == "int"]
    divs = [d["truth"] for d in hh["docs"] if d["kind"] == "div"]
    necs = [d["truth"] for d in hh["docs"] if d["kind"] == "nec"]
    L["1"] = round(sum(_num(x["box1_wages"]) for x in w2))
    L["2"] = round(sum(_num(x["box1_interest_income"]) + _num(x["box3_us_savings_bond_interest"]) for x in ints))
    L["3"] = round(sum(_num(x["box1a_ordinary_dividends"]) for x in divs))
    L["6"] = round(sum(_num(x["box1_nonemployee_compensation"]) for x in necs))
    L["7"] = round(sum(_num(x["box2a_capital_gain"]) for x in divs))
    L["9"] = round(sum(_num(x["box2a_taxable_amount"]) for x in rs if x["box7b_ira_sep_simple"]))
    L["10"] = round(sum(_num(x["box2a_taxable_amount"]) for x in rs if not x["box7b_ira_sep_simple"]))
    L["17"] = sum(L.get(k, 0) for k in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "13", "14", "15", "16"))
    L["18"] = hh["adjustments"]
    L["19"] = L["17"] - L["18"]
    L["28"] = round(sum(_num(x["box3_us_savings_bond_interest"]) for x in ints))
    L["29"] = min(20000, L["9"] + L["10"]) if L["9"] + L["10"] else 0
    L["24"] = L["19"]
    L["32"] = _sum(L.get("27"), L["28"], L["29"])
    L["33"] = L["24"] - L["32"]
    L["34"] = 16050 if mfj else 8000
    L["35"] = max(0, L["33"] - L["34"])
    L["36"] = 1000 * hh["dependents"]
    L["37"] = max(0, L["35"] - L["36"])
    L["38"] = L["37"]
    L["39"] = nys_tax(L["38"], mfj)
    L["44"] = L["39"]
    L["46"] = L["44"]
    if hh["nyc"]:
        L["47"] = L["38"]
        L["47a"] = nyc_tax(L["47"], mfj)
        L["49"] = L["52"] = L["54"] = L["47a"]
        L["58"] = L["54"]
    elif hh["yonkers"]:
        L["55"] = round(L["46"] * 0.1675)
        L["58"] = L["55"]
    L["59"] = 0
    L["61"] = L["46"] + L.get("58", 0) + L["59"]
    for n, v in L.items():
        if v or n in ("59", "17", "19", "24", "33", "34", "35", "37", "38", "39", "44", "46", "61"):
            t[LINE_KEY[n]] = str(v)
    t["taxpayer_name"], t["taxpayer_ssn"] = f"{me['first']} {me['last']}", me["ssn"]
    return t


# ---------------------------------------------------------------- households and the registry of NY documents
def make_household(rng: random.Random) -> dict:
    """One fake NY taxpayer with W-2s, 1099s and the IT forms computed from them, all agreeing."""
    forms.STATE_HOOKS["NY"] = HOOKS  # installed only while a household is built, so federal documents of NY residents keep their generic boxes
    try:
        return _household(rng)
    finally:
        del forms.STATE_HOOKS["NY"]


def _household(rng: random.Random) -> dict:
    me = Fake(rng, CITIES).person()
    me["addr_state"] = "NY"
    hh = {"me": me, "mfj": rng.random() < 0.3, "dependents": rng.choice([0, 0, 1, 2, 3]), "adjustments": rng.choice([0, 0, 0, 1200, 3500, 6000]),
          "nyc": is_nyc(me["addr_city"]), "yonkers": me["addr_city"] == "Yonkers", "docs": []}

    def add(kind, ft, layout, truth_meta):
        hh["docs"].append({"kind": kind, "form_type": ft, "layout": layout, "truth": truth_meta[0], "meta": truth_meta[1]})

    for _ in range(rng.choice([1, 1, 2])):
        lay = rng.choice(["w2_2025", "w2_2026"])
        add("w2", "w2", lay, forms.make_truth("w2", lay, rng, CITIES, me))
    if rng.random() < 0.6:
        add("int", "1099int", "irs_1099int", forms.make_truth("1099int", "irs_1099int", rng, CITIES, me))
    if rng.random() < 0.35:
        add("div", "1099div", "irs_1099div", forms.make_truth("1099div", "irs_1099div", rng, CITIES, me))
    for _ in range(rng.choice([0, 0, 0, 1, 1, 2])):
        add("r", "1099r", "irs_1099r", forms.make_truth("1099r", "irs_1099r", rng, CITIES, me))
    if rng.random() < 0.15:
        lay = rng.choice(["nec_dec2026", "nec_apr2025"])
        add("nec", "1099nec", lay, forms.make_truth("1099nec", lay, rng, CITIES, me))
    return hh


def household_docs(hh: dict) -> list[dict]:
    """Every document of a household: the federal forms plus IT-2, IT-1099-R and IT-201."""
    docs = [dict(d, part=f"{d['kind']}:{i}") for i, d in enumerate(hh["docs"])]
    w2 = [d for d in hh["docs"] if d["kind"] == "w2"]
    docs.append({"kind": "it2", "form_type": "it2", "layout": "ny_it2", "part": "it2",
                 "truth": {"w2s": [_it2_item(d["truth"], d["meta"]) for d in w2]}, "meta": {}})
    rs = [d for d in hh["docs"] if d["kind"] == "r"]
    me = hh["me"]
    if rs:
        docs.append({"kind": "it1099r", "form_type": "it1099r", "layout": "ny_it1099r", "part": "it1099r", "meta": {},
                     "truth": {"taxpayer_name": f"{me['first']} {me['last']}", "taxpayer_ssn": me["ssn"], "records": [_it1099r_item(d["truth"]) for d in rs]}})
    docs.append({"kind": "it201", "form_type": "it201", "layout": "ny_it201", "part": "it201", "truth": _it201(hh), "meta": {}})
    return docs


def build_doc(spec: dict, seed) -> tuple[str, str, dict, dict]:
    """Rebuild one NY document from its household; the household depends only on the seed and its number."""
    hh = make_household(random.Random(f"{seed}/hh{spec['household']}"))
    d = next(d for d in household_docs(hh) if d["part"] == spec["part"])
    return d["form_type"], d["layout"], d["truth"], d["meta"]


def plan(households: int, start: int, seed) -> list[dict]:
    """Specs for the NY documents; a household stays whole inside one split so related documents never straddle train and held-out."""
    out = []
    for k in range(households):
        for d in household_docs(make_household(random.Random(f"{seed}/hh{k}"))):
            out.append({"form_type": d["form_type"], "layout": d["layout"], "pack": "ny", "household": k, "part": d["part"],
                        "split": "heldout" if k % 5 == 4 else "train"})
    for i, s in enumerate(out):
        s["doc_id"] = f"{start + i:04d}-{s['layout']}-ny"
    return out


# ---------------------------------------------------------------- schemas, scoring leaves, PDF filling
def _it2_schema():
    item = forms._obj(IT2_ITEM, "IT-2 W-2 statement")
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "tax-intake/it2", "type": "object", "title": forms.TITLES["it2"], "additionalProperties": False,
            "required": ["w2s"], "properties": {"w2s": {"type": "array", "minItems": 1, "maxItems": 2, "items": item,
                                                        "description": "Each W-2 summarized on the page, top to bottom"}}}


def _it1099r_schema():
    item = forms._obj(IT1099R_ITEM, "IT-1099-R record")
    top = forms._obj(IT1099R_TOP, forms.TITLES["it1099r"])
    top["properties"]["records"] = {"type": "array", "minItems": 1, "maxItems": 2, "items": item, "description": "Each 1099-R summarized on the page, top to bottom"}
    top["required"].append("records")
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "tax-intake/it1099r", **top}


def _it201_schema():
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": "tax-intake/it201", **forms._obj(IT201, forms.TITLES["it201"])}


def _leaves(item_fields, arr, top=()):
    def gen(truth):
        for f in top:
            yield f.key, truth[f.key], f
        for i, item in enumerate(truth[arr]):
            for f in item_fields:
                yield f"{arr}[{i}].{f.key}", item[f.key], f
    return gen


# Widgets of W-2 Record 1 on the 2026 IT-2. The 2026 form splits box 8 into 8a (allocated tips) and 8b (Treasury tipped occupation
# codes, Box_8b_1 and Box_8b_2); the item has no 8b key, so that box stays empty, as does Box_c3_county (Country).
IT2_WIDGETS = {"employee_ssn": "Box_a", "employer_ein": "Box_b", "employer_name": "Box_c1", "employer_street": "Box_c2", "employer_city": "Box_c3_city",
               "employer_state": "Box_c3_state", "employer_zip": "Box_c3_zip", "box1_wages": "Box_1", "box8_allocated_tips": "Box_8a",
               "box10_dependent_care": "Box_10", "box11_nonqualified_plans": "Box_11", "box16a_nys_wages": "Box_16a", "box17a_nys_tax": "Box_17a",
               "box15b_other_state": "Box_15b", "box16b_other_state_wages": "Box_16b", "box17b_other_state_tax": "Box_17b",
               **{f"box12{s}_amount": f"Box_12{s}" for s in "abcd"}, **{f"box12{s}_code": f"12{s}_code" for s in "abcd"},
               **{f"box14{s}_amount": f"Box_14{s}" for s in "abcd"}, **{f"box14{s}_description": f"14{s}_description" for s in "abcd"},
               **{f"box18{s}_local_wages": f"Box_18{s}" for s in "ab"}, **{f"box19{s}_local_tax": f"Box_19{s}" for s in "ab"},
               **{f"box20{s}_locality": f"Box_20{s}" for s in "ab"}}
IT2_CHECKS = {"box13_statutory_employee": "Box_13a", "box13_retirement_plan": "Box_13b", "box13_third_party_sick_pay": "Box_13c"}


def _it2_widget(name: str, i: int) -> str:
    """W-2 Record 2 prefixes its widgets with "2_", except its box 13 check boxes, which the form names "2 Box_13a" with a space."""
    if i == 0:
        return name
    return f"2 {name}" if name in IT2_CHECKS.values() else f"2_{name}"


def _it2_values(t, meta, layout):
    d, checks = {}, set()
    for i, it in enumerate(t["w2s"]):
        for key, v in it.items():
            if key in IT2_CHECKS:
                if v:
                    checks.add(_it2_widget(IT2_CHECKS[key], i))
            elif v not in (None, ""):
                d[_it2_widget(IT2_WIDGETS[key], i)] = v
    return d, checks


# Widgets of 1099-R Record 1 on the 2026 IT-1099-R; Record 2 appends "2" to each name. The right column prints the federal 1099-R's
# box numbers (14, 16, 17, 18, 19) but its widgets keep the numbers of an older layout (Box 12a Dollar sits in box 14).
IT1099R_WIDGETS = {"recipient_ssn": "Recipient's ID", "payer_ein": "Payer's FIN", "account_number": "Box C_account_number",
                   "box1_gross_distribution": "Box 1 Dollar", "box2a_taxable_amount": "Box 2a Dollar", "box3_capital_gain": "Box 3 Dollar",
                   "box7_distribution_codes": "Dist-Code", "box9b_total_employee_contributions": "Box 9b Dollar", "box10_irr_amount": "Box 10 Dollar",
                   "box11_first_year_roth": "Box 11a", "box14_state_tax": "Box 12a Dollar", "box16_state_distribution": "Box 14 Dollar",
                   "box17a_local_tax": "Box 15a Dollar", "box17b_local_tax": "Box 15b Dollar", "box18a_locality": "Locality Name A",
                   "box18b_locality": "Locality Name B", "box19a_local_distribution": "Box 17a Dollar", "box19b_local_distribution": "Box 17b Dollar"}
IT1099R_CHECKS = {"box2b_taxable_amount_not_determined": "Box 2b", "box2b_total_distribution": "Box 2b -TD"}


def _it1099r_values(t, meta, layout):
    d, checks = {"Recipent's Name": t["taxpayer_name"], "Recipient's SSN": t["taxpayer_ssn"]}, set()  # "Recipent" is the form's own spelling
    for i, it in enumerate(t["records"]):
        n = "2" if i else ""
        for key, name in IT1099R_WIDGETS.items():
            if it[key]:
                d[name + n] = it[key]
        if it["box9a_percentage_of_total"]:  # box 9a is two widgets either side of a printed decimal point
            whole, _, frac = it["box9a_percentage_of_total"].partition(".")
            d["Percentage Box 1" + n] = whole
            if frac:
                d["Percentage Box 2" + n] = frac
        d["Payer's Name & Addr-1" + n] = it["payer_name"]
        d["Payer's Name & Addr-1B" + n] = f"{it['payer_street']}, {it['payer_city']}, {it['payer_state']} {it['payer_zip']}"
        for key, name in IT1099R_CHECKS.items():
            if it[key]:
                checks.add(name + n)
    return d, checks


def _it201_values(t, meta, layout):
    d = {"TP_SSN": t["taxpayer_ssn"], "Name_as_page1": t["taxpayer_name"]}
    for f in IT201[2:]:
        if t[f.key]:
            d["Line" + re.match(r"line(\d+[a-e]?)_", f.key)[1]] = t[f.key]
    return d, set()


def register():
    forms.register_form("it2", "Form IT-2 Summary of W-2 Statements (New York State)", _it2_schema, _leaves(IT2_ITEM, "w2s"), None, array=("w2s", IT2_ITEM))
    forms.register_form("it1099r", "Form IT-1099-R Summary of Federal Form 1099-R Statements (New York State)", _it1099r_schema,
                        _leaves(IT1099R_ITEM, "records", IT1099R_TOP), None, array=("records", IT1099R_ITEM))
    forms.register_form("it201", "Form IT-201 Resident Income Tax Return, lines 1 to 61 including New York City tax (New York State)", _it201_schema,
                        lambda t: ((f.key, t[f.key], f) for f in IT201), None, IT201)
    forms.ZERO_IS_BLANK.update({"it2", "it1099r", "it201"})
    render_pdf.register("ny_it2", URLS["it2"], [0], 1.0, _it2_values)
    render_pdf.register("ny_it1099r", URLS["it1099r"], [0], 1.0, _it1099r_values)
    render_pdf.register("ny_it201", URLS["it201"], [1, 2], 1.0, _it201_values)
