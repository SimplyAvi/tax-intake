"""Fill blank IRS PDFs (pypdf) and render them (pdfium). Neither library is AGPL, so this path can ship in the app."""
from __future__ import annotations

import hashlib
import io
import json
import re
import urllib.request
from pathlib import Path

import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from pypdf.generic import NameObject, TextStringObject

ASSETS = Path(__file__).resolve().parent.parent / "assets" / "irs"
IRS = "https://www.irs.gov/pub/"
# layout -> (blank PDF URL, zero-based pages to fill, share of each page's height to keep); Copy B is the recipient's copy.
BLANKS = {
    "w2_2025": (IRS + "irs-prior/fw2--2025.pdf", [3], 0.5),
    "w2_2026": (IRS + "irs-prior/fw2--2026.pdf", [3], 0.5),
    "irs_1099int": (IRS + "irs-pdf/f1099int.pdf", [3], 0.5),
    "irs_1099div": (IRS + "irs-pdf/f1099div.pdf", [3], 0.5),
    "nec_dec2026": (IRS + "irs-pdf/f1099nec.pdf", [3], 0.5),
    "nec_apr2025": (IRS + "irs-prior/f1099nec--2025.pdf", [3], 0.5),
    "irs_1099r": (IRS + "irs-pdf/f1099r.pdf", [3], 0.5),
    "irs_1098": (IRS + "irs-pdf/f1098.pdf", [2], 0.5),
}


# Layouts whose Copy B has a "for calendar year" box; 1099-R and W-2 print the year already.
YEAR_WIDGET = {"irs_1099int": "CalendarYear2_1", "irs_1099div": "f2_1", "nec_dec2026": "f2_1", "nec_apr2025": "f2_1", "irs_1098": "f2_1"}


BLANK_HASHES = json.loads((Path(__file__).parent / "blanks.json").read_text())


def blank_path(layout: str) -> Path:
    """Download the blank form once and check it against the pinned SHA-256; the IRS refuses clients without a browser-like user agent.

    The IRS and the state point their "current" URLs at a new year without notice (fw2.pdf turned into the 2027 W-2 during this build)."""
    url = BLANKS[layout][0]
    dest = ASSETS / url.split("//", 1)[1].replace("/", "_")
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        dest.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    if got != BLANK_HASHES.get(url):
        dest.unlink()
        raise RuntimeError(f"{url} is not the pinned blank (sha256 {got}); the issuer may have published a new revision, so review it and update taibench/blanks.json")
    return dest


def _block(name, street, line2, extra=None):
    return "\n".join(x for x in (name, street, line2, extra) if x)


def _org_block(o):
    return _block(o["name"], o["addr_street"], o["addr_line2"])


def _put(d, widget, value):
    if value not in (None, "", False):
        d[widget] = str(value)


def _map(d, t, pairs):
    for key, widget in pairs.items():
        _put(d, widget, t.get(key))


