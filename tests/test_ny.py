"""Intent: New York State forms beside the federal ones (captain: "if they are [different], let's start with New York"):
W-2 and 1099 with NY and NYC boxes, IT-2, IT-1099-R, and the IT-201 lines they feed including New York City tax, one schema per
form, a state part other states can plug into, fake people only. Fixtures: the real blank IT forms from tax.ny.gov."""
import io
import json
import random
import re
from collections import Counter

import jsonschema
import pytest
from pypdf import PdfReader

from taibench import forms, generate, render_pdf, score, states
from taibench.states import ny

ny.register()
SEEDS = range(40)


@pytest.fixture(scope="module")
def households():
    return [ny.make_household(random.Random(f"2026/hh{k}")) for k in SEEDS]


def money(v):
    return float(v.replace(",", "")) if v else 0.0


def test_new_york_w2s_carry_state_and_nyc_boxes_for_city_residents(households):
    nyc = [h for h in households if h["nyc"]]
    assert nyc, "the fixture must include residents of the five boroughs"
    for h in nyc:
        for d in h["docs"]:
            if d["kind"] == "w2":
                t = d["truth"]
                assert t["state1_code"] == "NY" and t["box20_locality1"] == "NYC"
                assert money(t["box19_local1_tax"]) > 0 and money(t["box17_state1_tax"]) > 0


def test_it201_lines_add_up_from_the_households_own_documents(households):
    for h in households:
        docs = {d["part"]: d for d in ny.household_docs(h)}
        t = docs["it201"]["truth"]
        wages = sum(money(d["truth"]["box1_wages"]) for d in h["docs"] if d["kind"] == "w2")
        assert abs(money(t["line1_wages_salaries_tips"]) - wages) <= 1
        assert money(t["line61_total_ny_taxes"]) == money(t["line46_total_nys_taxes"]) + money(t["line58_total_nyc_yonkers_mctmt"]) + money(t["line59_sales_or_use_tax"])
        assert t["line59_sales_or_use_tax"] == "0", "line 59 may not be left blank"
        assert (t["line47a_nyc_resident_tax"] is not None) == h["nyc"]


def test_nyc_resident_tax_matches_the_published_schedule():
    assert ny.nyc_tax(10000) == round(10000 * 0.03078)
    assert ny.nyc_tax(30000) == round(12000 * 0.03078 + 13000 * 0.03762 + 5000 * 0.03819)
    assert ny.nys_tax(8500) == 340 and ny.nys_tax(20000, mfj=True) == round(17150 * 0.04 + 2850 * 0.045)


def whole(v):
    """Round half up to whole dollars, as the IT-2 and IT-1099-R instructions say."""
    return str(int(money(v) + 0.5))


def test_it2_repeats_each_w2_and_it1099r_each_1099r(households):
    for h in households:
        docs = {d["part"]: d for d in ny.household_docs(h)}
        w2s = [d["truth"] for d in h["docs"] if d["kind"] == "w2"]
        assert [i["box1_wages"] for i in docs["it2"]["truth"]["w2s"]] == [whole(w["box1_wages"]) for w in w2s]
        assert [i["box17a_nys_tax"] for i in docs["it2"]["truth"]["w2s"]] == [whole(w["box17_state1_tax"]) for w in w2s]
        rs = [d["truth"] for d in h["docs"] if d["kind"] == "r"]
        if rs:
            assert [i["box1_gross_distribution"] for i in docs["it1099r"]["truth"]["records"]] == [whole(r["box1_gross_distribution"]) for r in rs]
        else:
            assert "it1099r" not in docs


def test_it2_and_it1099r_amounts_are_whole_dollars_because_the_form_prints_the_cents(households):
    """IT-2 and IT-1099-R instructions: enter whole dollar amounts only (zeros are preprinted)."""
    for h in households:
        for d in ny.household_docs(h):
            items = d["truth"].get("w2s") or d["truth"].get("records") or []
            for it in items:
                for f in (ny.IT2_ITEM if d["form_type"] == "it2" else ny.IT1099R_ITEM):
                    if f.kind == forms.MONEY and it[f.key]:
                        assert re.fullmatch(r"\d+", it[f.key]), (f.key, it[f.key])


