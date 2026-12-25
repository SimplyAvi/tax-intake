"""Intent: flow step 5 of the captain's brief: flagged fields are confirmed one by one, and every approval and correction is logged with
preparer and time. Fixtures: a synthetic W-2 read by a scripted model whose second read differs in one box (so one field is flagged)."""
import json
import time

import pytest

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import review


@pytest.fixture
def flagged_doc(vault, settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box2_federal_withheld": "9.99"}}])
    did = load_document(vault, settings, model, w2)
    model.close()
    return did, w2["truth"]


def actions(vault):
    return [(r["preparer"], r["action"], r["path"]) for r in vault.q("SELECT * FROM audit WHERE action NOT IN ('upload') ORDER BY id")]


def test_a_form_with_an_unconfirmed_flagged_field_cannot_be_approved(vault, flagged_doc):
    did, _ = flagged_doc
    with pytest.raises(review.ReviewError, match="1 flagged field"):
        review.approve_doc(vault, "avery", did)
    assert vault.one("SELECT status FROM docs")["status"] == "review"


def test_confirming_the_flagged_field_then_approving_logs_every_field_with_preparer_and_time(vault, flagged_doc):
    did, truth = flagged_doc
    before = time.time()
    review.confirm_field(vault, "avery", did, "box2_federal_withheld")
    n = review.approve_doc(vault, "avery", did)
    log = vault.q("SELECT * FROM audit ORDER BY id")
    assert [r["action"] for r in log if r["action"] != "upload"][0] == "confirm_field"
    approvals = [r for r in log if r["action"] == "approve_field"]
    assert len(approvals) == n == vault.one("SELECT count(*) n FROM fields")["n"]
    assert all(r["preparer"] == "avery" and before <= r["ts"] <= time.time() for r in approvals)
    assert {r["path"]: r["new"] for r in approvals}["box2_federal_withheld"] == truth["box2_federal_withheld"]
    assert vault.one("SELECT status, approved_by FROM docs")["approved_by"] == "avery"
    assert vault.audit_intact()


def test_a_correction_replaces_the_value_is_logged_with_old_and_new_and_counts_as_confirming(vault, flagged_doc):
    did, truth = flagged_doc
    review.correct_field(vault, "blake", did, "box2_federal_withheld", "1,234.50")
    entry = vault.one("SELECT * FROM audit WHERE action='correct_field'")
    assert (entry["preparer"], entry["path"], entry["old"], entry["new"]) == ("blake", "box2_federal_withheld", truth["box2_federal_withheld"], "1,234.50")
    review.approve_doc(vault, "blake", did)
    approved = vault.one("SELECT value_final FROM fields WHERE path='box2_federal_withheld'")["value_final"]
    assert approved == "1,234.50"


def test_correcting_a_value_so_a_check_now_fails_flags_that_field_for_confirmation(vault, flagged_doc):
    did, truth = flagged_doc
    review.confirm_field(vault, "avery", did, "box2_federal_withheld")
    review.correct_field(vault, "avery", did, "box3_ss_wages", "100,000.00")
    review.correct_field(vault, "avery", did, "box4_ss_tax", "1.00")
    flags = json.loads(vault.one("SELECT flags FROM fields WHERE path='box4_ss_tax'")["flags"])
    assert [f["code"] for f in flags] == ["ss_tax_rate"]
    assert review.needs_confirm(vault.one("SELECT * FROM fields WHERE path='box4_ss_tax'")) is False  # the preparer typed it
    review.correct_field(vault, "avery", did, "box3_ss_wages", "50,000.00")  # the expected tax changes, so the old confirmation no longer applies
    assert review.needs_confirm(vault.one("SELECT * FROM fields WHERE path='box4_ss_tax'")) is True


def test_an_approved_form_is_closed_until_reopened_and_reopening_is_logged(vault, flagged_doc):
    did, _ = flagged_doc
    review.confirm_field(vault, "avery", did, "box2_federal_withheld")
    review.approve_doc(vault, "avery", did)
    with pytest.raises(review.ReviewError):
        review.correct_field(vault, "avery", did, "box1_wages", "1.00")
    review.reopen_doc(vault, "blake", did)
    review.correct_field(vault, "blake", did, "box1_wages", "1.00")
    assert ("blake", "reopen_document", None) in actions(vault)


def test_the_audit_log_shows_when_an_entry_is_changed_or_removed(vault, flagged_doc):
    did, _ = flagged_doc
    review.confirm_field(vault, "avery", did, "box2_federal_withheld")
    review.approve_doc(vault, "avery", did)
    assert vault.audit_intact()
    vault.x("UPDATE audit SET preparer='someone else' WHERE id=2")
    assert not vault.audit_intact()


def test_use_other_reading_takes_the_second_pass_logs_it_and_a_field_without_one_refuses(vault, flagged_doc):
    """Intent: the captain's plan puts Use other reading beside each flagged value."""
    did, truth = flagged_doc
    review.use_other_reading(vault, "avery", did, "box2_federal_withheld")
    row = vault.one("SELECT * FROM fields WHERE path='box2_federal_withheld'")
    assert review.effective(row) == "9.99" and not review.needs_confirm(row)
    entry = vault.one("SELECT * FROM audit WHERE action='correct_field'")
    assert (entry["old"], entry["new"]) == (truth["box2_federal_withheld"], "9.99")
    review.use_other_reading(vault, "avery", did, "box2_federal_withheld")  # now the first reading is the other one
    assert review.effective(vault.one("SELECT * FROM fields WHERE path='box2_federal_withheld'")) == truth["box2_federal_withheld"]
    with pytest.raises(review.ReviewError, match="no other reading"):
        review.use_other_reading(vault, "avery", did, "employer_name")


def test_a_corrected_value_keeps_the_models_readings_and_names_the_last_person_who_changed_it_and_when(vault, flagged_doc):
    """Intent: the captain's ask that a preparer can overwrite a flagged value while the reviewer still sees the model's original value and who
    changed it, and when. Two people correct the same box; the value shown is the second one's, so the reviewer must see that person."""
    did, truth = flagged_doc
    before = time.time()
    review.correct_field(vault, "avery", did, "box2_federal_withheld", "1,234.50")
    review.correct_field(vault, "blake", did, "box2_federal_withheld", "1,234.56")
    changed = review.corrections(vault, did)["box2_federal_withheld"]
    assert changed["by"] == "blake" and before <= changed["at"] <= time.time()
    row = vault.one("SELECT * FROM fields WHERE path='box2_federal_withheld'")
    assert review.effective(row) == "1,234.56"
    assert review.model_reads(row) == [truth["box2_federal_withheld"], "9.99"]
    assert not review.typed_by_hand(vault, did)


def test_a_form_typed_by_hand_has_no_model_reading_to_show(vault, settings, synthetic):
    """Intent: the same ask; on a page the model could not place, a person picks the form and types every box, so no box has a model reading."""
    from taipilot import pipeline
    r = synthetic("1099r")
    model = ScriptedModel([{"form": "other", "truth": {}}])
    did = load_document(vault, settings, model, r)
    model.close()
    pipeline.set_manual_type(vault, did, "1099r", "avery")
    review.correct_field(vault, "avery", did, "box1_gross_distribution", r["truth"]["box1_gross_distribution"])
    assert review.typed_by_hand(vault, did)
    assert review.corrections(vault, did)["box1_gross_distribution"]["by"] == "avery"
