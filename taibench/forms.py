"""Form catalog: the fields of every form type, their JSON schemas and fake ground-truth values.

One schema per form type is the contract the intake app reuses. Amounts and identifiers are strings (a vision
model asked for numbers drops decimal points); a blank box is an explicit null, never an omitted key.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .people import (BANKS, BROKERS, EMPLOYERS, FUNDS, LENDERS, LOCALITY, NO_TAX_STATES, PAYROLL_COMPANIES, PENSIONS,
                     Fake)

MONEY, TIN, TEXT, CODE, BOOL = "money", "tin", "text", "code", "bool"
CORE_KINDS = {MONEY, TIN, CODE}
# An address is four keys, as the entry screens of tax software ask for it; one line would hide the city line the forms print apart.
ADDR_PARTS = (("street", "street address (number and street name only)"), ("city", "city"), ("state", "two-letter state abbreviation"), ("zip", "ZIP code"))


@dataclass(frozen=True)
class F:
    key: str
    label: str
    kind: str = TEXT

    @property
    def core(self) -> bool:
        return self.kind in CORE_KINDS


def addr_fields(prefix: str, label: str) -> list:
    return [F(f"{prefix}_{k}", f"{label} {what}") for k, what in ADDR_PARTS]


def addr_truth(prefix: str, who: dict) -> dict:
    return {f"{prefix}_{k}": who[f"addr_{k}"] for k, _ in ADDR_PARTS}


def m(x: float) -> str:
    return f"{x:,.2f}"


def _money(prefix: str, label: str, n: int = 1):
    return [F(f"{prefix}{i}" if n > 1 else prefix, label, MONEY) for i in range(1, n + 1)]


# ---------------------------------------------------------------- W-2
SS_WAGE_BASE = 184500  # 2026 social security wage base
SS_RATE = 0.062
# Box 14b entries: one or two Treasury Tipped Occupation Codes from IRS.gov/TippedOccupations. Keep four, because rng.choice takes a
# different number of draws for another count and every later value of a seed would change.
W2_TTOCS = ("402", "401, 407", "102", "203")


def _w2_state_rows():
    out = []
    for i in (1, 2):
        out += [F(f"state{i}_code", f"Box 15 state, line {i}"), F(f"state{i}_employer_id", f"Box 15 employer's state ID number, line {i}"),
                F(f"box16_state{i}_wages", f"Box 16 state wages, line {i}", MONEY), F(f"box17_state{i}_tax", f"Box 17 state income tax, line {i}", MONEY),
                F(f"box18_local{i}_wages", f"Box 18 local wages, line {i}", MONEY), F(f"box19_local{i}_tax", f"Box 19 local income tax, line {i}", MONEY),
                F(f"box20_locality{i}", f"Box 20 locality name, line {i}")]
    return out


W2 = [F("employee_ssn", "Box a employee's social security number", TIN), F("employer_ein", "Box b employer identification number", TIN),
      F("employer_name", "Box c employer's name"), *addr_fields("employer", "Box c employer's"), F("control_number", "Box d control number"),
      F("employee_first_name", "Box e employee's first name and initial"), F("employee_last_name", "Box e employee's last name"),
      *addr_fields("employee", "Box f employee's"),
      F("box1_wages", "Box 1 wages, tips, other compensation", MONEY), F("box2_federal_withheld", "Box 2 federal income tax withheld", MONEY),
      F("box3_ss_wages", "Box 3 social security wages", MONEY), F("box4_ss_tax", "Box 4 social security tax withheld", MONEY),
      F("box5_medicare_wages", "Box 5 Medicare wages and tips", MONEY), F("box6_medicare_tax", "Box 6 Medicare tax withheld", MONEY),
      F("box7_ss_tips", "Box 7 social security tips", MONEY), F("box8_allocated_tips", "Box 8 allocated tips", MONEY),
      F("box10_dependent_care", "Box 10 dependent care benefits", MONEY), F("box11_nonqualified_plans", "Box 11 nonqualified plans", MONEY)]
for _s in "abcd":
    W2 += [F(f"box12{_s}_code", f"Box 12{_s} code", CODE), F(f"box12{_s}_amount", f"Box 12{_s} amount", MONEY)]
W2 += [F("box13_statutory_employee", "Box 13 statutory employee", BOOL), F("box13_retirement_plan", "Box 13 retirement plan", BOOL),
       F("box13_third_party_sick_pay", "Box 13 third-party sick pay", BOOL), F("box14a_other", "Box 14 other (2026: 14a)"),
       F("box14b_tipped_occupation_codes", "Box 14b Treasury tipped occupation codes (2026 layout only)")] + _w2_state_rows()

# ---------------------------------------------------------------- 1099 family
def _party(prefix: str, who: str):
    return [F(f"{prefix}_name", f"{who} name"), F(f"{prefix}_address", f"{who} address"), F(f"{prefix}_tin", f"{who} TIN", TIN)]


INT_BODY = [F("box1_interest_income", "Box 1 interest income", MONEY), F("box2_early_withdrawal_penalty", "Box 2 early withdrawal penalty", MONEY),
            F("box3_us_savings_bond_interest", "Box 3 interest on U.S. savings bonds and Treasury obligations", MONEY),
            F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY), F("box5_investment_expenses", "Box 5 investment expenses", MONEY),
            F("box6_foreign_tax_paid", "Box 6 foreign tax paid", MONEY), F("box7_foreign_country", "Box 7 foreign country or U.S. possession"),
            F("box8_tax_exempt_interest", "Box 8 tax-exempt interest", MONEY), F("box9_private_activity_bond_interest", "Box 9 specified private activity bond interest", MONEY),
            F("box10_market_discount", "Box 10 market discount", MONEY), F("box11_bond_premium", "Box 11 bond premium", MONEY),
            F("box12_bond_premium_treasury", "Box 12 bond premium on Treasury obligations", MONEY),
            F("box13_bond_premium_tax_exempt", "Box 13 bond premium on tax-exempt bond", MONEY), F("box14_cusip", "Box 14 tax-exempt bond CUSIP number"),
            F("box15_state", "Box 15 state"), F("box16_state_id", "Box 16 state identification number"), F("box17_state_tax", "Box 17 state tax withheld", MONEY)]
DIV_BODY = [F("box1a_ordinary_dividends", "Box 1a total ordinary dividends", MONEY), F("box1b_qualified_dividends", "Box 1b qualified dividends", MONEY),
            F("box2a_capital_gain", "Box 2a total capital gain distributions", MONEY), F("box2b_unrecaptured_1250", "Box 2b unrecaptured section 1250 gain", MONEY),
            F("box2c_section_1202", "Box 2c section 1202 gain", MONEY), F("box2d_collectibles_gain", "Box 2d collectibles (28%) gain", MONEY),
            F("box2e_section_897_ordinary", "Box 2e section 897 ordinary dividends", MONEY), F("box2f_section_897_capital_gain", "Box 2f section 897 capital gain", MONEY),
            F("box3_nondividend_distributions", "Box 3 nondividend distributions", MONEY), F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY),
            F("box5_section_199a", "Box 5 section 199A dividends", MONEY), F("box6_investment_expenses", "Box 6 investment expenses", MONEY),
            F("box7_foreign_tax_paid", "Box 7 foreign tax paid", MONEY), F("box8_foreign_country", "Box 8 foreign country or U.S. possession"),
            F("box9_cash_liquidation", "Box 9 cash liquidation distributions", MONEY), F("box10_noncash_liquidation", "Box 10 noncash liquidation distributions", MONEY),
            F("box12_exempt_interest_dividends", "Box 12 exempt-interest dividends", MONEY), F("box13_private_activity_bond_dividends", "Box 13 specified private activity bond interest dividends", MONEY),
            F("box14_state", "Box 14 state"), F("box15_state_id", "Box 15 state identification number"), F("box16_state_tax", "Box 16 state tax withheld", MONEY)]
RECIP = [F("recipient_name", "Recipient's name"), *addr_fields("recipient", "Recipient's"), F("recipient_tin", "Recipient's TIN", TIN)]
PAYER = [F("payer_name", "Payer's name"), *addr_fields("payer", "Payer's"), F("payer_tin", "Payer's TIN", TIN)]
ACCT = [F("account_number", "Account number")]

INT = PAYER + RECIP + ACCT + INT_BODY
DIV = PAYER + RECIP + ACCT + DIV_BODY
NEC = PAYER + [F("payer_phone", "Payer's telephone number")] + RECIP + ACCT + [
    F("box1_nonemployee_compensation", "Box 1 nonemployee compensation (box 1a in the Rev. December 2026 form)", MONEY),
    F("box1b_cash_tips", "Box 1b cash tips (Rev. December 2026 only)", MONEY), F("box1c_ttoc", "Box 1c Treasury tipped occupation code (Rev. December 2026 only)"),
    F("box1d_overtime_compensation", "Box 1d overtime compensation (Rev. December 2026 only)", MONEY),
    F("box2_direct_sales", "Box 2 payer made direct sales of $5,000 or more", BOOL), F("box3_golden_parachute", "Box 3 excess golden parachute payments", MONEY),
    F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY), F("box5_state_tax", "Box 5 state tax withheld", MONEY),
    F("box6_state_no", "Box 6 state/payer's state number"), F("box7_state_income", "Box 7 state income", MONEY)]
R = PAYER + RECIP + ACCT + [
    F("box1_gross_distribution", "Box 1 gross distribution", MONEY), F("box2a_taxable_amount", "Box 2a taxable amount", MONEY),
    F("box2b_taxable_amount_not_determined", "Box 2b taxable amount not determined", BOOL), F("box2b_total_distribution", "Box 2b total distribution", BOOL),
    F("box3_capital_gain", "Box 3 capital gain included in box 2a", MONEY), F("box4_federal_withheld", "Box 4 federal income tax withheld", MONEY),
    F("box5_employee_contributions", "Box 5 employee contributions, designated Roth contributions or insurance premiums", MONEY),
    F("box6_nua", "Box 6 net unrealized appreciation in employer's securities", MONEY), F("box7a_distribution_codes", "Box 7a distribution code(s)", CODE),
    F("box7b_ira_sep_simple", "Box 7b IRA/SEP/SIMPLE", BOOL), F("box8_other", "Box 8 other", MONEY),
    F("box9a_percentage_of_total", "Box 9a percentage of total distribution"), F("box9b_total_employee_contributions", "Box 9b total employee contributions", MONEY),
    F("box10_irr_amount", "Box 10 amount allocable to IRR within 5 years", MONEY), F("box14_state_tax", "Box 14 state tax withheld", MONEY),
    F("box15_state_id", "Box 15 state/payer's state number"), F("box16_state_distribution", "Box 16 state distribution", MONEY),
    F("box17_local_tax", "Box 17 local tax withheld", MONEY), F("box18_locality", "Box 18 name of locality"), F("box19_local_distribution", "Box 19 local distribution", MONEY)]
F1098 = [F("lender_name", "Recipient's/lender's name"), *addr_fields("lender", "Recipient's/lender's"), F("lender_tin", "Recipient's/lender's TIN", TIN),
         F("borrower_name", "Payer's/borrower's name"), *addr_fields("borrower", "Payer's/borrower's"), F("borrower_tin", "Payer's/borrower's TIN", TIN),
         F("account_number", "Account number"), F("box1_mortgage_interest", "Box 1 mortgage interest received", MONEY),
         F("box2_outstanding_principal", "Box 2 outstanding mortgage principal", MONEY), F("box3_origination_date", "Box 3 mortgage origination date"),
         F("box4_refund_of_overpaid_interest", "Box 4 refund of overpaid interest", MONEY), F("box5_mortgage_insurance_premiums", "Box 5 mortgage insurance premiums", MONEY),
         F("box6_points_paid", "Box 6 points paid on purchase of principal residence", MONEY),
         F("box7_same_address", "Box 7 address of property is the same as the borrower's", BOOL), F("box8_property_address", "Box 8 address or description of property"),
         F("box9_number_of_properties", "Box 9 number of properties securing the mortgage"), F("box10_other", "Box 10 other"),
         F("box11_acquisition_date", "Box 11 mortgage acquisition date")]
SSA = [F("beneficiary_name", "Box 1 beneficiary's name"), *addr_fields("beneficiary", "Box 1 beneficiary's"), F("beneficiary_ssn", "Box 2 beneficiary's social security number", TIN),
       F("box3_benefits_paid", "Box 3 benefits paid", MONEY), F("box4_benefits_repaid", "Box 4 benefits repaid to SSA", MONEY),
       F("box5_net_benefits", "Box 5 net benefits", MONEY), F("box6_voluntary_withholding", "Box 6 voluntary federal income tax withheld", MONEY),
       F("claim_number", "Box 8 claim number")]
STATEMENT = [F("broker_name", "Brokerage firm name"), F("account_number", "Account number"), F("recipient_name", "Account owner's name"),
             F("recipient_tin", "Account owner's TIN", TIN), F("tax_year", "Tax year")]
_ident_keys = {f.key for f in PAYER + RECIP + ACCT}
STATEMENT_INT = [f for f in INT if f.key not in _ident_keys]
STATEMENT_DIV = [f for f in DIV if f.key not in _ident_keys]

FIELDS = {"w2": W2, "1099int": INT, "1099div": DIV, "1099nec": NEC, "1099r": R, "1098": F1098, "ssa1099": SSA}
TITLES = {"w2": "Form W-2 Wage and Tax Statement", "1099int": "Form 1099-INT Interest Income", "1099div": "Form 1099-DIV Dividends and Distributions",
          "1099nec": "Form 1099-NEC Nonemployee Compensation", "1099r": "Form 1099-R Distributions From Pensions, Annuities, Retirement or Profit-Sharing Plans, IRAs, Insurance Contracts",
          "1098": "Form 1098 Mortgage Interest Statement", "ssa1099": "Form SSA-1099 Social Security Benefit Statement",
          "w2_sheet": "a payroll company's page of up to four W-2 Wage and Tax Statements", "statement": "a consolidated brokerage tax statement with 1099-INT and 1099-DIV sections"}
FORM_TYPES = list(TITLES)


def _field_schema(f: F) -> dict:
    t = "boolean" if f.kind == BOOL else "string"
    s = {"type": [t, "null"] if f.kind != BOOL else t, "description": f.label}
    if f.kind == MONEY:
        s["description"] += ", as printed with the decimal point, for example 1,234.56; null when the box is empty"
    return s


def _obj(fields: list[F], title: str) -> dict:
    return {"type": "object", "title": title, "additionalProperties": False,
            "properties": {f.key: _field_schema(f) for f in fields}, "required": [f.key for f in fields]}


# Form types whose empty amount boxes print ".00" themselves: a model reading that as 0.00 or 00 has read an empty box.
ZERO_IS_BLANK: set = set()
SCHEMAS: dict = {}
LEAVES: dict = {}


def schema_for(form_type: str) -> dict:
    """JSON schema (draft 2020-12) of one form type, also used as Ollama's `format`."""
    if form_type in SCHEMAS:
        return SCHEMAS[form_type]()
    base = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": f"tax-intake/{form_type}"}
    if form_type == "w2_sheet":
        item = _obj(W2, "W-2")
        return {**base, "type": "object", "title": TITLES[form_type], "additionalProperties": False, "required": ["w2s"],
                "properties": {"w2s": {"type": "array", "minItems": 1, "maxItems": 4, "items": item, "description": "Every W-2 on the page, in reading order, left to right then top to bottom"}}}
    if form_type == "statement":
        top = _obj(STATEMENT, TITLES[form_type])
        top["properties"]["form_1099_int"] = {**_obj(STATEMENT_INT, "1099-INT section"), "type": ["object", "null"]}
        top["properties"]["form_1099_div"] = {**_obj(STATEMENT_DIV, "1099-DIV section"), "type": ["object", "null"]}
        top["required"] += ["form_1099_int", "form_1099_div"]
        return {**base, **top}
    return {**base, **_obj(FIELDS[form_type], TITLES[form_type])}


