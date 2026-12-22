"""Intent: "write one JSON schema per form type that the app reuses, with explicit nulls for empty boxes" and
"SSNs 987-65-4320 to 4329" (the captain's brief for the accuracy bench)."""
import json
import random
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path

import jsonschema
import pytest

from taibench import forms, schemas, states


@pytest.mark.parametrize("form_type", forms.FORM_TYPES)
def test_schema_is_valid_json_schema(form_type):
    jsonschema.Draft202012Validator.check_schema(forms.schema_for(form_type))


def test_every_layout_truth_validates_against_its_form_schema_with_explicit_nulls(truths):
    for ft, layout, t, _ in truths:
        jsonschema.validate(t, forms.schema_for(ft))
        keys = {f.key for f in forms.FIELDS[ft]} if ft in forms.FIELDS else None
        if keys:
            assert set(t) == keys, f"{layout} omits or adds keys"
    assert any(v is None for ft, _, t, _ in truths if ft == "w2" for v in t.values()), "a W-2 has blank boxes and they must be null"


def test_a_model_answer_that_omits_a_blank_box_is_rejected_by_the_schema():
    t = {f.key: (False if f.kind == forms.BOOL else None) for f in forms.W2}
    del t["box7_ss_tips"]
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(t, forms.schema_for("w2"))


def test_amounts_are_text_in_every_schema():
    for ft in forms.FORM_TYPES:
        s = json.dumps(forms.schema_for(ft))
        assert '"number"' not in s and '"integer"' not in s


def test_all_ssns_are_in_the_reserved_advertising_range(truths):
    pat = re.compile(r"987-65-432\d")
    for ft, _, t, _ in truths:
        for path, v, f in forms.iter_leaves(ft, t):
            if f.kind == forms.TIN and "ssn" in f.key or f.key in ("recipient_tin", "borrower_tin"):
                assert v is None or pat.fullmatch(v), (path, v)


# Typed from irs.gov "How EINs are assigned and valid EIN prefixes" (updated 04-Nov-2026), campus by campus as the page lists them.
IRS_EIN_PREFIXES_BY_CAMPUS = {
    "Andover": "10, 12", "Atlanta": "60, 67", "Austin": "50, 53",
    "Brookhaven": "01, 02, 03, 04, 05, 06, 11, 13, 14, 16, 21, 22, 23, 25, 34, 51, 52, 54, 55, 56, 57, 58, 59, 65",
    "Cincinnati": "30, 32, 35, 36, 37, 38, 61", "Fresno": "15, 24", "Kansas City": "40, 44", "Memphis": "94, 95", "Ogden": "80, 90",
    "Philadelphia": "33, 39, 41, 42, 43, 46, 48, 62, 63, 64, 66, 68, 71, 72, 73, 74, 75, 76, 77, 85, 86, 87, 88, 91, 92, 93, 98, 99",
    "Internet": "20, 26, 27, 33, 39, 41, 42, 43, 45, 46, 47, 81, 82, 83, 84, 85, 86, 87, 88, 92, 93, 99",
    "Small Business Administration (SBA)": "31",
}
IRS_EIN_PREFIXES = {p for listed in IRS_EIN_PREFIXES_BY_CAMPUS.values() for p in listed.split(", ")}


def test_every_generated_ein_starts_with_a_prefix_the_irs_assigns():
    """Intent: the generator's fake EINs start only with prefixes the IRS lists as valid, so an EIN prefix check finds nothing on generated
    documents (bug: every prefix was drawn from 10 to 99, and the IRS assigns none of 17, 18, 19, 28, 29, 49, 69, 70, 78, 79, 89, 96 and 97).
    Covers every federal layout and the New York pack, whose IT-2 and IT-1099-R copy the EINs of a household's W-2s and 1099-Rs."""
    ny = states.load("NY")
    docs = [(ft, layout, forms.make_truth(ft, layout, random.Random(seed))[0]) for ft, layout, _ in forms.LAYOUTS for seed in range(60)]
    for k in range(40):
        docs += [(d["form_type"], d["layout"], d["truth"]) for d in ny.household_docs(ny.make_household(random.Random(f"2026/hh{k}")))]
    eins = Counter()
    for ft, layout, t in docs:
        for path, v, f in forms.iter_leaves(ft, t):
            if f.kind == forms.TIN and v and not re.fullmatch(r"\d{3}-\d{2}-\d{4}", v):
                assert re.fullmatch(r"\d{2}-\d{7}", v) and v[:2] in IRS_EIN_PREFIXES, (layout, path, v)
                eins[layout] += 1
    assert set(eins) == {"w2_2026", "w2_2025", "payroll_sheet", "irs_1099int", "irs_1099div", "irs_1099r", "nec_dec2026", "nec_apr2025",
                         "irs_1098", "ny_it2", "ny_it1099r"}, "the fixed seeds must include EINs from every layout that prints one"
    assert sum(eins.values()) >= 800, eins