def test_every_new_york_truth_validates_against_its_schema_with_explicit_nulls(households):
    for h in households:
        for d in ny.household_docs(h):
            jsonschema.validate(d["truth"], forms.schema_for(d["form_type"]))
            for _, v, f in forms.iter_leaves(d["form_type"], d["truth"]):
                assert v is not None or f.kind != forms.BOOL


def test_people_are_fake_and_live_in_new_york(households):
    for h in households:
        assert re.fullmatch(r"987-65-432\d", h["me"]["ssn"]) and h["me"]["addr_state"] == "NY"


def test_a_household_never_straddles_train_and_heldout():
    docs = ny.plan(10, 1000, 2026)
    by_hh = {}
    for d in docs:
        by_hh.setdefault(d["household"], set()).add(d["split"])
    assert all(len(s) == 1 for s in by_hh.values())
    assert Counter(s.pop() for s in by_hh.values()) == {"train": 8, "heldout": 2}
    assert docs[0]["doc_id"].startswith("1000-") and docs[0]["doc_id"].endswith("-ny"), "NY ids continue after the 1,000 federal ones"


def test_the_federal_documents_do_not_change_when_the_new_york_pack_is_loaded():
    before = [forms.make_truth("w2", "w2_2025", random.Random(s))[0] for s in range(60)]
    ny.make_household(random.Random(1))
    assert "NY" not in forms.STATE_HOOKS, "the pack installs its hooks only while it builds a household"
    after = [forms.make_truth("w2", "w2_2025", random.Random(s))[0] for s in range(60)]
    assert before == after


@pytest.mark.parametrize("part", ["it2", "it1099r", "it201"])
def test_filled_new_york_pdf_carries_the_ground_truth_in_its_boxes(part):
    for k in SEEDS:
        docs = {d["part"]: d for d in ny.household_docs(ny.make_household(random.Random(f"2026/hh{k}")))}
        if part in docs:
            break
    d = docs[part]
    fields = PdfReader(io.BytesIO(render_pdf.fill(d["layout"], d["truth"], d["meta"]))).get_fields()
    filled = {k: v.get("/V") for k, v in fields.items() if v.get("/V") not in (None, "", "/Off")}
    if part == "it201":
        assert filled["Line1"] == d["truth"]["line1_wages_salaries_tips"]
        assert filled["Line61"] == d["truth"]["line61_total_ny_taxes"]
    elif part == "it2":
        first = d["truth"]["w2s"][0]
        assert filled["Box_1"] == first["box1_wages"] and filled["Box_16a"] == first["box16a_nys_wages"]
        assert filled["Box_a"] == first["employee_ssn"].replace("-", ""), "nine digits fit the box; dashes would be cut off"
    else:
        first = d["truth"]["records"][0]
        assert filled["Box 1 Dollar"] == first["box1_gross_distribution"]
        assert filled["Box 12a Dollar"] == first["box14_state_tax"], "the widget named 12a sits under the printed box 14"