def blank(fields: list[F]) -> dict:
    return {f.key: (False if f.kind == BOOL else None) for f in fields}


# ---------------------------------------------------------------- fake ground truth
# State packs register per-state box fillers here: STATE_HOOKS["NY"]["w2"](t, per, emp, wages, rng); the "r" hook takes (t, per, gross, rng)
# and the "nec" hook (t, per, amount, rng).
STATE_HOOKS: dict[str, dict] = {}


def _pick(rng, p):
    return rng.random() < p


def _report_tips_as_code_tp(codes: list, tips: float) -> None:
    """Make box 12 code TP the reported tips, as the 2026 W-2 instructions define it: the total cash tips reported to the employer, which
    boxes 1, 5 and 7 include. A drawn TP keeps its slot when there are tips and leaves box 12 when there are none. Tips without a drawn
    TP take the next free slot or, with all four taken, the last slot not holding code D, since box 1 is box 5 less that deferral."""
    at = next((i for i, (c, _) in enumerate(codes) if c == "TP"), None)
    if at is not None and tips:
        codes[at] = ("TP", tips)
    elif at is not None:
        del codes[at]
    elif tips:
        if len(codes) == 4:
            del codes[max(i for i, (c, _) in enumerate(codes) if c != "D")]
        codes.append(("TP", tips))