def test_committed_schema_files_match_the_catalog():
    states.load_all()
    for ft in forms.FORM_TYPES:
        on_disk = json.loads((schemas.DIR / f"{ft}.schema.json").read_text())
        assert on_disk == forms.schema_for(ft), f"run python -m taibench.schemas ({ft})"


def test_w2_2026_codes_and_box_14b_appear_only_in_the_2026_layout(truths):
    codes_2026, codes_2025 = set(), set()
    for ft, layout, t, _ in truths:
        if ft != "w2":
            continue
        for s in "abcd":
            (codes_2026 if layout == "w2_2026" else codes_2025).add(t[f"box12{s}_code"])
        if layout == "w2_2025":
            assert t["box14b_tipped_occupation_codes"] is None
    assert not codes_2025 & {"TA", "TP", "TT"}


def test_every_address_is_asked_as_street_city_state_and_zip_with_the_city_line_in_truth(truths):
    """Intent: the entry sheet needs each address in separate parts (the captain chose the split over one-line addresses)."""
    seen = 0
    for ft, layout, t, _ in truths:
        if ft in ("statement",) or "w2s" in t or "records" in t:
            continue
        for key in [k for k in t if k.endswith("_street")]:
            prefix = key[: -len("_street")]
            assert f"{prefix}_address" not in t
            assert re.fullmatch(r"[A-Z]{2}", t[f"{prefix}_state"]) and re.fullmatch(r"\d{5}", t[f"{prefix}_zip"]) and t[f"{prefix}_city"]
            assert "," not in t[f"{prefix}_street"] and t[f"{prefix}_city"] not in t[f"{prefix}_street"]
            seen += 1
    assert seen >= 20


def test_payroll_sheet_prints_each_address_on_one_line_in_its_fixed_height_cell(monkeypatch):
    """Intent: splitting addresses in the answer schema leaves the rendered pages as they were (the captain chose the split with images unchanged)."""
    from taibench import render_html
    pages = []
    monkeypatch.setattr(render_html, "to_pdf", lambda doc: pages.append(doc) or b"")
    rng = random.Random("0/0")
    truth, meta = forms.make_truth("w2_sheet", "payroll_sheet", rng)
    render_html.RENDERERS["payroll_sheet"](truth, meta, rng)
    w2 = truth["w2s"][0]
    for who in ("employer", "employee"):
        one_line = f"{w2[f'{who}_street']}, {w2[f'{who}_city']}, {w2[f'{who}_state']} {w2[f'{who}_zip']}"
        assert one_line in pages[0]


