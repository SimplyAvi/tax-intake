"""Intent: flow step 4 of the captain's brief, the code checks: ID formats, W-2 box 4 = 6.2% of box 3 up to the $184,500 2026 wage base,
box 6 = 1.45% of box 5, valid box 12 codes including TA, TP and TT, 1099-R codes, state codes, missing forms.
Fixtures: the bench generator's fake W-2s and 1099s (fake people, SSNs 987-65-432x); breaking one value of a real fake document tests one rule."""
import copy
import random
from decimal import Decimal

import pytest

from taibench import forms
from taipilot import checks

DOC_LAYOUTS = [(ft, layout) for ft, layout, _ in forms.LAYOUTS if ft in ("w2", "w2_sheet", "1099int", "1099div", "1099nec", "1099r", "1098", "ssa1099", "statement")]


def clean(ft, layout, seed):
    """A generated truth that follows the IRS rules the generator does not: it draws EIN prefixes at random (some unissued), uses the
    tipped occupation code 511 (not on Treasury's list), and sets box 4 from box 3 alone when box 7 has tips (follow-up TAI-15)."""
    t, _ = forms.make_truth(ft, layout, random.Random(seed))

    def fix(node):
        if isinstance(node, dict) and node.get("box7_ss_tips") and node.get("box4_ss_tax"):
            tips = checks.money(node["box7_ss_tips"])
            pay = min(checks.money(node["box3_ss_wages"]), Decimal(checks.SS_WAGE_BASE) - tips)
            node["box3_ss_wages"] = f"{pay:,.2f}"
            pay += tips
            node["box4_ss_tax"] = f"{checks.SS_RATE * pay:,.2f}"
        for k, v in list(node.items()) if isinstance(node, dict) else []:
            if isinstance(v, dict):
                fix(v)
            elif isinstance(v, list):
                [fix(i) for i in v]
            elif k in ("box14b_tipped_occupation_codes", "box1c_ttoc") and isinstance(v, str):
                node[k] = v.replace("511", "509")
            elif k in ("employer_ein", "payer_tin", "lender_tin") and isinstance(v, str) and v[:2] not in checks.EIN_PREFIXES:
                node[k] = "43" + v[2:]
    fix(t)
    return t


def codes(findings):
    return {(f.path, f.code) for f in findings}


@pytest.mark.parametrize("ft,layout", DOC_LAYOUTS)
def test_correct_documents_raise_no_finding(ft, layout):
    for seed in range(40):
        assert checks.check_document(ft, clean(ft, layout, seed)) == [], (ft, layout, seed)


def w2():
    t = clean("w2", "w2_2026", 3)
    t.update(box3_ss_wages="100,000.00", box4_ss_tax="6,200.00", box5_medicare_wages="100,000.00", box6_medicare_tax="1,450.00")
    return t


def test_social_security_tax_is_6_point_2_percent_of_box_3_and_wages_stop_at_the_2026_base():
    t = w2()
    assert checks.check_document("w2", t) == []
    t["box4_ss_tax"] = "6,000.00"
    assert ("box4_ss_tax", "ss_tax_rate") in codes(checks.check_document("w2", t))
    at_base = dict(w2(), box3_ss_wages="184,500.00", box4_ss_tax="11,439.00")
    assert ("box3_ss_wages", "ss_wages_over_base") not in codes(checks.check_document("w2", at_base))
    over = dict(at_base, box3_ss_wages="184,500.01")
    assert ("box3_ss_wages", "ss_wages_over_base") in codes(checks.check_document("w2", over))
    high_earner = dict(w2(), box3_ss_wages="250,000.00", box4_ss_tax="11,439.00")
    assert ("box4_ss_tax", "ss_tax_rate") not in codes(checks.check_document("w2", high_earner))


def test_medicare_tax_is_1_point_45_percent_of_box_5_with_the_additional_tax_above_200000():
    t = w2()
    t["box6_medicare_tax"] = "1,400.00"
    assert ("box6_medicare_tax", "medicare_tax_rate") in codes(checks.check_document("w2", t))
    big = dict(w2(), box5_medicare_wages="300,000.00", box6_medicare_tax="5,250.00")  # 4,350.00 + 0.9% of 100,000
    assert ("box6_medicare_tax", "medicare_tax_rate") not in codes(checks.check_document("w2", big))


def test_box_12_accepts_the_2026_codes_ta_tp_tt_and_rejects_an_unknown_one():
    for code in ("D", "DD", "TA", "TP", "TT"):
        t = dict(w2(), box12a_code=code, box12a_amount="1,000.00")
        assert ("box12a_code", "box12_code") not in codes(checks.check_document("w2", t)), code
    t = dict(w2(), box12b_code="XX", box12b_amount="5.00")
    assert ("box12b_code", "box12_code") in codes(checks.check_document("w2", t))
    t = dict(w2(), box12c_code="D", box12c_amount=None)
    assert ("box12c_amount", "box12_amount_missing") in codes(checks.check_document("w2", t))


def test_1099_r_distribution_codes():
    t = clean("1099r", "irs_1099r", 1)
    for ok in ("7", "1", "G", "4G", "8J", "C", "7Y"):
        assert ("box7a_distribution_codes", "r_code") not in codes(checks.check_document("1099r", dict(t, box7a_distribution_codes=ok))), ok
    for bad in ("0", "7Z", "77", "123", "Z"):
        assert ("box7a_distribution_codes", "r_code") in codes(checks.check_document("1099r", dict(t, box7a_distribution_codes=bad))), bad