def _w2_truth(rng: random.Random, layout: str, fake: Fake) -> tuple[dict, dict]:
    t = blank(W2)
    per, emp = fake.person(), fake.org(EMPLOYERS)
    wages = round(rng.uniform(18000, 240000), 2)
    k401 = round(min(wages * rng.uniform(0.02, 0.12), 24500), 2) if _pick(rng, 0.6) else 0
    b1 = round(wages - k401, 2)
    t.update(employee_ssn=per["ssn"], employer_ein=emp["ein"], employer_name=emp["name"],
             **addr_truth("employer", emp), control_number=str(rng.randint(10000, 99999)) if _pick(rng, 0.7) else None,
             employee_first_name=per["first"] + (f" {per['middle']}" if per["middle"] else ""), employee_last_name=per["last"],
             **addr_truth("employee", per), box1_wages=m(b1), box2_federal_withheld=m(b1 * rng.uniform(0.07, 0.22)),
             box5_medicare_wages=m(wages), box6_medicare_tax=m(wages * 0.0145))
    t["box13_retirement_plan"] = bool(k401)
    # `wages` already holds the reported tips, as boxes 1 and 5 must, so box 3 is the pay without them. Boxes 3 and 7 together stop at the
    # wage base; the tips are counted first so box 7 shows every reported tip, and box 4 is the tax on both.
    # The tips draw keeps this place in the random stream, so a seed's other values stay as they were generated.
    tips = round(rng.uniform(800, 9000), 2) if _pick(rng, 0.08) else 0
    box3 = round(min(wages - tips, SS_WAGE_BASE - tips), 2)
    t.update(box3_ss_wages=m(box3), box4_ss_tax=m(round(box3 + tips, 2) * SS_RATE))
    if tips:
        t["box7_ss_tips"] = m(tips)
    if _pick(rng, 0.05):
        t["box8_allocated_tips"] = m(rng.uniform(300, 4000))
    if _pick(rng, 0.12):
        t["box10_dependent_care"] = m(rng.uniform(1000, 5000))
    if _pick(rng, 0.05):
        t["box11_nonqualified_plans"] = m(rng.uniform(2000, 30000))
    codes = []
    if k401:
        codes.append(("D", k401))
    if _pick(rng, 0.7):
        codes.append(("DD", round(rng.uniform(4000, 22000), 2)))
    if _pick(rng, 0.25):
        codes.append(("W", round(rng.uniform(500, 4300), 2)))
    if _pick(rng, 0.1):
        codes.append(("E", round(rng.uniform(500, 4000), 2)))
    if layout == "w2_2026":
        # A TP is still drawn here, amount and all, and only settled after the shuffle, so the shuffle takes the draws it always took
        # and a seed's other values, and the later documents of a New York household, stay as generated.
        extra = [("TT", rng.uniform(500, 9000)), ("TP", rng.uniform(300, 12000)), ("TA", rng.uniform(250, 1000))]
        for c, a in extra:
            if _pick(rng, 0.22) and len(codes) < 4:
                codes.append((c, round(a, 2)))
    rng.shuffle(codes)
    if layout == "w2_2026":
        _report_tips_as_code_tp(codes, tips)
    for i, (c, a) in enumerate(codes[:4]):
        t[f"box12{'abcd'[i]}_code"], t[f"box12{'abcd'[i]}_amount"] = c, m(a)
    if _pick(rng, 0.15):
        t["box14a_other"] = rng.choice(["UNION DUES 412.00", "CA SDI 1033.50", "HSA 1200.00", "PARKING 780.00"])
    if layout == "w2_2026":
        # Box 14b names the occupations of the tips that code TP reports, so only a tipped W-2 fills it. The 15% draw and its choice stay
        # in the random stream; a tipped W-2 that drew no code takes one from its tips' cents, which needs no draw.
        drawn = rng.choice(W2_TTOCS) if _pick(rng, 0.15) else None
        if tips:
            t["box14b_tipped_occupation_codes"] = drawn or W2_TTOCS[round(tips * 100) % len(W2_TTOCS)]
    st = per["addr_state"]
    if "w2" in STATE_HOOKS.get(st, {}):
        STATE_HOOKS[st]["w2"](t, per, emp, b1, rng)
    elif st not in NO_TAX_STATES:
        t.update(state1_code=st, state1_employer_id=f"{rng.randint(100000, 999999)}-{rng.randint(100, 999)}", box16_state1_wages=m(b1),
                 box17_state1_tax=m(b1 * rng.uniform(0.03, 0.065)))
        if st in LOCALITY and _pick(rng, 0.6):
            t.update(box18_local1_wages=m(b1), box19_local1_tax=m(b1 * rng.uniform(0.01, 0.038)), box20_locality1=LOCALITY[st])
        if _pick(rng, 0.07):
            t.update(state2_code=emp["addr_state"], state2_employer_id=f"{rng.randint(100000, 999999)}-{rng.randint(100, 999)}",
                     box16_state2_wages=m(b1 * 0.2), box17_state2_tax=m(b1 * 0.2 * 0.04))
    meta = {"employee": per, "employer": emp}
    return t, meta


