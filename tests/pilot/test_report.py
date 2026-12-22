"""Intent: the captain's brief asks for a weekly counts report with no names, numbers or amounts.
Fixtures: synthetic documents with real-looking fake names, SSNs and amounts, read and approved; the test then searches the report for every stored value."""
import time

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import report, review


def test_the_weekly_report_has_counts_only_and_none_of_the_stored_names_numbers_or_amounts(vault, settings, synthetic, tmp_path):
    docs = [synthetic("w2"), synthetic("1099int"), synthetic("1099r")]
    model = ScriptedModel([{"form": d["form"], "truth": d["truth"], "b_changes": {"box1_wages": "1.00"} if d["form"] == "w2" else {}} for d in docs])
    ids = [load_document(vault, settings, model, d, client="Pat Example", name=f"{n}.png") for n, d in enumerate(docs)]
    model.close()
    for did in ids:
        for r in vault.q("SELECT path FROM fields WHERE doc_id=? AND flags!='[]'", (did,)):
            review.confirm_field(vault, "avery", did, r["path"])
    review.correct_field(vault, "avery", ids[0], "box2_federal_withheld", "5.00")
    review.approve_doc(vault, "avery", ids[0])
    vault.x("UPDATE files SET created=created-600")  # the files arrived ten minutes before the approval
    path, rep = report.write(vault, tmp_path / "reports")
    assert rep["files_received"] == 3 and rep["pages_received"] == 3 and rep["documents_by_form"] == {"1099-INT": 1, "1099-R": 1, "W-2": 1}
    assert rep["fields_corrected_by_form_and_box"] == {"W-2 box2_federal_withheld": 1}  # Intent: the plan's "fields corrected by form and box"
    assert list(rep["minutes_per_approved_client"]) == ["client 1"] and rep["minutes_per_approved_client"]["client 1"] == 10  # and "minutes per client"
    assert rep["documents_approved"] == 1 and rep["fields_corrected"] == 1 and rep["fields_approved"] > 40 and rep["fields_flagged"] >= 1
    text = (path.read_text() + (tmp_path / "reports" / path.name.replace(".txt", ".json")).read_text()).replace(rep["week_ending"], "")
    stored = set()
    for d in docs:
        stored |= {str(v) for v in d["truth"].values() if v not in (None, True, False)}
    stored |= {"Pat Example", "5.00"}
    assert not [v for v in stored if len(v) > 2 and v in text]
    assert all(isinstance(v, int) for k, v in rep.items() if not isinstance(v, (str, dict)))
    assert all(isinstance(n, int) for k in ("documents_by_form", "fields_corrected_by_form_and_box", "minutes_per_approved_client") for n in rep[k].values())


def test_the_report_counts_only_the_last_seven_days(vault, settings, synthetic):
    d = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": d["truth"]}])
    load_document(vault, settings, model, d)
    model.close()
    assert report.weekly(vault)["files_received"] == 1
    assert report.weekly(vault, now=time.time() + 8 * 24 * 3600)["files_received"] == 0
