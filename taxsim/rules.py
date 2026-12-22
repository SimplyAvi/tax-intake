"""Which forms a household must file, and why, decided from its documents and questionnaire answers.

Each rule names the form, whether it is required or depends on tax the routing does not compute (`conditional`), and
the trigger in the form's own instructions, cited in docs/forms-research.md. Thresholds are 2026 values.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from .household import NY_STANDARD_DEDUCTION, Household
from .persona import num

FILING_THRESHOLD = {"single": 16_100, "married_joint": 32_200, "married_separate": 5, "head_of_household": 24_150, "surviving_spouse": 32_200}
EIC_LIMIT = {0: (19_540, 26_820), 1: (51_593, 58_863), 2: (58_629, 65_899), 3: (62_974, 70_244)}  # (others, married filing jointly)
EIC_INVESTMENT_LIMIT = 12_200
AOTC_PHASEOUT_END = (90_000, 180_000)
SENIOR_BORN_BEFORE = date(1962, 1, 2)
SENIOR_ZERO_AT = (175_000, 350_000)  # $6,000 less 6% of MAGI over $75,000 ($150,000 joint) reaches zero here
CAR_LOAN_ZERO_AT = (150_000, 250_000)  # $200 less per $1,000 of MAGI over $100,000 ($200,000 joint)
ADDITIONAL_MEDICARE = {"married_joint": 250_000, "married_separate": 125_000}
NIIT = {"married_joint": 250_000, "married_separate": 125_000}
QBI_THRESHOLD = (201_750, 403_500)
FOREIGN_TAX_DIRECT = (300, 600)
DEPENDENT_CARE_LIMIT = (3_000, 6_000)
CTC, ACTC_RATE_FLOOR = 2_200, 0.12
UBT_FILING_GROSS = 95_000  # 2025 value; the 2026 NYC-202 is not yet posted
UBT_ALLOWANCE, UBT_EXEMPTION, UBT_RATE, UBT_FULL_CREDIT_AT = 10_000, 5_000, 0.04, 3_400
IT214_INCOME, IT214_RENT = 18_000, 450
NYC210_INCOME = 250_000
IT270_FAGI = {"married_joint": [37_765, 47_580, 55_992, 62_691, 70_218, 77_199, 94_340],
              "other": [32_339, 37_801, 47_746, 55_136, 61_518, 67_455, 76_543, 90_705]}
IT270_PARTIAL, IT270_INVESTMENT = 5_000, 10_000


@dataclass(frozen=True)
class Need:
    form: str
    required: bool
    reason: str


def _by(h: Household, pair):
    return pair[1] if h.mfj else pair[0]


def address_state(address: str) -> str | None:
    m = re.search(r",\s*([A-Z]{2})\s+\d{5}", address or "")
    return m.group(1) if m else None


def _eic(h: Household) -> tuple[bool, list[str]]:
    """Whether the earned income credit applies, and the qualifying children for Schedule EIC."""
    se = h.se_earnings()
    earned = h.total("w2", "box1_wages") + sum(se.values()) - h.half_se_tax()
    kids = [k for k, v in h.dependents() if v["relationship"] in ("son", "daughter", "child") and (h.age(k) < 19 or (v.get("student") and h.age(k) < 24))]
    limit = EIC_LIMIT[min(len(kids), 3)][1 if h.mfj else 0]
    investment = h.interest() + h.dividends() + max(0.0, h.capital_gains()) + max(0.0, h.rental_net())
    ok = (h.status != "married_separate" and earned > 0 and max(earned, h.agi()) < limit and investment <= EIC_INVESTMENT_LIMIT
          and (bool(kids) or 25 <= h.age("taxpayer") < 65))
    return ok, kids


def _fed(h: Household) -> list[Need]:
    out: list[Need] = []
    need = lambda form, reason, required=True: out.append(Need(form, required, reason))
    agi, se = h.agi(), h.se_earnings()
    businesses, farms, rentals = h.businesses(), h.farm_net(), h.rentals()
    gross = (h.total("w2", "box1_wages") + h.interest() + h.dividends() + max(0.0, h.capital_gains()) + h.retirement_taxable()
             + h.total("1099g", "box1_unemployment") + sum(h.business_gross(b) for b in businesses) + sum(farms.values())
             + sum(r.n("rents_received") for r, _ in rentals))
    gross += h.taxable_social_security(gross)
    # Chart A of the 1040 instructions: the standard deduction with its age add-ons, or $5 when filing separately.
    threshold = FILING_THRESHOLD[h.status] if h.status == "married_separate" else h.standard_deduction()
    withheld = h.total("w2", "box2_federal_withheld") + sum(h.total(t, "box4_federal_withheld") for t in ("1099r", "1099int", "1099div", "1099g", "1099nec"))
    aptc = any(d.n("total_aptc") for d in h.of("1095a"))
    if not (gross >= threshold or any(v >= 400 for v in se.values()) or aptc or withheld):
        return out
    need("1040", "gross income over the filing threshold" if gross >= threshold else "self-employment, advance premium credit or withholding to recover")

    sched_c = [b for b in businesses if h.business_gross(b)]
    unemployment = h.total("1099g", "box1_unemployment")
    hsa_own = num(h.facts.get("hsa_personal_contributions"))
    ledgers = [b.ledger for b in businesses if b.ledger]
    student_loan = h.of("1098e") and h.status != "married_separate"
    if sched_c or rentals or farms or unemployment or hsa_own or student_loan or any(L.n("sep_contribution") or L.n("health_insurance") for L in ledgers):
        need("Schedule 1", "business, rental, farm or unemployment income, or an adjustment to income")

    codes = [h.w2_codes(d) for d in h.of("w2")]
    tips = any(c.get("TP") for c in codes) or any(d.n("box1b_cash_tips") for d in h.of("1099nec")) or any(d.n("box1c_cash_tips") for d in h.of("1099k"))
    overtime = any(c.get("TT") for c in codes) or any(d.n("box1d_overtime_compensation") for d in h.of("1099nec"))
    car = any(d.truth.get("box6_original_use") and d.truth.get("box7_us_final_assembly") for d in h.of("1098vli")) and agi < _by(h, CAR_LOAN_ZERO_AT)
    senior = any(h.born(w) < SENIOR_BORN_BEFORE for w in h.filers) and agi < _by(h, SENIOR_ZERO_AT)
    if (tips or overtime) and h.status != "married_separate" or car or senior:
        need("Schedule 1-A", ", ".join(x for x, on in (("qualified tips", tips), ("qualified overtime", overtime), ("new-car loan interest", car),
                                                        ("the senior deduction", senior)) if on))

    medicare = h.total("w2", "box5_medicare_wages")
    m_threshold = ADDITIONAL_MEDICARE.get(h.status, 200_000)
    extra_medicare_withheld = h.total("w2", "box6_medicare_tax") > round(medicare * 0.0145, 2) + 1
    f8959 = medicare + sum(se.values()) > m_threshold or extra_medicare_withheld
    nii = h.interest() + h.dividends() + max(0.0, h.capital_gains()) + max(0.0, h.rental_net())
    f8960 = agi > NIIT.get(h.status, 200_000) and nii > 0
    if any(v >= 400 for v in se.values()) or f8959 or f8960:
        need("Schedule 2", "self-employment tax, additional Medicare tax or net investment income tax")

    foreign = sum(num(t.get("box7_foreign_tax_paid")) for _, t in h.dividend_docs()) + sum(num(t.get("box6_foreign_tax_paid")) for _, t in h.interest_docs())
    kids = h.ctc_children()
    care_paid = h.total("care_statement", "amount_paid")
    dcap = h.total("w2", "box10_dependent_care")
    qualifying_care = [k for k, v in h.dependents() if h.age(k) < 13 or v.get("incapable_of_self_care")]
    care_credit = care_paid and qualifying_care and min(care_paid, DEPENDENT_CARE_LIMIT[min(len(qualifying_care), 2) - 1]) - dcap > 0
    students = [d for d in h.of("1098t") if d.n("box1_payments") > d.n("box5_scholarships")]
    aotc = students and agi < _by(h, AOTC_PHASEOUT_END)
    if foreign or care_credit or aotc:
        need("Schedule 3", "foreign tax credit, dependent care credit or education credit")
    elif aptc:
        need("Schedule 3", "net premium tax credit, if the 8962 shows one", required=False)

    eic, eic_kids = _eic(h)
    ti = h.taxable_before_qbi() - 0.2 * max(0.0, sum(h.business_net(b) for b in businesses) + sum(farms.values()) - h.half_se_tax())
    actc_possible = bool(kids) and ti < CTC * len(kids) / ACTC_RATE_FLOOR
    if eic or aotc:
        need("Schedule 3-A", "earned income credit or refundable American opportunity credit")
    elif actc_possible:
        need("Schedule 3-A", "additional child tax credit, if the child credit is more than the tax", required=False)

    if h.itemized() > h.standard_deduction():
        need("Schedule A", "itemized deductions exceed the standard deduction")
    if h.interest() > 1_500 or h.dividends() > 1_500:
        need("Schedule B", "interest or ordinary dividends over $1,500")
    for b in sched_c:
        need("Schedule C" if b.owner == "taxpayer" else f"Schedule C ({b.owner})", "business receipts")
    sales = h.of("1099b")
    needs_8949 = [d for d in sales if d.n("box1g_wash_sale_disallowed") or d.truth.get("form_8949_box") not in ("A", "D") or not d.truth.get("box12_basis_reported")]
    if h.facts.get("rsu_basis_adjustment"):
        needs_8949 += [d for d in sales if num(d.truth.get("box1e_cost_basis")) == 0]
    if sales:
        need("Schedule D", "sales reported on 1099-B")
    if needs_8949:
        need("8949", "a sale whose reported basis needs an adjustment code")
    if rentals:
        need("Schedule E", "rental income")
    if farms:
        need("Schedule F", "farm income")
    if any(v >= 400 for v in se.values()):
        need("Schedule SE", "net earnings from self-employment of $400 or more")
    if eic and eic_kids:
        need("Schedule EIC", "earned income credit with a qualifying child")
    if kids or h.dependents():
        need("Schedule 8812", "child tax credit or credit for other dependents")
    if dcap or care_paid:
        need("2441", "dependent care benefits on a W-2 or care expenses paid")
    if aotc:
        need("8863", "qualified tuition on a 1098-T")
    if any(c.get("W") for c in codes) or h.of("1099sa", "5498sa") or hsa_own:
        need("8889", "health savings account contributions or distributions")
    if f8959:
        need("8959", "Medicare wages and self-employment income over the additional Medicare threshold")
    if f8960:
        need("8960", "net investment income with modified AGI over the threshold")
    if aptc or h.of("1095a"):
        need("8962", "marketplace coverage on a 1095-A")
    qbi = sum(h.business_net(b) for b in businesses) + sum(farms.values())
    if qbi > 0:
        need("8995" if h.taxable_before_qbi() <= _by(h, QBI_THRESHOLD) else "8995-A", "qualified business income")
    if h.facts.get("ira_nondeductible_contribution") or h.facts.get("ira_basis_prior"):
        need("8606", "nondeductible IRA contribution or IRA basis")
    if foreign > _by(h, FOREIGN_TAX_DIRECT):
        need("1116", "foreign tax over the direct-credit limit")
    if any(L.n("equipment_purchases") for L in ledgers):
        need("4562", "section 179 expensing of equipment bought this year")
    return out


def _ny(h: Household, fed: list[Need]) -> list[Need]:
    out: list[Need] = []
    need = lambda form, reason, required=True: out.append(Need(form, required, reason))
    forms = {n.form for n in fed}
    ny_withheld = sum(tax for d in h.of("w2") for code, _, tax in h.w2_states(d) if code == "NY") + h.total("1099g", "box12_state_tax")
    ny_withheld += sum(d.n("box14_state_tax") for d in h.of("1099r") if str(d.truth.get("box15_state_id") or "").startswith("NY"))
    fagi = h.agi()
    resident = h.full_year_ny
    ny_wages = sum(w for d in h.of("w2") for code, w, _ in h.w2_states(d) if code == "NY")
    if resident and ("1040" in forms or ny_withheld):
        need("IT-201", "full-year New York resident who files a federal return")
    elif not resident and (ny_wages or ny_withheld):
        need("IT-203", "New York source income as a nonresident or part-year resident")
    files = any(n.form in ("IT-201", "IT-203") for n in out)
    if files and h.of("w2"):
        need("IT-2", "a W-2 was received")
    if files and any(d.n("box14_state_tax") or d.n("box17_local_tax") for d in h.of("1099r")):
        need("IT-1099-R", "New York tax withheld from a 1099-R")
    if files and h.ny_itemized() > NY_STANDARD_DEDUCTION[h.status]:
        need("IT-196", "New York itemized deductions exceed the New York standard deduction")
    if files and resident and h.ctc_children():
        need("IT-213", "a child under 17 for the Empire State child credit")
    if files and "1040" in forms and _eic(h)[0]:
        need("IT-215", "federal earned income credit")
    qualifying_care = [k for k, v in h.dependents() if h.age(k) < 13 or v.get("incapable_of_self_care")]
    if files and resident and qualifying_care and h.total("care_statement", "amount_paid") > h.total("w2", "box10_dependent_care"):
        need("IT-216", "care expenses not paid from a dependent care account")
    if files and h.nyc_resident and h.dependents():
        table = IT270_FAGI["married_joint" if h.status in ("married_joint", "surviving_spouse") else "other"]
        limit = table[min(len(h.dependents()), len(table)) - 1] + IT270_PARTIAL
        if fagi <= limit and h.interest() + h.dividends() + max(0.0, h.capital_gains()) <= IT270_INVESTMENT:
            need("IT-270", "New York City resident with a dependent and income under the IT-270 threshold")
    if files and resident and any(d.n("box1_payments") for d in h.of("1098t")):
        need("IT-272", "college tuition paid for the filer or a dependent")
    nyc_business = [b for b in h.businesses() if h.facts.get("business_in_nyc") and h.business_gross(b) > UBT_FILING_GROSS]
    ubt_due = [b for b in nyc_business if UBT_RATE * (h.business_net(b) - min(UBT_ALLOWANCE, 0.2 * h.business_net(b)) - UBT_EXEMPTION) > UBT_FULL_CREDIT_AT]
    for _ in nyc_business[:1]:
        need("NYC-202", "a New York City business with gross income over $95,000")
    if files and h.nyc_resident and ubt_due:
        need("IT-219", "unincorporated business tax owed by a New York City resident")
    farms = [f for f in h.of("farm_ledger") if f.n("school_taxes_paid")]
    if files and farms:
        farm_gross = sum(f.n("sales_raised") + f.n("custom_hire_income") for f in farms) + h.total("1099g", "box7_agriculture_payments")
        if farm_gross >= (2 / 3) * max(0.0, farm_gross + h.total("w2", "box1_wages") - 30_000):
            need("IT-217", "an eligible farmer who paid school taxes on farmland")
    if files and ("IT-219" in {n.form for n in out} or "IT-217" in {n.form for n in out}):
        need("IT-201-ATT", "a credit that is claimed through the attachment")
    tips = any(h.w2_codes(d).get("TP") for d in h.of("w2")) or any(d.n("box1b_cash_tips") for d in h.of("1099nec"))
    if files and tips:
        need("IT-225", "the New York subtraction for qualified tips (S-145)")
    other_state_rent = [r for r, _ in h.rentals() if address_state(r.truth.get("property_address")) not in (None, "NY")]
    if files and resident and other_state_rent:
        need("IT-112-R", "income taxed by another state")
    days_out = num(h.facts.get("outside_ny_days"))
    if files and h.ny == "Nonresident" and ny_wages and days_out:
        need("IT-203-B", "wages earned both inside and outside New York")
    if files and h.nyc == "Part year":
        need("IT-360.1", "moved into or out of New York City during the year")
    rent_year = num(h.facts.get("rent_paid_year"))
    # IT-214 line 8 tests federal adjusted gross income alone, so untaxed Social Security does not count toward $18,000.
    if resident and rent_year and fagi <= IT214_INCOME and rent_year / max(1, num(h.facts.get("months_at_residence")) or 12) <= IT214_RENT:
        need("IT-214", "renter with federal adjusted gross income of $18,000 or less")
    if h.nyc_resident and not files and fagi <= NYC210_INCOME:
        need("NYC-210", "New York City resident who does not file IT-201")
    return out


def _other_states(h: Household) -> list[Need]:
    out: list[Need] = []
    home = h.p["address"]["state"]
    taxed_by_ny = any(code == "NY" for d in h.of("w2") for code, _, _ in h.w2_states(d))
    if home == "NJ" and taxed_by_ny:
        out += [Need("NJ-1040", True, "New Jersey resident"), Need("Schedule NJ-COJ", True, "credit for New York tax on the same wages")]
    if home == "CT":
        out.append(Need("CT-1040", True, "Connecticut resident"))
    if home != "NJ" and any(address_state(r.truth.get("property_address")) == "NJ" for r, _ in h.rentals()):
        out.append(Need("NJ-1040NR", True, "rental income from New Jersey property"))
    if h.p.get("residency", {}).get("prior_state") == "PA":
        out.append(Need("PA-40", True, "part-year Pennsylvania resident"))
    return out


def forms_needed(p: dict, docs: list[dict]) -> list[Need]:
    h = Household(p, docs)
    fed = _fed(h)
    return fed + _ny(h, fed) + _other_states(h)