def _party_fields(prefix: str, who: dict, with_addr=True) -> dict:
    d = {f"{prefix}_name": who["name"] if "name" in who else None}
    return d


def _recipient(fake: Fake):
    per = fake.person()
    name = f"{per['first']} {per['last']}"
    return per, {"recipient_name": name, **addr_truth("recipient", per), "recipient_tin": per["ssn"]}


def _payer(fake: Fake, names, prefix="payer"):
    o = fake.org(names)
    return o, {f"{prefix}_name": o["name"], **addr_truth(prefix, o), f"{prefix}_tin": o["ein"]}


def _int_body(rng: random.Random, t: dict, addr_state: str):
    interest = round(rng.uniform(40, 18000), 2)
    t["box1_interest_income"] = m(interest)
    if _pick(rng, 0.08):
        t["box2_early_withdrawal_penalty"] = m(interest * rng.uniform(0.02, 0.2))
    if _pick(rng, 0.1):
        t["box3_us_savings_bond_interest"] = m(rng.uniform(30, 2500))
    if _pick(rng, 0.07):
        t["box4_federal_withheld"] = m(interest * 0.24)
    if _pick(rng, 0.05):
        t["box5_investment_expenses"] = m(rng.uniform(5, 150))
    if _pick(rng, 0.06):
        t["box6_foreign_tax_paid"] = m(rng.uniform(5, 300))
        t["box7_foreign_country"] = rng.choice(["Canada", "Germany", "Japan", "Mexico"])
    if _pick(rng, 0.12):
        t["box8_tax_exempt_interest"] = m(rng.uniform(40, 4000))
        if _pick(rng, 0.3):
            t["box9_private_activity_bond_interest"] = m(rng.uniform(20, 900))
    if _pick(rng, 0.05):
        t["box10_market_discount"] = m(rng.uniform(10, 400))
    if _pick(rng, 0.05):
        t["box11_bond_premium"] = m(rng.uniform(10, 400))
    if _pick(rng, 0.08):
        t["box14_cusip"] = f"{rng.choice(['04', '13', '59', '88'])}{rng.randint(1000000, 9999999)}"
    if addr_state not in NO_TAX_STATES and _pick(rng, 0.45):
        t["box15_state"], t["box16_state_id"] = addr_state, f"{rng.randint(100000, 999999)}"
        t["box17_state_tax"] = m(interest * rng.uniform(0.02, 0.06))


