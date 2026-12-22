"""Persona files: one made-up New York household per TOML file, and the ground truth of every document it brings.

A persona file names the people, their address and residency, the answers to the intake questionnaire (`facts`), the payers
(`orgs`) and each source document (`docs`). Identity boxes (names, addresses, TINs) are filled from the people and payers, so
a household's documents always agree; amounts come from the file. A W-2 may give its payroll in `[docs.payroll]` and have its
boxes worked out the way a payroll system does. `[expected]` is the hand-written answer key the tests check rules and routing
against.
"""
from __future__ import annotations

import tomllib
from datetime import date
from pathlib import Path

from taibench import forms
from taibench.forms import BOOL, MONEY, m

from . import sources

ROOT = Path(__file__).resolve().parent.parent
PERSONAS = ROOT / "personas"
YEAR = 2026
SS_WAGE_BASE = 184_500  # 2026, from the 2026 W-2/W-3 instructions
ADDITIONAL_MEDICARE_WITHHOLDING_OVER = 200_000

DEFAULT_LAYOUT = {"w2": "w2_2026", "1099int": "irs_1099int", "1099div": "irs_1099div", "1099nec": "nec_dec2026", "1099r": "irs_1099r",
                  "1098": "irs_1098", "ssa1099": "ssa1099_html", "statement": "brokerage_statement", **sources.LAYOUT_OF}

# Which party fills each identity block: the payer org, or the person who owns the document.
ROLES = {"1099int": {"payer": "org", "recipient": "person"}, "1099div": {"payer": "org", "recipient": "person"},
         "1099nec": {"payer": "org", "recipient": "person"}, "1099r": {"payer": "org", "recipient": "person"},
         "1099b": {"payer": "org", "recipient": "person"}, "1099g": {"payer": "org", "recipient": "person"},
         "1099sa": {"payer": "org", "recipient": "person"}, "1099k": {"filer": "org", "payee": "person"},
         "1098": {"lender": "org", "borrower": "person"}, "1098t": {"filer": "org", "student": "person"},
         "1098e": {"lender": "org", "borrower": "person"}, "5498sa": {"trustee": "org", "participant": "person"},
         "1098vli": {"lender": "org", "payer": "person"}, "ssa1099": {"beneficiary": "person"}}
# Render meta keys the layouts read: (org key, person key).
META = {"1098": ("lender", "borrower"), "ssa1099": (None, "person"), "statement": (None, "recipient")}
SHEET_OWNER = {"rent_ledger": "owner_name", "mileage_log": "driver_name", "care_statement": "parent_name", "business_ledger": "owner_name",
               "farm_ledger": "owner_name"}
K_SEASON = [0.068, 0.07, 0.08, 0.083, 0.088, 0.09, 0.087, 0.088, 0.084, 0.088, 0.082, 0.092]


def load(path: Path) -> dict:
    p = tomllib.loads(Path(path).read_text())
    p["file"] = Path(path).name
    return p


def all_personas() -> list[dict]:
    return [load(f) for f in sorted(PERSONAS.glob("*.toml"))]


def key(p: dict) -> str:
    return f"{p['id']:02d}-{p['slug']}"


def people(p: dict) -> dict:
    """Every person in the household by the names documents use for their owner: taxpayer, spouse, dependent:0, ..."""
    out = {"taxpayer": p["taxpayer"]}
    if "spouse" in p:
        out["spouse"] = p["spouse"]
    for i, d in enumerate(p.get("dependents", [])):
        out[f"dependent:{i}"] = d
    return out


def age_at_year_end(person: dict) -> int:
    b = date.fromisoformat(person["dob"])
    return YEAR - b.year - ((12, 31) < (b.month, b.day))


def _addr(a: dict) -> dict:
    line2 = f"{a['city']}, {a['state']} {a['zip']}"
    return {"addr_street": a["street"], "addr_line2": line2, "addr_city": a["city"], "addr_state": a["state"], "addr_zip": a["zip"]}


def person_meta(p: dict, who: str) -> dict:
    """A household member in the bench's person shape, living at the household address (or their own, if given)."""
    per = people(p)[who]
    return {"first": per["first"], "middle": per.get("middle"), "last": per["last"], "ssn": per["ssn"], "name": f"{per['first']} {per['last']}",
            "phone": None, **_addr(per.get("address", p["address"]))}


def org_meta(o: dict) -> dict:
    return {"name": o["name"], "ein": o["ein"], "phone": o.get("phone"), "state_id": o.get("state_id"), **_addr(o)}


def one_line(party: dict) -> str:
    return f"{party['addr_street']}, {party['addr_line2']}"


def _value(f, v):
    if f.kind == BOOL:
        return bool(v)
    if f.kind == MONEY and isinstance(v, (int, float)):
        return m(v)
    return str(v)


