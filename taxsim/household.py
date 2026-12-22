"""A household as the preparer sees it: the persona's people and answers plus what was read off each document.

Everything here reads document values (`truth`, or a reader's output in the same shape). The estimates at the bottom
(business net, AGI, itemized deductions) exist only to decide which forms and computed lines a return needs; they are
rough on purpose, no routed value comes from them, and each persona sits far from the thresholds they are compared with.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from .persona import YEAR, num, people

# 2026 figures; docs/forms-research.md cites each one.
STANDARD_DEDUCTION = {"single": 16_100, "married_joint": 32_200, "married_separate": 16_100, "head_of_household": 24_150, "surviving_spouse": 32_200}
AGE_65_ADDON = {"single": 2_050, "head_of_household": 2_050, "married_joint": 1_650, "married_separate": 1_650, "surviving_spouse": 1_650}
NY_STANDARD_DEDUCTION = {"single": 8_000, "married_joint": 16_050, "married_separate": 8_000, "head_of_household": 11_200, "surviving_spouse": 16_050}
SALT_CAP, SALT_FLOOR, SALT_PHASEDOWN_FROM = 40_400, 10_000, 505_000
MILEAGE = (0.725, 0.76)  # business cents per mile, Jan 1 to Jun 30 and Jul 1 to Dec 31
SIMPLIFIED_HOME_OFFICE = (5, 300)  # dollars per square foot, square foot cap
SS_WAGE_BASE = 184_500
LEDGER_EXPENSES = ("advertising", "commissions_fees", "contract_labor", "insurance", "legal_professional", "office_expense", "equipment_rent",
                   "other_rent", "repairs", "supplies", "taxes_licenses", "travel", "utilities", "software_subscriptions", "phone_internet",
                   "equipment_purchases")
FARM_EXPENSES = ("chemicals", "feed", "fertilizers", "freight", "fuel", "insurance", "labor_hired", "repairs", "seeds", "supplies", "taxes",
                 "utilities", "veterinary", "depreciation")
RENT_EXPENSES = ("advertising", "cleaning_maintenance", "insurance", "legal_professional", "management_fees", "repairs", "supplies", "taxes",
                 "utilities", "hoa_fees", "depreciation")


@dataclass
class Doc:
    id: str
    form_type: str
    owner: str
    use: dict
    truth: dict

    def n(self, key: str) -> float:
        return num(self.truth.get(key))


@dataclass
class Business:
    owner: str
    docs: list = field(default_factory=list)
    ledger: Doc | None = None
    mileage: Doc | None = None


class Household:
    def __init__(self, p: dict, docs: list[dict]):
        self.p = p
        self.status = p["filing_status"]
        self.mfj = self.status == "married_joint"
        self.facts = p.get("facts", {})
        res = p.get("residency", {})
        self.ny, self.nyc, self.yonkers = res.get("ny", "Full year"), res.get("nyc", "None"), res.get("yonkers", "None")
        self.people = people(p)
        self.filers = ["taxpayer", "spouse"] if self.mfj else ["taxpayer"]
        self.docs = [Doc(d["id"], d["form_type"], d.get("owner", "taxpayer"), d.get("use", {}), d["truth"]) for d in docs]

    # Which documents belong on this return. A dependent's own statements (their Social Security, their W-2) belong on
    # their own return, if any; only a dependent's 1098-T is the parents' to claim.
    def on_return(self, d: Doc) -> bool:
        return d.owner in self.filers or (d.owner.startswith("dependent:") and d.form_type == "1098t")

    def of(self, *types: str) -> list[Doc]:
        return [d for d in self.docs if d.form_type in types and self.on_return(d)]

    def total(self, types, key) -> float:
        return sum(d.n(key) for d in self.of(*([types] if isinstance(types, str) else types)))

    def age(self, who: str) -> int:
        b = date.fromisoformat(self.people[who]["dob"])
        return YEAR - b.year - ((12, 31) < (b.month, b.day))

    def born(self, who: str) -> date:
        return date.fromisoformat(self.people[who]["dob"])

    @property
    def full_year_ny(self) -> bool:
        return self.ny == "Full year"

    @property
    def nyc_resident(self) -> bool:
        return self.nyc in ("Full year", "Part year")

    def dependents(self) -> list[tuple[str, dict]]:
        return [(k, v) for k, v in self.people.items() if k.startswith("dependent:")]

    def ctc_children(self) -> list[str]:
        return [k for k, v in self.dependents() if v["relationship"] in ("son", "daughter", "child") and self.age(k) < 17 and v.get("months_lived_with", 12) > 6]

    # --- reading boxes ---
    @staticmethod
    def w2_codes(d: Doc) -> dict[str, float]:
        out: dict[str, float] = {}
        for s in "abcd":
            code = d.truth.get(f"box12{s}_code")
            if code:
                out[code] = out.get(code, 0) + num(d.truth.get(f"box12{s}_amount"))
        return out

    @staticmethod
    def w2_414h(d: Doc) -> float:
        m = re.search(r"414H\s+([\d,]+\.\d\d)", d.truth.get("box14a_other") or "")
        return num(m.group(1)) if m else 0.0

    @staticmethod
    def w2_states(d: Doc) -> list[tuple[str, float, float]]:
        return [(d.truth.get(f"state{i}_code"), d.n(f"box16_state{i}_wages"), d.n(f"box17_state{i}_tax")) for i in (1, 2) if d.truth.get(f"state{i}_code")]

    @staticmethod
    def w2_locality(d: Doc) -> tuple[str, float]:
        return (d.truth.get("box20_locality1") or "").upper(), d.n("box19_local1_tax")

    @staticmethod
    def real_estate_tax(d: Doc) -> float:
        m = re.search(r"REAL ESTATE TAX\s+([\d,]+\.\d\d)", d.truth.get("box10_other") or "")
        return num(m.group(1)) if m else 0.0

    @staticmethod
    def rental_share(d: Doc) -> float:
        kind = d.use.get("kind", "personal")
        return {"personal": 0.0, "rental": 1.0}.get(kind, d.use.get("rental_share", 0) / 100)

    def interest_docs(self) -> list[tuple[Doc, dict]]:
        """Every 1099-INT, plus the 1099-INT part of a composite brokerage statement, as (document, boxes)."""
        out = [(d, d.truth) for d in self.of("1099int")]
        out += [(d, d.truth["form_1099_int"]) for d in self.of("statement") if d.truth.get("form_1099_int")]
        return out

    def dividend_docs(self) -> list[tuple[Doc, dict]]:
        out = [(d, d.truth) for d in self.of("1099div")]
        out += [(d, d.truth["form_1099_div"]) for d in self.of("statement") if d.truth.get("form_1099_div")]
        return out

    def payer(self, d: Doc) -> str:
        t = d.truth
        return t.get("payer_name") or t.get("broker_name") or t.get("filer_name") or t.get("lender_name") or ""

    # --- businesses, farms and rentals ---
    def businesses(self) -> list[Business]:
        out: dict[str, Business] = {}
        for d in self.of("1099nec", "1099k", "business_ledger"):
            b = out.setdefault(d.owner, Business(d.owner))
            if d.form_type == "business_ledger":
                b.ledger = d
            else:
                b.docs.append(d)
        for d in self.of("mileage_log"):
            if d.owner in out:
                out[d.owner].mileage = d
        return list(out.values())

    def rentals(self) -> list[tuple[Doc, list[Doc]]]:
        """Each rent ledger with the 1098s whose interest is partly or wholly for rented space."""
        ledgers = self.of("rent_ledger")
        loans = [d for d in self.of("1098") if self.rental_share(d)]
        if loans and len(ledgers) != 1:
            raise ValueError("rental 1098s need exactly one rent ledger to attach to")
        return [(r, loans) for r in ledgers]

    # --- estimates used only to choose forms ---
    def business_gross(self, b: Business) -> float:
        receipts = sum(d.n("box1_nonemployee_compensation") + d.n("box1a_gross_amount") for d in b.docs)
        return receipts + (b.ledger.n("receipts_not_on_1099") if b.ledger else 0)

    def business_net(self, b: Business) -> float:
        L = b.ledger
        net = self.business_gross(b)
        if L:
            net -= L.n("returns_allowances") + L.n("inventory_begin") + L.n("purchases") - L.n("inventory_end")
            net -= sum(L.n(k) for k in LEDGER_EXPENSES) + 0.5 * L.n("meals")
            sqft = num(L.truth.get("office_sqft"))
            net -= min(sqft, SIMPLIFIED_HOME_OFFICE[1]) * SIMPLIFIED_HOME_OFFICE[0]
        if b.mileage:
            M = b.mileage
            net -= num(M.truth.get("business_miles_jan_jun")) * MILEAGE[0] + num(M.truth.get("business_miles_jul_dec")) * MILEAGE[1] + M.n("parking_tolls")
        return net

    def farm_net(self) -> dict[str, float]:
        out = {}
        for f in self.of("farm_ledger"):
            gross = f.n("sales_raised") + f.n("custom_hire_income") + sum(g.n("box7_agriculture_payments") for g in self.of("1099g") if g.owner == f.owner)
            out[f.owner] = gross - sum(f.n(k) for k in FARM_EXPENSES)
        return out

    def rental_net(self) -> float:
        total = 0.0
        for r, loans in self.rentals():
            total += r.n("rents_received") - sum(r.n(k) for k in RENT_EXPENSES)
            total -= sum((d.n("box1_mortgage_interest") + self.real_estate_tax(d)) * self.rental_share(d) for d in loans)
        return total

    def se_earnings(self) -> dict[str, float]:
        out: dict[str, float] = {}
        for b in self.businesses():
            out[b.owner] = out.get(b.owner, 0) + self.business_net(b)
        for who, net in self.farm_net().items():
            out[who] = out.get(who, 0) + net
        return {k: v * 0.9235 for k, v in out.items()}

    def half_se_tax(self) -> float:
        total = 0.0
        for who, se in self.se_earnings().items():
            if se < 400:
                continue
            ss_wages = sum(min(d.n("box3_ss_wages"), SS_WAGE_BASE) for d in self.of("w2") if d.owner == who)
            total += 0.5 * (0.124 * max(0, min(se, SS_WAGE_BASE - ss_wages)) + 0.029 * se)
        return total

    def interest(self) -> float:
        return sum(num(t.get("box1_interest_income")) + num(t.get("box3_us_savings_bond_interest")) for _, t in self.interest_docs())

    def dividends(self) -> float:
        return sum(num(t.get("box1a_ordinary_dividends")) for _, t in self.dividend_docs())

    def capital_gains(self) -> float:
        sales = sum(d.n("box1d_proceeds") - d.n("box1e_cost_basis") + d.n("box1g_wash_sale_disallowed") for d in self.of("1099b"))
        sales -= num(self.facts.get("rsu_basis_adjustment"))
        return sales + sum(num(t.get("box2a_capital_gain")) for _, t in self.dividend_docs())

    def retirement_taxable(self) -> float:
        total = sum(d.n("box2a_taxable_amount") or d.n("box1_gross_distribution") for d in self.of("1099r"))
        return total - num(self.facts.get("ira_nondeductible_contribution")) - num(self.facts.get("ira_basis_prior"))

    def social_security(self) -> float:
        return sum(d.n("box5_net_benefits") for d in self.of("ssa1099"))

    def taxable_social_security(self, other_income: float) -> float:
        ss = self.social_security()
        if not ss:
            return 0.0
        base, second = (32_000, 44_000) if self.mfj else (25_000, 34_000)
        provisional = other_income + ss / 2
        if provisional <= base:
            return 0.0
        if provisional <= second:
            return min(ss / 2, (provisional - base) / 2)
        return min(0.85 * ss, 0.85 * (provisional - second) + min((second - base) / 2, ss / 2))

    def adjustments(self) -> float:
        hsa = num(self.facts.get("hsa_personal_contributions"))
        ledgers = [b.ledger for b in self.businesses() if b.ledger]
        sep = sum(L.n("sep_contribution") for L in ledgers)
        health = sum(L.n("health_insurance") for L in ledgers)
        return self.half_se_tax() + hsa + sep + health

    def agi(self) -> float:
        other = (self.total("w2", "box1_wages") + self.interest() + self.dividends() + self.capital_gains() + self.retirement_taxable()
                 + self.total("1099g", "box1_unemployment") + sum(self.business_net(b) for b in self.businesses()) + sum(self.farm_net().values())
                 + self.rental_net())
        return other + self.taxable_social_security(other) - self.adjustments()

    def standard_deduction(self) -> float:
        older = sum(1 for w in self.filers if self.age(w) >= 65)
        return STANDARD_DEDUCTION[self.status] + older * AGE_65_ADDON[self.status]

    def personal_mortgage(self) -> tuple[float, float]:
        """(home mortgage interest, home real estate tax) after taking out any rented share."""
        loans = self.of("1098")
        return (sum(d.n("box1_mortgage_interest") * (1 - self.rental_share(d)) for d in loans),
                sum(self.real_estate_tax(d) * (1 - self.rental_share(d)) for d in loans))

    def state_local_income_tax(self) -> float:
        w2 = sum(sum(tax for _, _, tax in self.w2_states(d)) + self.w2_locality(d)[1] for d in self.of("w2"))
        return w2 + num(self.facts.get("ny_estimated_payments")) + self.total("1099r", "box14_state_tax") + self.total("1099g", "box12_state_tax")

    def itemized(self) -> float:
        interest, re_tax = self.personal_mortgage()
        salt = self.state_local_income_tax() + re_tax
        cap, floor = (SALT_CAP, SALT_FLOOR) if self.status != "married_separate" else (SALT_CAP / 2, SALT_FLOOR / 2)
        cap = max(floor, cap - 0.3 * max(0, self.agi() - SALT_PHASEDOWN_FROM))
        return min(salt, cap) + interest + num(self.facts.get("charity_cash"))

    def ny_itemized(self) -> float:
        interest, re_tax = self.personal_mortgage()
        return re_tax + interest + num(self.facts.get("charity_cash"))

    def taxable_before_qbi(self) -> float:
        return self.agi() - max(self.standard_deduction(), self.itemized())