def _div_body(rng: random.Random, t: dict, addr_state: str):
    ordinary = round(rng.uniform(60, 25000), 2)
    t["box1a_ordinary_dividends"] = m(ordinary)
    if _pick(rng, 0.8):
        t["box1b_qualified_dividends"] = m(ordinary * rng.uniform(0.3, 1.0))
    if _pick(rng, 0.4):
        t["box2a_capital_gain"] = m(rng.uniform(20, 9000))
        if _pick(rng, 0.2):
            t["box2b_unrecaptured_1250"] = m(rng.uniform(10, 500))
        if _pick(rng, 0.1):
            t["box2d_collectibles_gain"] = m(rng.uniform(10, 500))
    if _pick(rng, 0.12):
        t["box3_nondividend_distributions"] = m(rng.uniform(10, 1500))
    if _pick(rng, 0.06):
        t["box4_federal_withheld"] = m(ordinary * 0.24)
    if _pick(rng, 0.2):
        t["box5_section_199a"] = m(ordinary * rng.uniform(0.05, 0.4))
    if _pick(rng, 0.06):
        t["box6_investment_expenses"] = m(rng.uniform(5, 200))
    if _pick(rng, 0.15):
        t["box7_foreign_tax_paid"] = m(rng.uniform(5, 600))
        t["box8_foreign_country"] = rng.choice(["Canada", "Germany", "Japan", "Various"])
    if _pick(rng, 0.04):
        t["box9_cash_liquidation"] = m(rng.uniform(100, 3000))
    if _pick(rng, 0.1):
        t["box12_exempt_interest_dividends"] = m(rng.uniform(20, 1800))
        if _pick(rng, 0.3):
            t["box13_private_activity_bond_dividends"] = m(rng.uniform(10, 400))
    if addr_state not in NO_TAX_STATES and _pick(rng, 0.35):
        t["box14_state"], t["box15_state_id"] = addr_state, f"{rng.randint(100000, 999999)}"
        t["box16_state_tax"] = m(ordinary * rng.uniform(0.02, 0.06))