def test_second_records_and_check_boxes_land_in_their_own_boxes():
    """The 2026 IT-2 and IT-1099-R renamed every widget. fill refuses a text widget the blank lacks but skips a check box it lacks
    without a word, and the second record of each form is named differently from the first."""
    docs = [d for k in SEEDS for d in ny.household_docs(ny.make_household(random.Random(f"2026/hh{k}")))]
    it2 = next((d for d in docs if d["part"] == "it2" and len(d["truth"]["w2s"]) == 2 and d["truth"]["w2s"][1]["box13_retirement_plan"]), None)
    assert it2, "the fixed seeds must include an IT-2 whose second W-2 has box 13 retirement plan checked"
    first, second = it2["truth"]["w2s"]
    filled = PdfReader(io.BytesIO(render_pdf.fill(it2["layout"], it2["truth"], it2["meta"]))).get_fields()
    assert filled["2_Box_1"].get("/V") == second["box1_wages"] and filled["2_Box_c1"].get("/V") == second["employer_name"]
    assert filled["2 Box_13b"].get("/V") not in (None, "/Off")
    assert (filled["Box_13b"].get("/V") not in (None, "/Off")) == first["box13_retirement_plan"]

    r = next((d for d in docs if d["part"] == "it1099r" and len(d["truth"]["records"]) == 2
              and d["truth"]["records"][1]["box2b_total_distribution"] and d["truth"]["records"][1]["box14_state_tax"]), None)
    assert r, "the fixed seeds must include an IT-1099-R whose second record is a total distribution with NY tax withheld"
    first, second = r["truth"]["records"]
    filled = PdfReader(io.BytesIO(render_pdf.fill(r["layout"], r["truth"], r["meta"]))).get_fields()
    assert filled["Box 1 Dollar2"].get("/V") == second["box1_gross_distribution"] and filled["Box 12a Dollar2"].get("/V") == second["box14_state_tax"]
    assert filled["Payer's Name & Addr-12"].get("/V") == second["payer_name"]
    assert filled["Box 2b -TD2"].get("/V") not in (None, "/Off")
    assert (filled["Box 2b -TD"].get("/V") not in (None, "/Off")) == first["box2b_total_distribution"]


def test_scorer_reads_the_records_of_a_new_york_summary_form():
    truth = {"taxpayer_name": "A B", "taxpayer_ssn": "987-65-4320",
             "records": [{**forms.blank(ny.IT1099R_ITEM), "box1_gross_distribution": "1,000.00"}]}
    answer = {"taxpayer_name": "A B", "taxpayer_ssn": "987654320",
              "records": [{**forms.blank(ny.IT1099R_ITEM), "box1_gross_distribution": "1,000.00", "box14_state_tax": "5.00"}]}
    rows = score.score_doc("it1099r", truth, answer)
    assert [r["outcome"] for r in rows if r["box"] == "box1_gross_distribution"] == ["right"]
    assert [r["outcome"] for r in rows if r["box"] == "box14_state_tax"] == ["invented"]
    assert [r["outcome"] for r in rows if r["box"] == "taxpayer_ssn"] == ["right"]


def test_generate_builds_new_york_documents_in_all_three_qualities(tmp_path):
    spec = ny.plan(1, 1000, 2026)[-1]
    row = generate.build_one((spec, str(tmp_path), 2026))
    assert spec["layout"] == "ny_it201" and len(row["images"]["clean"]) == 2
    assert set(row["images"]) == {"clean", "phone", "fax"}
    assert json.loads((tmp_path / row["truth"]).read_text())["form_type"] == "it201"


def test_a_zero_read_from_an_empty_state_form_amount_box_is_blank_but_a_zero_on_a_federal_form_is_invented():
    """qwen3.8:27b answered "0.00" or "00" in the empty IT-2 boxes whose cents the form prints itself. Federal forms print no such cents."""
    it2 = {"w2s": [{**forms.blank(ny.IT2_ITEM), "box1_wages": "1,000.00"}]}
    ans = {"w2s": [{**forms.blank(ny.IT2_ITEM), "box1_wages": "1,000.00", "box8_allocated_tips": "0.00", "box10_dependent_care": "00"}]}
    outcomes = {r["box"]: r["outcome"] for r in score.score_doc("it2", it2, ans)}
    assert outcomes["box8_allocated_tips"] == outcomes["box10_dependent_care"] == "blank_ok"
    int_t = {**forms.blank(forms.INT)}
    int_a = {**int_t, "box2_early_withdrawal_penalty": "0.00"}
    assert {r["box"]: r["outcome"] for r in score.score_doc("1099int", int_t, int_a)}["box2_early_withdrawal_penalty"] == "invented"