def _apply(t: dict, fields, boxes: dict, where: str):
    by_key = {f.key: f for f in fields}
    for k, v in boxes.items():
        if k not in by_key:
            raise KeyError(f"{where}: {k} is not a field")
        t[k] = _value(by_key[k], v)


def _fill_identity(ft: str, t: dict, org: dict | None, per: dict):
    for prefix, side in ROLES.get(ft, {}).items():
        party = org if side == "org" else per
        tin = party.get("ein") or party.get("ssn")
        for suffix, val in (("name", party["name"]), ("tin", tin), ("ein", tin), ("ssn", tin), ("phone", party.get("phone"))):
            if f"{prefix}_{suffix}" in t and val:
                t[f"{prefix}_{suffix}"] = val
        t.update({k: v for k, v in forms.addr_truth(prefix, party).items() if k in t})


def _w2(p: dict, d: dict, emp: dict, per: dict) -> dict:
    """W-2 boxes from payroll, the way a payroll system fills them.

    Pre-tax 401(k)/403(b) and 414(h) deferrals leave box 1 but stay in boxes 3 and 5; section 125 premiums, HSA salary
    deferrals and dependent care deferrals leave all three. Reported tips are in boxes 1 and 5 and in box 7, not box 3."""
    pay = d.get("payroll", {})
    gross = pay["gross"]
    k401, h414 = pay.get("k401", 0), pay.get("h414", 0)
    pretax = pay.get("sec125", 0) + pay.get("hsa", 0) + pay.get("dcap", 0)
    tips = pay.get("tips", 0)
    box1 = gross - k401 - h414 - pretax
    box5 = gross - pretax
    box3 = min(box5 - tips, SS_WAGE_BASE)
    box7 = min(tips, SS_WAGE_BASE - box3)
    box6 = round(box5 * 0.0145, 2) + round(max(0, box5 - ADDITIONAL_MEDICARE_WITHHOLDING_OVER) * 0.009, 2)
    t = forms.blank(forms.W2)
    t.update(employee_ssn=per["ssn"], employer_ein=emp["ein"], employer_name=emp["name"], **forms.addr_truth("employer", emp),
             control_number=pay.get("control"), employee_first_name=per["first"] + (f" {per['middle']}" if per.get("middle") else ""),
             employee_last_name=per["last"], **forms.addr_truth("employee", per), box1_wages=m(box1), box2_federal_withheld=m(pay["fed"]),
             box3_ss_wages=m(box3), box4_ss_tax=m(round((box3 + box7) * 0.062, 2)), box5_medicare_wages=m(box5), box6_medicare_tax=m(box6))
    if box7:
        t["box7_ss_tips"] = m(box7)
    if pay.get("dcap"):
        t["box10_dependent_care"] = m(pay["dcap"])
    codes = []
    if k401:
        codes.append((pay.get("plan_code", "D"), k401))
    for code, amt in (("AA", pay.get("roth401", 0)), ("W", pay.get("hsa", 0) + pay.get("hsa_employer", 0)), ("DD", pay.get("health_cost", 0)),
                      ("TP", pay.get("tp", 0)), ("TT", pay.get("tt", 0))):
        if amt:
            codes.append((code, amt))
    codes += [tuple(c) for c in pay.get("codes", [])]
    if len(codes) > 4:
        raise ValueError(f"{d['id']}: more than four box 12 codes")
    for s, (code, amt) in zip("abcd", codes):
        t[f"box12{s}_code"], t[f"box12{s}_amount"] = code, m(amt)
    t["box13_retirement_plan"] = bool(k401 or h414 or pay.get("roth401") or pay.get("retirement_plan"))
    if pay.get("box14a") or h414:
        t["box14a_other"] = "\n".join(filter(None, [f"414H {m(h414)}" if h414 else None, pay.get("box14a")]))
    if pay.get("ttoc"):
        t["box14b_tipped_occupation_codes"] = pay["ttoc"]
    for i, st in enumerate(pay.get("states", [{"code": "NY"}] if "nys" in pay else []), 1):
        t[f"state{i}_code"], t[f"state{i}_employer_id"] = st["code"], st.get("id") or emp.get("state_id") or emp["ein"].replace("-", "")
        t[f"box16_state{i}_wages"] = m(st.get("wages", box1))
        tax = st.get("tax", pay.get("nys") if st["code"] == "NY" else None)
        if tax:
            t[f"box17_state{i}_tax"] = m(tax)
    if pay.get("locality"):
        t.update(box18_local1_wages=m(pay.get("local_wages", box1)), box19_local1_tax=m(pay["local"]), box20_locality1=pay["locality"])
    _apply(t, forms.W2, d.get("boxes", {}), d["id"])
    return t