def _int_truth(rng, layout, fake):
    t = blank(INT)
    per, r = _recipient(fake)
    payer, p = _payer(fake, BANKS)
    t.update(p), t.update(r)
    t["account_number"] = fake.account() if _pick(rng, 0.8) else None
    _int_body(rng, t, per["addr_state"])
    return t, {"recipient": per, "payer": payer}


def _div_truth(rng, layout, fake):
    t = blank(DIV)
    per, r = _recipient(fake)
    payer, p = _payer(fake, FUNDS + BROKERS)
    t.update(p), t.update(r)
    t["account_number"] = fake.account() if _pick(rng, 0.8) else None
    _div_body(rng, t, per["addr_state"])
    return t, {"recipient": per, "payer": payer}


# Box 1c entries on the Rev. December 2026 1099-NEC: Treasury Tipped Occupation Codes from IRS.gov/TippedOccupations (402 home landscaping,
# 407 home cleaning, 506 pet caretakers). Keep three, because rng.choice takes a different number of draws for another count and every
# later value of a seed would change.
NEC_TTOCS = ("402", "407", "506")


def _nec_truth(rng, layout, fake):
    t = blank(NEC)
    per, r = _recipient(fake)
    payer, p = _payer(fake, EMPLOYERS)
    t.update(p), t.update(r)
    t["payer_phone"] = payer["phone"]
    t["account_number"] = fake.account() if _pick(rng, 0.3) else None
    amt = round(rng.uniform(600, 180000), 2)
    t["box1_nonemployee_compensation"] = m(amt)
    if layout == "nec_dec2026":
        if _pick(rng, 0.2):
            t["box1b_cash_tips"] = m(rng.uniform(200, 9000))
            t["box1c_ttoc"] = rng.choice(NEC_TTOCS)
        if _pick(rng, 0.15):
            t["box1d_overtime_compensation"] = m(rng.uniform(300, 12000))
    t["box2_direct_sales"] = _pick(rng, 0.05)
    if _pick(rng, 0.03):
        t["box3_golden_parachute"] = m(rng.uniform(5000, 50000))
    if _pick(rng, 0.08):
        t["box4_federal_withheld"] = m(amt * 0.24)
    if "nec" in STATE_HOOKS.get(per["addr_state"], {}):
        STATE_HOOKS[per["addr_state"]]["nec"](t, per, amt, rng)
    elif per["addr_state"] not in NO_TAX_STATES and _pick(rng, 0.3):
        t["box5_state_tax"], t["box6_state_no"], t["box7_state_income"] = m(amt * 0.04), f"{per['addr_state']}-{rng.randint(10000, 99999)}", m(amt)
    return t, {"recipient": per, "payer": payer}


