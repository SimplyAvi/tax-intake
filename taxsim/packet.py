"""Render each persona's packet: every source document as clean, phone and fax images with its truth, plus the intake
questionnaire page, under data/personas/ (gitignored, like the bench's own images).

    python -m taxsim.packet                # all 25
    python -m taxsim.packet --only 01 05   # some, by id
"""
from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from taibench import degrade, render_html, render_pdf

from . import persona as P

OUT = P.ROOT / "data" / "personas"
SEED = "taxsim-2026"
FILING_STATUS = {"single": "Single", "married_joint": "Married filing jointly", "married_separate": "Married filing separately",
                 "head_of_household": "Head of household", "surviving_spouse": "Qualifying surviving spouse"}
RESIDENCY = {"ny": "New York State residence in 2026", "nyc": "New York City residence in 2026", "yonkers": "Yonkers residence in 2026",
             "moved_into_ny": "Date you moved into New York State", "moved_into_nyc": "Date you moved into New York City",
             "prior_state": "State you lived in before moving", "other_state_income": "States other than New York that taxed your income"}
FACTS = {
    "rent_monthly": "Monthly rent for your home", "rent_paid_year": "Total rent you paid for 2026", "months_at_residence": "Months you lived at this address in 2026",
    "rent_scrie": "Your rent is frozen under the Senior Citizen Rent Increase Exemption", "charity_cash": "Cash gifts to charity",
    "federal_estimated_payments": "Federal estimated tax paid for 2026", "ny_estimated_payments": "New York estimated tax paid for 2026",
    "nys_529_contributions": "Contributions to New York 529 accounts you own", "hsa_coverage": "Your high-deductible health plan coverage",
    "hsa_personal_contributions": "HSA contributions you made yourself (not through payroll)",
    "hsa_qualified_medical": "HSA withdrawals spent on qualified medical expenses", "ira_nondeductible_contribution": "Nondeductible traditional IRA contribution for 2026",
    "ira_basis_prior": "Basis in traditional IRAs from earlier years", "ira_value_year_end": "Value of all traditional IRAs on December 31, 2026",
    "roth_conversion": "You converted a traditional IRA to a Roth IRA", "rsu_basis_adjustment": "Value at vesting of the stock-plan shares you sold",
    "total_workdays": "Days you worked in 2026", "ny_office_days": "Days worked at your employer's New York office",
    "home_days": "Days worked from home for your own convenience", "outside_ny_days": "Days worked outside New York at your employer's direction",
    "business_in_nyc": "Your business is carried on in New York City", "ag_coop_patron": "You sell to an agricultural cooperative as a patron",
    "milk_buyer": "Who buys your milk", "mfs_spouse_name": "Spouse's name (filing separately)", "mfs_spouse_ssn": "Spouse's SSN (filing separately)",
    "rental_share_percent": "Share of the house that is rented out (percent of floor area)", "no_federal_return": "You are not required to file a federal return",
    "health_coverage": "Health coverage in 2026", "child_health_plus": "Children covered by Child Health Plus",
    "foreign_tax_holding_period_met": "You held the funds that paid foreign tax for the required time",
    "online_sales_orders": "Orders you sold through online marketplaces", "no_1099k_received": "No Form 1099-K arrived for your online sales",
    "business_is_sstb": "Your side business is a health, law or other professional service", "farm_assets_placed_in_service_2026": "You bought or placed new farm equipment or buildings in service in 2026",
}