def _w2_values(t, meta, layout):
    d, checks = {}, set()
    emp, per = meta["employer"], meta["employee"]
    d["f2_03"] = _org_block(emp)
    d["f2_08"] = _block(None, per["addr_street"], per["addr_line2"])
    _map(d, t, {"employee_ssn": "f2_01", "employer_ein": "f2_02", "control_number": "f2_04", "employee_first_name": "f2_05", "employee_last_name": "f2_06",
                "box1_wages": "f2_09", "box2_federal_withheld": "f2_10", "box3_ss_wages": "f2_11", "box4_ss_tax": "f2_12", "box5_medicare_wages": "f2_13",
                "box6_medicare_tax": "f2_14", "box7_ss_tips": "f2_15", "box8_allocated_tips": "f2_16", "box10_dependent_care": "f2_18",
                "box11_nonqualified_plans": "f2_19"})
    for i, s in enumerate("abcd"):
        _put(d, f"f2_{20 + 2 * i}", t.get(f"box12{s}_code"))
        _put(d, f"f2_{21 + 2 * i}", t.get(f"box12{s}_amount"))
    _put(d, "f2_28", t.get("box14a_other"))
    if layout == "w2_2026":
        codes = [c.strip() for c in (t.get("box14b_tipped_occupation_codes") or "").split(",") if c.strip()]
        for w, c in zip(("f2_29", "f2_30"), codes):
            d[w] = c
        rows = {1: dict(code="f2_31", id="f2_32", w16="f2_35", t17="f2_37", w18="f2_39", t19="f2_41", loc="f2_43"),
                2: dict(code="f2_33", id="f2_34", w16="f2_36", t17="f2_38", w18="f2_40", t19="f2_42", loc="f2_44")}
        cb = {"statutory": "c2_2", "retirement": "c2_3", "sick": "c2_4"}
    else:
        rows = {1: dict(code="f2_29", id="f2_30", w16="f2_33", t17="f2_35", w18="f2_37", t19="f2_39", loc="f2_41"),
                2: dict(code="f2_31", id="f2_32", w16="f2_34", t17="f2_36", w18="f2_38", t19="f2_40", loc="f2_42")}
        cb = {"statutory": "c2_2", "retirement": "c2_3", "sick": "c2_4"}
    for i, r in rows.items():
        _put(d, r["code"], t.get(f"state{i}_code")), _put(d, r["id"], t.get(f"state{i}_employer_id"))
        _put(d, r["w16"], t.get(f"box16_state{i}_wages")), _put(d, r["t17"], t.get(f"box17_state{i}_tax"))
        _put(d, r["w18"], t.get(f"box18_local{i}_wages")), _put(d, r["t19"], t.get(f"box19_local{i}_tax"))
        _put(d, r["loc"], t.get(f"box20_locality{i}"))
    for key, name in (("box13_statutory_employee", "statutory"), ("box13_retirement_plan", "retirement"), ("box13_third_party_sick_pay", "sick")):
        if t.get(key):
            checks.add(cb[name])
    return d, checks


def _int_values(t, meta, layout):
    d, checks = {}, set()
    d["f2_1"] = _org_block(meta["payer"])
    r = meta["recipient"]
    d["f2_5"], d["f2_6"] = r["addr_street"], r["addr_line2"]
    _map(d, t, {"payer_tin": "f2_2", "recipient_tin": "f2_3", "recipient_name": "f2_4", "account_number": "f2_7", "box1_interest_income": "f2_9",
                "box2_early_withdrawal_penalty": "f2_10", "box3_us_savings_bond_interest": "f2_11", "box4_federal_withheld": "f2_12",
                "box5_investment_expenses": "f2_13", "box6_foreign_tax_paid": "f2_14", "box7_foreign_country": "f2_15", "box8_tax_exempt_interest": "f2_16",
                "box9_private_activity_bond_interest": "f2_17", "box10_market_discount": "f2_18", "box11_bond_premium": "f2_19",
                "box12_bond_premium_treasury": "f2_20", "box13_bond_premium_tax_exempt": "f2_21", "box14_cusip": "f2_22", "box15_state": "f2_23",
                "box16_state_id": "f2_25", "box17_state_tax": "f2_27"})
    return d, checks


def _div_values(t, meta, layout):
    d, checks = {}, set()
    d["f2_2"] = _org_block(meta["payer"])
    r = meta["recipient"]
    d["f2_6"], d["f2_7"] = r["addr_street"], r["addr_line2"]
    _map(d, t, {"payer_tin": "f2_3", "recipient_tin": "f2_4", "recipient_name": "f2_5", "account_number": "f2_8", "box1a_ordinary_dividends": "f2_9",
                "box1b_qualified_dividends": "f2_10", "box2a_capital_gain": "f2_11", "box2b_unrecaptured_1250": "f2_12", "box2c_section_1202": "f2_13",
                "box2d_collectibles_gain": "f2_14", "box2e_section_897_ordinary": "f2_15", "box2f_section_897_capital_gain": "f2_16",
                "box3_nondividend_distributions": "f2_17", "box4_federal_withheld": "f2_18", "box5_section_199a": "f2_19", "box6_investment_expenses": "f2_20",
                "box7_foreign_tax_paid": "f2_21", "box8_foreign_country": "f2_22", "box9_cash_liquidation": "f2_23", "box10_noncash_liquidation": "f2_24",
                "box12_exempt_interest_dividends": "f2_25", "box13_private_activity_bond_dividends": "f2_26", "box14_state": "f2_27",
                "box15_state_id": "f2_29", "box16_state_tax": "f2_31"})
    return d, checks