def _r_truth(rng, layout, fake):
    t = blank(R)
    per, r = _recipient(fake)
    payer, p = _payer(fake, PENSIONS)
    t.update(p), t.update(r)
    t["account_number"] = fake.account() if _pick(rng, 0.6) else None
    gross = round(rng.uniform(500, 150000), 2)
    t["box1_gross_distribution"] = m(gross)
    code = rng.choice(["7", "1", "2", "3", "4", "G", "H", "B", "7D", "1G", "8J"])
    t["box7a_distribution_codes"] = code
    if code in ("G", "H"):
        t["box2a_taxable_amount"] = None
        t["box2b_taxable_amount_not_determined"] = False
    else:
        taxable = round(gross * rng.choice([1.0, 1.0, 0.85, 0.6]), 2)
        t["box2a_taxable_amount"] = m(taxable)
        t["box2b_taxable_amount_not_determined"] = _pick(rng, 0.08)
    t["box2b_total_distribution"] = _pick(rng, 0.25)
    t["box4_federal_withheld"] = m(gross * rng.choice([0.1, 0.2, 0.22])) if _pick(rng, 0.65) else None
    t["box7b_ira_sep_simple"] = _pick(rng, 0.45)
    if _pick(rng, 0.1):
        t["box5_employee_contributions"] = m(rng.uniform(500, 8000))
    if _pick(rng, 0.04):
        t["box3_capital_gain"] = m(rng.uniform(100, 5000))
    if _pick(rng, 0.03):
        t["box6_nua"] = m(rng.uniform(1000, 20000))
    if "r" in STATE_HOOKS.get(per["addr_state"], {}):
        STATE_HOOKS[per["addr_state"]]["r"](t, per, gross, rng)
    elif per["addr_state"] not in NO_TAX_STATES and _pick(rng, 0.4):
        t["box14_state_tax"] = m(gross * 0.03)
        t["box15_state_id"] = f"{per['addr_state']}/{rng.randint(10000, 99999)}"
        t["box16_state_distribution"] = m(gross)
        if per["addr_state"] in LOCALITY and _pick(rng, 0.4):
            t["box17_local_tax"], t["box18_locality"], t["box19_local_distribution"] = m(gross * 0.01), LOCALITY[per["addr_state"]], m(gross)
    return t, {"recipient": per, "payer": payer}


def _1098_truth(rng, layout, fake):
    t = blank(F1098)
    per, _ = _recipient(fake)
    lender = fake.org(LENDERS)
    t.update(lender_name=lender["name"], **addr_truth("lender", lender), lender_tin=lender["ein"],
             borrower_name=f"{per['first']} {per['last']}", **addr_truth("borrower", per), borrower_tin=per["ssn"],
             account_number=fake.account() if _pick(rng, 0.9) else None)
    principal = round(rng.uniform(80000, 780000), 2)
    t["box1_mortgage_interest"] = m(principal * rng.uniform(0.025, 0.07))
    t["box2_outstanding_principal"] = m(principal)
    t["box3_origination_date"] = f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(2008, 2025)}"
    if _pick(rng, 0.1):
        t["box4_refund_of_overpaid_interest"] = m(rng.uniform(20, 600))
    if _pick(rng, 0.3):
        t["box5_mortgage_insurance_premiums"] = m(rng.uniform(300, 2600))
    if _pick(rng, 0.12):
        t["box6_points_paid"] = m(rng.uniform(400, 7000))
    same = _pick(rng, 0.7)
    t["box7_same_address"] = same
    if not same:
        a = fake.address()
        t["box8_property_address"] = f"{a['street']}, {a['line2']}"
    if _pick(rng, 0.12):
        t["box9_number_of_properties"] = str(rng.randint(2, 3))
    if _pick(rng, 0.08):
        t["box10_other"] = f"REAL ESTATE TAX {rng.randint(1800, 9800)}.00"
    if _pick(rng, 0.2):
        t["box11_acquisition_date"] = f"{rng.randint(1, 12):02d}/{rng.randint(1, 28):02d}/{rng.randint(2022, 2026)}"
    return t, {"borrower": per, "lender": lender}