def questionnaire_html(p: dict) -> str:
    esc = render_html.esc
    tp = p["taxpayer"]
    rows = lambda pairs: "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in pairs if v not in (None, ""))
    who = [(f"{w.title()}", f"{x['first']} {x.get('middle') or ''} {x['last']}".replace("  ", " ")) for w, x in (("taxpayer", tp), ("spouse", p.get("spouse"))) if x]
    about = rows(who + [("Date of birth", tp["dob"]), ("SSN", tp["ssn"]), ("Occupation", tp.get("occupation"))]
                 + ([("Spouse's date of birth", p["spouse"]["dob"]), ("Spouse's SSN", p["spouse"]["ssn"]), ("Spouse's occupation", p["spouse"].get("occupation"))]
                    if "spouse" in p else [])
                 + [("Filing status you expect", FILING_STATUS[p["filing_status"]])])
    a = p["address"]
    home = rows([("Home address", f"{a['street']}, {a['city']}, {a['state']} {a['zip']}"), ("County", a.get("county")), ("School district", a.get("school_district"))]
                + [(RESIDENCY.get(k, k), v if not isinstance(v, list) else ", ".join(v)) for k, v in p.get("residency", {}).items()])
    deps = "".join(f"<tr><td>{esc(d['first'])} {esc(d['last'])}</td><td>{esc(d['relationship'])}</td><td>{esc(d['dob'])}</td><td>{esc(d['ssn'])}</td>"
                   f"<td>{esc(d.get('months_lived_with', 12))}</td><td>{'Yes' if d.get('student') else ''}</td><td>{'Yes' if d.get('incapable_of_self_care') else ''}</td></tr>"
                   for d in p.get("dependents", []))
    deps = (f"<table class=d><tr><th>Name</th><th>Relationship</th><th>Born</th><th>SSN</th><th>Months with you</th><th>Student</th><th>Needs care</th></tr>{deps}</table>"
            if deps else "<p>No dependents.</p>")
    fmt = lambda v: "Yes" if v is True else "No" if v is False else (f"${v:,.2f}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else v)
    facts = rows([(FACTS.get(k, k.replace("_", " ").capitalize()), fmt(v)) for k, v in p.get("facts", {}).items()])
    css = """body{font-family:Arial,Helvetica,sans-serif;font-size:10.5pt} h1{font-size:16pt;margin:0 0 2px;color:#1b3a5c} h2{font-size:12pt;color:#1b3a5c;border-bottom:1px solid #1b3a5c;margin:14px 0 4px}
    table{width:100%;border-collapse:collapse} th{text-align:left;font-weight:normal;color:#444;width:52%;padding:3px 4px;border-bottom:1px solid #ddd} td{padding:3px 4px;border-bottom:1px solid #ddd}
    table.d th{width:auto;font-size:9pt} .sub{color:#555}"""
    body = (f"<h1>2026 tax intake questionnaire</h1><div class=sub>Filled in by {esc(tp['first'])} {esc(tp['last'])} for the tax preparer</div>"
            f"<h2>About you</h2><table>{about}</table><h2>Where you lived</h2><table>{home}</table><h2>Dependents</h2>{deps}"
            f"<h2>Other answers</h2><table>{facts}</table>")
    return render_html._page(body, css)


def _pages(doc: dict, rng: random.Random):
    layout = doc["layout"]
    if layout in render_pdf.BLANKS:
        return render_pdf.rasterize(render_pdf.fill(layout, doc["truth"], doc["meta"]), layout)
    return render_pdf.rasterize(render_html.RENDERERS[layout](doc["truth"], doc["meta"], rng)[0], None)


def _write(d: Path, name: str, pages, seed: str, qualities) -> dict:
    images = {}
    for q in qualities:
        qrng = random.Random(f"{seed}/{q}")
        images[q] = []
        for n, page in enumerate(pages, 1):
            data, ext = degrade.encode(q, degrade.apply(q, page, qrng, n, len(pages)), qrng)
            (d / f"{q}-p{n}.{ext}").write_bytes(data)
            images[q].append(f"{name}/{q}-p{n}.{ext}")
    return images


def build(p: dict, out: Path = OUT, qualities=degrade.QUALITIES) -> dict:
    pkey = P.key(p)
    root = out / pkey
    entries = []
    for doc in P.documents(p):
        seed = f"{SEED}/{pkey}/{doc['id']}"
        d = root / doc["id"]
        d.mkdir(parents=True, exist_ok=True)
        images = _write(d, f"{pkey}/{doc['id']}", _pages(doc, random.Random(seed)), seed, qualities)
        (d / "truth.json").write_text(json.dumps({"doc_id": doc["id"], "form_type": doc["form_type"], "layout": doc["layout"], "fields": doc["truth"]}, indent=1))
        entries.append({"id": doc["id"], "form_type": doc["form_type"], "layout": doc["layout"], "owner": doc["owner"],
                        "truth": f"{pkey}/{doc['id']}/truth.json", "images": images})
    q = root / "questionnaire"
    q.mkdir(parents=True, exist_ok=True)
    qimages = _write(q, f"{pkey}/questionnaire", render_pdf.rasterize(render_html.to_pdf(questionnaire_html(p)), None), f"{SEED}/{pkey}/questionnaire", ("clean",))
    packet = {"persona": pkey, "name": p["name"], "summary": p["summary"], "documents": entries, "questionnaire": qimages}
    (root / "packet.json").write_text(json.dumps(packet, indent=1))
    return packet


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--only", nargs="*", help="persona ids to build, such as 01 05")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args(argv)
    for p in P.all_personas():
        if args.only and f"{p['id']:02d}" not in args.only:
            continue
        pk = build(p, Path(args.out))
        print(f"{pk['persona']}: {len(pk['documents'])} documents")


if __name__ == "__main__":
    main()