def _nec_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    if layout == "nec_dec2026":
        d.update({"f2_2": p["name"], "f2_3": p["addr_street"], "f2_5": p["addr_city"], "f2_7": p["addr_state"], "f2_9": p["addr_zip"],
                  "f2_13": r["addr_street"], "f2_15": r["addr_city"], "f2_16": r["addr_state"], "f2_18": r["addr_zip"]})
        _map(d, t, {"payer_phone": "f2_6", "payer_tin": "f2_10", "recipient_tin": "f2_11", "recipient_name": "f2_12", "account_number": "f2_19",
                    "box1_nonemployee_compensation": "f2_20", "box1b_cash_tips": "f2_21", "box1c_ttoc": "f2_22", "box1d_overtime_compensation": "f2_24",
                    "box3_golden_parachute": "f2_25", "box4_federal_withheld": "f2_26", "box5_state_tax": "f2_27", "box6_state_no": "f2_29", "box7_state_income": "f2_31"})
        box2 = "c1_3"
    else:
        d["f2_2"] = _block(p["name"], p["addr_street"], p["addr_line2"], p["phone"])
        d["f2_6"], d["f2_7"] = r["addr_street"], r["addr_line2"]
        _map(d, t, {"payer_tin": "f2_3", "recipient_tin": "f2_4", "recipient_name": "f2_5", "account_number": "f2_8", "box1_nonemployee_compensation": "f2_9",
                    "box3_golden_parachute": "f2_10", "box4_federal_withheld": "f2_11", "box5_state_tax": "f2_12", "box6_state_no": "f2_14", "box7_state_income": "f2_16"})
        box2 = "c2_3"
    if t.get("box2_direct_sales"):
        checks.add(box2)
    return d, checks


def _r_values(t, meta, layout):
    d, checks = {}, set()
    p, r = meta["payer"], meta["recipient"]
    d.update({"f2_1": p["name"], "f2_2": p["addr_street"], "f2_4": p["addr_city"], "f2_5": p["phone"], "f2_6": p["addr_state"], "f2_8": p["addr_zip"],
              "f2_12": r["addr_street"], "f2_14": r["addr_city"], "f2_15": r["addr_state"], "f2_17": r["addr_zip"]})
    _map(d, t, {"payer_tin": "f2_9", "recipient_tin": "f2_10", "recipient_name": "f2_11", "account_number": "f2_18", "box1_gross_distribution": "f2_19",
                "box2a_taxable_amount": "f2_20", "box3_capital_gain": "f2_21", "box4_federal_withheld": "f2_22", "box5_employee_contributions": "f2_23",
                "box6_nua": "f2_24", "box7a_distribution_codes": "f2_25", "box8_other": "f2_27", "box9a_percentage_of_total": "f2_29",
                "box9b_total_employee_contributions": "f2_30", "box10_irr_amount": "f2_31", "box14_state_tax": "f2_34", "box15_state_id": "f2_36",
                "box16_state_distribution": "f2_38", "box17_local_tax": "f2_40", "box18_locality": "f2_42", "box19_local_distribution": "f2_44"})
    for key, w in (("box2b_taxable_amount_not_determined", "c2_2"), ("box2b_total_distribution", "c2_3"), ("box7b_ira_sep_simple", "c2_4")):
        if t.get(key):
            checks.add(w)
    return d, checks


def _1098_values(t, meta, layout):
    d, checks = {}, set()
    lender, b = meta["lender"], meta["borrower"]
    d["f2_2"] = _block(lender["name"], lender["addr_street"], lender["addr_line2"], lender["phone"])
    d["f2_6"], d["f2_7"] = b["addr_street"], b["addr_line2"]
    _map(d, t, {"lender_tin": "f2_3", "borrower_tin": "f2_4", "borrower_name": "f2_5", "box9_number_of_properties": "f2_8", "box10_other": "f2_9",
                "account_number": "f2_10", "box1_mortgage_interest": "f2_11", "box2_outstanding_principal": "f2_12", "box3_origination_date": "f2_13",
                "box4_refund_of_overpaid_interest": "f2_14", "box5_mortgage_insurance_premiums": "f2_15", "box6_points_paid": "f2_16",
                "box8_property_address": "f2_17", "box11_acquisition_date": "f2_18"})
    if t.get("box7_same_address"):
        checks.add("c2_3")
    return d, checks