def test_state_codes_and_zip_formats():
    t = clean("w2", "w2_2026", 4)
    t = dict(t, state1_code="ZZ", employer_zip="1234")
    got = codes(checks.check_document("w2", t))
    assert ("state1_code", "state_code") in got and ("employer_zip", "zip_format") in got
    assert ("state1_code", "state_code") not in codes(checks.check_document("w2", dict(t, state1_code="DC")))


@pytest.mark.parametrize("key,value,code", [
    ("employee_ssn", "987-65-4321", None), ("employee_ssn", "123-45-6789", None), ("employee_ssn", "987-65-432", "ssn_format"),
    ("employee_ssn", "123-00-4321", "ssn_invalid"), ("employee_ssn", "666-12-3456", "ssn_invalid"), ("employee_ssn", "987-10-4321", "ssn_invalid"),
    ("employer_ein", "43-4792454", None), ("employer_ein", "434-792454", "ein_format"), ("employer_ein", "97-4792454", "ein_prefix"),
    ("recipient_tin", "XXX-XX-4321", None), ("recipient_tin", "987-65-4321", None), ("payer_tin", "43-4792454", None)])
def test_identification_number_formats(key, value, code):
    got = checks.check_tin(key, value)
    assert (got.code if got else None) == code


def test_missing_forms_other_pages_and_duplicates_are_found_across_a_clients_documents():
    a = {"form_type": "w2", "data": clean("w2", "w2_2026", 1)}
    b = {"form_type": "1099int", "data": clean("1099int", "irs_1099int", 1)}
    found = checks.client_findings([a, b], {"w2": 2, "1099int": 1, "1099div": 1}, other_pages=1)
    assert {f.code for f in found} == {"missing_form", "manual_entry"}
    assert sorted(f.message for f in found if f.code == "missing_form") == ["expected 1 of 1099-DIV, received 0", "expected 2 of W-2, received 1"]
    assert {f.code for f in checks.client_findings([a, copy.deepcopy(a)], {}, 0)} == {"duplicate_form"}
    assert checks.client_findings([a, b], {"w2": 1, "1099int": 1}, 0) == []


def test_a_payroll_sheet_counts_as_the_w2s_it_holds_and_a_statement_as_its_sections():
    sheet = {"form_type": "w2_sheet", "data": {"w2s": [{"employee_ssn": "987-65-4321"}, {"employee_ssn": "987-65-4322"}]}}
    stmt = {"form_type": "statement", "data": clean("statement", "brokerage_statement", 2)}
    counts = checks.form_counts([sheet, stmt])
    assert counts["w2"] == 2 and counts["1099div"] + counts["1099int"] >= 1


def test_social_security_tax_covers_box_7_tips_and_the_base_applies_to_wages_plus_tips():
    """Review finding: box 4 is 6.2% of boxes 3 and 7 together (IRS W-2 instructions); the old rule flagged every tipped W-2."""
    t = dict(w2(), box3_ss_wages="50,000.00", box7_ss_tips="10,000.00", box4_ss_tax="3,720.00")
    assert checks.check_document("w2", t) == []
    assert ("box4_ss_tax", "ss_tax_rate") in codes(checks.check_document("w2", dict(t, box4_ss_tax="3,100.00")))
    over = dict(t, box3_ss_wages="180,000.00", box7_ss_tips="10,000.00", box4_ss_tax="11,439.00")
    assert ("box3_ss_wages", "ss_wages_over_base") in codes(checks.check_document("w2", over))
    assert ("box4_ss_tax", "ss_tax_rate") not in codes(checks.check_document("w2", over))


def test_tipped_occupation_codes_are_checked_against_treasurys_list_in_w2_box_14b_and_1099_nec_box_1c():
    ok = dict(w2(), box14b_tipped_occupation_codes="401, 407")
    assert ("box14b_tipped_occupation_codes", "ttoc_code") not in codes(checks.check_document("w2", ok))
    bad = dict(w2(), box14b_tipped_occupation_codes="401, 999")
    assert ("box14b_tipped_occupation_codes", "ttoc_code") in codes(checks.check_document("w2", bad))
    nec = clean("1099nec", "nec_dec2026", 1)
    assert ("box1c_ttoc", "ttoc_code") not in codes(checks.check_document("1099nec", dict(nec, box1c_ttoc="402")))
    assert ("box1c_ttoc", "ttoc_code") in codes(checks.check_document("1099nec", dict(nec, box1c_ttoc="402x")))


def test_an_expected_payroll_sheet_or_brokerage_statement_is_counted_when_it_arrives():
    sheet = {"form_type": "w2_sheet", "data": {"w2s": [{"employee_ssn": "987-65-4321"}]}}
    stmt = {"form_type": "statement", "data": clean("statement", "brokerage_statement", 2)}
    assert checks.client_findings([sheet, stmt], {"w2_sheet": 1, "statement": 1, "w2": 1}, 0) == []
    got = checks.client_findings([], {"w2_sheet": 1}, 0)
    assert [f.message for f in got] == ["expected 1 of W-2 payroll sheet, received 0"]