def _ssa_truth(rng, layout, fake):
    t = blank(SSA)
    per = fake.person()
    paid = round(rng.uniform(7000, 52000), 2)
    repaid = round(rng.uniform(100, 3000), 2) if _pick(rng, 0.12) else 0
    t.update(beneficiary_name=f"{per['first']} {per['last']}", **addr_truth("beneficiary", per), beneficiary_ssn=per["ssn"],
             box3_benefits_paid=m(paid), box4_benefits_repaid=m(repaid) if repaid else None, box5_net_benefits=m(paid - repaid),
             box6_voluntary_withholding=m(paid * rng.choice([0.07, 0.1, 0.12, 0.22])) if _pick(rng, 0.35) else None,
             claim_number=f"{rng.randint(100, 999)}-{rng.randint(10, 99)}-{rng.randint(1000, 9999)}A")
    t["beneficiary_ssn"] = per["ssn"]
    return t, {"person": per}


def _w2_sheet_truth(rng, layout, fake):
    n = rng.choice([2, 3, 4, 4, 4])
    items, metas = [], []
    company = rng.choice(PAYROLL_COMPANIES)
    emp = fake.org(EMPLOYERS)
    for _ in range(n):
        t, meta = _w2_truth(rng, "w2_2025", fake)
        t["employer_name"], t["employer_ein"] = emp["name"], emp["ein"]
        t.update(addr_truth("employer", emp))
        items.append(t), metas.append(meta)
    return {"w2s": items}, {"company": company, "metas": metas}


def _statement_truth(rng, layout, fake):
    per, r = _recipient(fake)
    t = {"broker_name": rng.choice(BROKERS), "account_number": f"{rng.choice('XYZ')}{rng.randint(10000000, 99999999)}",
         "recipient_name": r["recipient_name"], "recipient_tin": r["recipient_tin"], "tax_year": "2026", "form_1099_int": None, "form_1099_div": None}
    if _pick(rng, 0.9):
        i = blank(STATEMENT_INT)
        _int_body(rng, i, per["addr_state"])
        t["form_1099_int"] = i
    if t["form_1099_int"] is None or _pick(rng, 0.9):
        d = blank(STATEMENT_DIV)
        _div_body(rng, d, per["addr_state"])
        t["form_1099_div"] = d
    return t, {"recipient": per, "positions": [(rng.choice(FUNDS), round(rng.uniform(100, 900), 3)) for _ in range(rng.randint(8, 18))]}


GENERATORS = {"w2": _w2_truth, "1099int": _int_truth, "1099div": _div_truth, "1099nec": _nec_truth, "1099r": _r_truth, "1098": _1098_truth,
              "ssa1099": _ssa_truth, "w2_sheet": _w2_sheet_truth, "statement": _statement_truth}

# (form type, layout) pairs and their share of the generated set.
LAYOUTS = [("w2", "w2_2025", 12), ("w2", "w2_2026", 12), ("w2_sheet", "payroll_sheet", 10), ("1099int", "irs_1099int", 11), ("1099div", "irs_1099div", 11),
           ("1099nec", "nec_dec2026", 7), ("1099nec", "nec_apr2025", 7), ("1099r", "irs_1099r", 9), ("1098", "irs_1098", 9), ("ssa1099", "ssa1099_html", 6),
           ("statement", "brokerage_statement", 6)]


def make_truth(form_type: str, layout: str, rng: random.Random, cities=None, me: dict | None = None):
    """Return (ground-truth fields, render-only meta) for one fake document.

    `cities` restricts addresses to one state's cities; `me` pins the taxpayer so a household's documents agree."""
    return GENERATORS[form_type](rng, layout, Fake(rng, cities, me))


# Form types whose answer holds a list of items (key, item fields); the scorer checks items beyond the truth's count against blank boxes.
ARRAYS: dict[str, tuple[str, list]] = {"w2_sheet": ("w2s", W2)}


def register_form(form_type: str, title: str, schema, leaves, generator, fields=None, array=None):
    """Add a form type from a state pack: its schema builder, scored-leaf iterator and truth generator."""
    if array:
        ARRAYS[form_type] = array
    TITLES[form_type] = title
    SCHEMAS[form_type] = schema
    LEAVES[form_type] = leaves
    GENERATORS[form_type] = generator
    if fields is not None:
        FIELDS[form_type] = fields
    if form_type not in FORM_TYPES:
        FORM_TYPES.append(form_type)


def iter_leaves(form_type: str, truth: dict):
    """Yield (path, value, field) for every scored leaf of a ground-truth document."""
    if form_type in LEAVES:
        yield from LEAVES[form_type](truth)
        return
    if form_type == "w2_sheet":
        for i, item in enumerate(truth["w2s"]):
            for f in W2:
                yield f"w2s[{i}].{f.key}", item[f.key], f
    elif form_type == "statement":
        for f in STATEMENT:
            yield f.key, truth[f.key], f
        for sec, fields in (("form_1099_int", STATEMENT_INT), ("form_1099_div", STATEMENT_DIV)):
            for f in fields:
                yield f"{sec}.{f.key}", (truth[sec] or {}).get(f.key) if truth[sec] else None, f
    else:
        for f in FIELDS[form_type]:
            yield f.key, truth[f.key], f