def _1099k_months(t: dict):
    if any(t[f"box5{c}_{mo}"] for c, mo in zip("abcdefghijkl", sources.MONTHS)):
        return
    gross = float(t["box1a_gross_amount"].replace(",", ""))
    months = [round(gross * w / sum(K_SEASON), 2) for w in K_SEASON]
    months[-1] = round(gross - sum(months[:-1]), 2)
    for c, mo, amt in zip("abcdefghijkl", sources.MONTHS, months):
        t[f"box5{c}_{mo}"] = m(amt)


def _1095a(p: dict, d: dict, per: dict) -> dict:
    t = forms.blank(sources.A1095)
    mk = d["marketplace"]
    pe = people(p)
    t.update(box1_marketplace_id=mk["marketplace_id"], box2_policy_number=mk["policy"], box3_issuer=mk["issuer"], box4_recipient_name=per["name"],
             box5_recipient_ssn=per["ssn"], box6_recipient_dob=_mdy(pe[d.get("owner", "taxpayer")]["dob"]), box10_policy_start=mk["start"],
             box11_policy_end=mk["end"], box12_street=per["addr_street"], box13_city=per["addr_city"], box14_state=per["addr_state"],
             box15_country_zip=per["addr_zip"])
    for r, who in enumerate(mk["covered"], 1):
        c = pe[who]
        t.update({f"covered{r}_name": f"{c['first']} {c['last']}", f"covered{r}_ssn": c["ssn"], f"covered{r}_dob": _mdy(c["dob"]),
                  f"covered{r}_start": mk["start"], f"covered{r}_end": mk["end"]})
    totals = {"premium": 0.0, "slcsp": 0.0, "aptc": 0.0}
    for i, mo in enumerate(sources.MONTHS, 1):
        if i in mk.get("months", range(1, 13)):
            for part in totals:
                t[f"{mo}_{part}"] = m(mk[part])
                totals[part] += mk[part]
    for part, v in totals.items():
        t[f"total_{part}"] = m(v)
    return t


def _mdy(iso: str) -> str:
    y, mo, dd = iso.split("-")
    return f"{mo}/{dd}/{y}"


def _statement(p: dict, d: dict, org: dict, per: dict) -> tuple[dict, dict]:
    t = {"broker_name": org["name"], "account_number": d["account"], "recipient_name": per["name"], "recipient_tin": per["ssn"], "tax_year": str(YEAR),
         "form_1099_int": None, "form_1099_div": None}
    for sect, fields, k in (("int", forms.STATEMENT_INT, "form_1099_int"), ("div", forms.STATEMENT_DIV, "form_1099_div")):
        if sect in d:
            s = forms.blank(fields)
            _apply(s, fields, d[sect], f"{d['id']}.{sect}")
            t[k] = s
    return t, {"recipient": per, "positions": [tuple(x) for x in d.get("positions", [])]}


def documents(p: dict) -> list[dict]:
    """Every source document of the household: {id, form_type, layout, owner, use, truth, meta}."""
    sources.register()
    out = []
    for d in p.get("docs", []):
        ft, owner = d["type"], d.get("owner", "taxpayer")
        per = person_meta(p, owner)
        org = org_meta(p["orgs"][d["payer"]]) if "payer" in d else None
        meta: dict = {}
        if ft == "w2":
            t = _w2(p, d, org, per)
            meta = {"employee": per, "employer": org}
        elif ft == "statement":
            t, meta = _statement(p, d, org, per)
        elif ft == "1095a":
            t = _1095a(p, d, per)
        else:
            fields = forms.FIELDS[ft]
            t = forms.blank(fields)
            _fill_identity(ft, t, org, per)
            if ft in SHEET_OWNER:
                t[SHEET_OWNER[ft]] = per["name"]
                if ft == "care_statement":
                    t.update(provider_name=org["name"], provider_address=one_line(org), provider_tin=org["ein"])
                meta = {"form_type": ft, "prepared_by": per["name"] if ft != "care_statement" else org["name"]}
            _apply(t, fields, d.get("boxes", {}), d["id"])
            if ft == "1099k":
                _1099k_months(t)
            okey, pkey = META.get(ft, ("payer", "recipient"))
            if okey and org:
                meta[okey] = org
            if pkey:
                meta[pkey] = per
        out.append({"id": d["id"], "form_type": ft, "layout": d.get("layout", DEFAULT_LAYOUT[ft]), "owner": owner, "use": d.get("use", {}),
                    "truth": t, "meta": meta})
    return out


def num(v) -> float:
    """A truth amount ("1,234.56", None) as a number."""
    if v in (None, "", False):
        return 0.0
    return float(str(v).replace(",", "").replace("$", ""))