VALUES = {"w2_2025": _w2_values, "w2_2026": _w2_values, "irs_1099int": _int_values, "irs_1099div": _div_values, "nec_dec2026": _nec_values,
          "nec_apr2025": _nec_values, "irs_1099r": _r_values, "irs_1098": _1098_values}


def register(layout: str, url: str, pages: list[int], crop: float, values_fn, year_widget: str | None = None):
    """Add a PDF layout (used by state packs)."""
    BLANKS[layout] = (url, pages, crop)
    VALUES[layout] = values_fn
    if year_widget:
        YEAR_WIDGET[layout] = year_widget


def _qualified(a) -> str:
    """Dotted field name from the root down; state PDFs name their fields this way (LN1_AMT.0)."""
    parts, o = [], a
    while o is not None:
        if "/T" in o:
            parts.append(str(o["/T"]))
        o = o["/Parent"].get_object() if "/Parent" in o else None
    return ".".join(reversed(parts))


def _tail(name: str) -> str:
    return re.sub(r"\[\d+\]$", "", name)


def fill(layout: str, truth: dict, meta: dict) -> bytes:
    """Return a one-page PDF: the layout's Copy B page with this document's values typed in."""
    values, checks = VALUES[layout](truth, meta, layout)
    if layout in YEAR_WIDGET:
        values[YEAR_WIDGET[layout]] = "2026"
    _, page_nos, _ = BLANKS[layout]
    writer = PdfWriter()
    writer.append(PdfReader(str(blank_path(layout))), pages=page_nos)
    seen = set()
    for pg in writer.pages:
        texts = {}
        for annot in pg.get("/Annots") or []:
            a = annot.get_object()
            qual = _qualified(a)
            name = qual if qual in values or qual in checks else _tail(str(a.get("/T")))
            ft = a.get("/FT") or (a["/Parent"].get_object().get("/FT") if "/Parent" in a else None)
            if ft == "/Tx" and name in values:
                v = values[name]
                maxlen = a.get("/MaxLen") or (a["/Parent"].get_object().get("/MaxLen") if "/Parent" in a else None)
                if maxlen and len(v) > maxlen and re.fullmatch(r"\d{3}-\d{2}-\d{4}|\d{2}-\d{7}", v):
                    v = v.replace("-", "")  # the state forms take nine digits with no dashes; a longer value would be cut off mid-number
                texts[qual if name == qual else str(a["/T"])] = v
                # The IRS fields print in dark blue; scanned and mailed copies are black.
                a[NameObject("/DA")] = TextStringObject(re.sub(r"[\d.]+ [\d.]+ [\d.]+ rg", "0 g", str(a.get("/DA", ""))))
            elif ft == "/Btn" and name in checks:
                on = next(k for k in a["/AP"]["/N"].keys() if k != "/Off")
                a[NameObject("/V")] = NameObject(on)
                a[NameObject("/AS")] = NameObject(on)
        seen |= {k if k in values else _tail(k) for k in texts}
        writer.update_page_form_field_values(pg, texts, auto_regenerate=False)
    missing = set(values) - seen
    if missing:
        raise KeyError(f"{layout}: widgets not on the page(s): {sorted(missing)}")
    writer.set_need_appearances_writer(True)
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def rasterize(pdf: bytes, layout: str | None, dpi: int = 200):
    """Render every page of a PDF to PIL images; a layout keeps only the top share of a page (a W-2 sheet holds two copies)."""
    doc = pdfium.PdfDocument(pdf)
    if layout in BLANKS:
        doc.init_forms()
    imgs = []
    for page in doc:
        img = page.render(scale=dpi / 72, may_draw_forms=layout in BLANKS).to_pil().convert("RGB")
        if layout in BLANKS:
            img = img.crop((0, 0, img.width, int(img.height * BLANKS[layout][2])))
        imgs.append(img)
    return imgs