def test_w2_box_4_taxes_box_3_and_box_7_tips_with_both_boxes_within_the_wage_base(truths):
    """Intent: generated W-2s are correct W-2s, so a check of box 4 on a tipped W-2 holds (bug: box 4 was 6.2% of box 3 alone beside box 7 tips).
    Rules from the 2026 General Instructions for Forms W-2 and W-3: box 4 includes social security tax on tips, boxes 3 and 7 together
    cannot exceed $184,500, and box 5 equals or exceeds the sum of boxes 3 and 7."""
    def amount(v):
        return Decimal(v.replace(",", "")) if v else Decimal(0)

    w2s = [t for ft, _, t, _ in truths if ft == "w2"] + [w for ft, _, t, _ in truths if ft == "w2_sheet" for w in t["w2s"]]
    under_base = at_base = 0
    for w in w2s:
        ss_pay = amount(w["box3_ss_wages"]) + amount(w["box7_ss_tips"])
        assert ss_pay <= Decimal("184500.00"), w
        assert abs(amount(w["box4_ss_tax"]) - ss_pay * Decimal("0.062")) <= Decimal("0.005"), w
        assert amount(w["box5_medicare_wages"]) >= ss_pay, w
        if w["box7_ss_tips"]:
            under_base += ss_pay < Decimal("184500.00")
            at_base += ss_pay == Decimal("184500.00")
    assert under_base and at_base, "the fixed seeds must include tipped W-2s below and at the wage base"


# Treasury Tipped Occupation Codes listed at IRS.gov/TippedOccupations (101-110, 201-211, 301-304, 401-409, 501-510, 601-611, 701-706 and
# 801-810), and "000", which W-2 box 14b and 1099-NEC box 1c must include when any tips came from an occupation not on that list.
TTOCS = {f"{group}{n:02d}" for group, last in ((1, 10), (2, 11), (3, 4), (4, 9), (5, 10), (6, 11), (7, 6), (8, 10)) for n in range(1, last + 1)}
TTOCS.add("000")


def test_w2_2026_code_tp_reports_the_box_7_tips_with_box_14b_occupation_codes_and_box_14b_only_with_tp():
    """Intent: generated 2026 W-2s are correct W-2s, so a check of code TP or box 14b holds on them (bug: code TP, box 14b and box 7 tips
    were drawn apart, so TP showed tips no box held, and box 14b was blank beside TP or filled without it).
    Rules from the 2026 General Instructions for Forms W-2 and W-3: code TP is the total cash tips reported to the employer and needs an
    occupation code in box 14b; box 14b holds up to two codes if cash tips are reported with code TP; all tips go in box 1, and the tips
    in box 7 also go in box 5. Every tip this generator reports is a cash tip, and box 7 shows it whole."""
    def amount(v):
        return Decimal(v.replace(",", "")) if v else Decimal(0)

    tipped = full = 0
    for seed in range(400):
        w, _ = forms.make_truth("w2", "w2_2026", random.Random(seed))
        codes = {w[f"box12{s}_code"]: amount(w[f"box12{s}_amount"]) for s in "abcd" if w[f"box12{s}_code"]}
        occupations = w["box14b_tipped_occupation_codes"]
        if not w["box7_ss_tips"]:
            assert "TP" not in codes and occupations is None, w
            continue
        tipped += 1
        full += len(codes) == 4
        assert codes.get("TP") == amount(w["box7_ss_tips"]), w
        # Box 1 is box 5 less the code D deferral, so box 1 holds the same tips as box 5.
        assert amount(w["box5_medicare_wages"]) - amount(w["box1_wages"]) == codes.get("D", 0), w
        assert occupations and 1 <= len(occupations.split(", ")) <= 2 and set(occupations.split(", ")) <= TTOCS, w
    assert tipped >= 20 and full, "the fixed seeds must include tipped 2026 W-2s, one with all four box 12 slots taken"


def test_nec_dec2026_box_1c_holds_only_treasury_tipped_occupation_codes():
    """Intent: the Rev. December 2026 1099-NECs put only codes from the IRS list of tipped occupations in box 1c, so a check of box 1c
    against that list holds on them (bug: box 1c drew 511, which is not on the list). Rule from the Instructions for Forms 1099-MISC and
    1099-NEC (12/2026): box 1c takes up to two Treasury Tipped Occupation Codes for the occupations the tips were received in."""
    filled = 0
    for seed in range(400):
        t, _ = forms.make_truth("1099nec", "nec_dec2026", random.Random(seed))
        if t["box1c_ttoc"] is None:
            continue
        filled += 1
        codes = t["box1c_ttoc"].split(", ")
        assert 1 <= len(codes) <= 2 and set(codes) <= TTOCS, t
    assert filled >= 20, "the fixed seeds must include Rev. December 2026 1099-NECs with box 1c filled"
