"""Intent: the bench reports fields right and values invented in blank boxes, and a model passes at 99.5% of filled core
fields right with no invented values (brief). qwen3-vl:8b drops decimal points: that miss must count as wrong."""
import pytest

from taibench import forms, score


def test_amount_formatting_differences_are_not_errors_but_a_dropped_decimal_point_is():
    n = lambda v: score.normalize(forms.MONEY, v)
    assert n("52,340.18") == n("$52340.18") == n(" 52340.18 ") == "52340.18"
    assert n("1234.5") == n("1,234.50")
    assert n("5234018") != n("52,340.18")


def test_tin_ignores_dashes_and_spaces_but_not_digits():
    n = lambda v: score.normalize(forms.TIN, v)
    assert n("987 65 4321") == n("987-65-4321")
    assert n("987-65-4322") != n("987-65-4321")


def _w2_truth():
    t = {f.key: (False if f.kind == forms.BOOL else None) for f in forms.W2}
    t.update(employee_ssn="987-65-4321", box1_wages="51,703.09", box2_federal_withheld="11,087.71", employee_last_name="Silvestri")
    return t


def outcomes(answer):
    return {r["path"]: r["outcome"] for r in score.score_doc("w2", _w2_truth(), answer)}


def test_right_wrong_missed_and_invented_are_told_apart():
    ans = _w2_truth()
    ans.update(box1_wages="5170309", box2_federal_withheld=None, box4_ss_tax="3,000.00")
    o = outcomes(ans)
    assert o["employee_ssn"] == "right"
    assert o["box1_wages"] == "wrong"
    assert o["box2_federal_withheld"] == "missed"
    assert o["box4_ss_tax"] == "invented"
    assert o["box3_ss_wages"] == "blank_ok"


def test_unparseable_answer_misses_every_filled_field_and_invents_nothing():
    o = outcomes(None)
    assert o["box1_wages"] == "missed" and "invented" not in o.values()


def test_checkbox_marked_when_blank_counts_as_invented_but_not_in_money_totals():
    ans = _w2_truth()
    ans["box13_retirement_plan"] = True
    rows = score.score_doc("w2", _w2_truth(), ans)
    assert next(r for r in rows if r["path"] == "box13_retirement_plan")["outcome"] == "invented"
    assert score.summarize(rows)["invented"] == 0


def test_w2_sheet_answers_are_matched_by_position():
    truth = {"w2s": [_w2_truth(), _w2_truth()]}
    ans = {"w2s": [_w2_truth()]}
    o = {r["path"]: r["outcome"] for r in score.score_doc("w2_sheet", truth, ans)}
    assert o["w2s[0].box1_wages"] == "right" and o["w2s[1].box1_wages"] == "missed"


def test_statement_section_absent_in_truth_and_present_in_answer_is_invented():
    truth = {f.key: "x" for f in forms.STATEMENT} | {"form_1099_int": None, "form_1099_div": None}
    ans = dict(truth, form_1099_int={"box1_interest_income": "10.00"})
    o = {r["path"]: r["outcome"] for r in score.score_doc("statement", truth, ans)}
    assert o["form_1099_int.box1_interest_income"] == "invented"


@pytest.mark.parametrize("right,invented,verdict", [(995, 0, True), (994, 0, False), (1000, 1, False), (1000, 0, True)])
def test_gate_needs_995_of_1000_core_fields_and_zero_invented(right, invented, verdict):
    s = {"core_right": right, "core_filled": 1000, "invented": invented}
    assert score.gate(s)["pass"] is verdict


def test_preprinted_cents_alone_read_from_an_empty_state_form_box_are_not_an_invented_amount():
    """qwen3-vl:8b answered ".00" for every empty IT-201 line; the form prints those cents itself. A printed 0.00 still counts."""
    n = lambda v: score.normalize(forms.MONEY, v)
    assert n(".00") is None and n("  .0 ") is None
    assert n("0.00") == "0.00"


def test_an_item_the_model_adds_beyond_the_sheet_is_scored_against_blank_boxes():
    """A W-2 the model adds beyond the sheet's own list counts as invented values, so it reaches the zero-invented gate."""
    item = forms.blank(forms.W2)
    truth = {"w2s": [item]}
    answer = {"w2s": [item, {**item, "box1_wages": "9,999.00", "employee_ssn": "987-65-4321"}]}
    rows = score.score_doc("w2_sheet", truth, answer)
    extra = {r["box"]: r["outcome"] for r in rows if r["path"].startswith("w2s[1].")}
    assert extra["box1_wages"] == extra["employee_ssn"] == "invented" and extra["box2_federal_withheld"] == "blank_ok"
    assert score.summarize(rows)["invented"] == 2
