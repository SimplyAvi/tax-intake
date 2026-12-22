"""Intent: flow step 6 of the captain's brief: a per-client entry sheet as PDF and CSV in the screen order of UltraTax CS, Lacerte, Drake,
ProSeries, CCH Axcess or generic. Fixtures: two synthetic documents (a W-2 and a 1099-INT) read by a scripted model and approved."""
import csv
import io

import pytest
from pypdf import PdfReader

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import handoff, review


@pytest.fixture
def approved_client(vault, settings, synthetic):
    w2, i = synthetic("w2"), synthetic("1099int")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}, {"form": "1099int", "truth": i["truth"]}])
    d1 = load_document(vault, settings, model, w2, client="Pat Example")
    d2 = load_document(vault, settings, model, i, client="Pat Example", name="int.png")
    model.close()
    for did in (d1, d2):
        for r in vault.q("SELECT path FROM fields WHERE doc_id=? AND flags!='[]'", (did,)):
            review.confirm_field(vault, "avery", did, r["path"])
        review.approve_doc(vault, "avery", did)
    return vault.one("SELECT id FROM clients")["id"], w2["truth"], i["truth"]


def test_the_six_screen_orders_open_with_their_own_first_keys_and_keep_every_field(approved_client, vault):
    cid, w2, _ = approved_client
    firsts = {}
    for sw in handoff.SOFTWARE:
        w = handoff.sheet(vault, cid, sw)["docs"][0]["fields"]
        firsts[sw] = w[0]["box"]
        assert sorted(f["path"] for f in w) == sorted(f["path"] for f in handoff.sheet(vault, cid, "generic")["docs"][0]["fields"])
    assert firsts == {"generic": "employee_ssn", "ultratax": "employer_ein", "lacerte": "employee_ssn", "drake": "employee_ssn", "proseries": "employer_name", "cch": "employer_name"}
    lacerte = [f["box"] for f in handoff.sheet(vault, cid, "lacerte")["docs"][0]["fields"]]
    assert lacerte[:2] == ["employee_ssn", "employer_ein"] and lacerte.index("box1_wages") < lacerte.index("box12a_code" if "box12a_code" in lacerte else "box13_retirement_plan")


def test_the_sheet_lists_only_approved_documents_and_filled_boxes_and_names_what_it_left_out(approved_client, vault, settings, synthetic):
    cid, w2, i = approved_client
    sh = handoff.sheet(vault, cid, "generic")
    assert [d["form"] for d in sh["docs"]] == ["W-2", "1099-INT"] and sh["left_out"] == []
    values = {f["box"]: f["value"] for f in sh["docs"][0]["fields"]}
    assert values["box1_wages"] == w2["box1_wages"] and all(v not in (None, "") for v in values.values())
    assert {k for k, v in w2.items() if v not in (None, "", False)} == set(values)
    vault.x("UPDATE docs SET status='review' WHERE form_type='1099int'")
    sh = handoff.sheet(vault, cid, "generic")
    assert [d["form"] for d in sh["docs"]] == ["W-2"] and sh["left_out"][0]["form"] == "1099-INT"


def test_csv_rows_follow_the_screen_order_with_form_number_and_value(approved_client, vault):
    cid, w2, _ = approved_client
    text = handoff.to_csv("Pat Example", "ultratax", handoff.sheet(vault, cid, "ultratax"))
    rows = list(csv.DictReader(io.StringIO(text)))
    first = rows[0]
    assert (first["client"], first["software"], first["form"], first["screen_order"], first["box"], first["value"]) == ("Pat Example", "UltraTax CS", "W-2", "1", "employer_ein", w2["employer_ein"])
    assert [r["screen_order"] for r in rows if r["form"] == "W-2"] == [str(n) for n in range(1, len([r for r in rows if r["form"] == "W-2"]) + 1)]


def test_pdf_entry_sheet_carries_client_software_preparer_and_every_value(approved_client, vault):
    cid, w2, i = approved_client
    pdf = handoff.to_pdf("Pat Example", "drake", "avery", handoff.sheet(vault, cid, "drake"))
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages)
    for needle in ("Pat Example", "Drake Tax", "avery", w2["employee_ssn"], w2["box1_wages"], i["box1_interest_income"], "W-2 #1", "1099-INT #1"):
        assert needle in text, needle


def test_a_payroll_sheet_keeps_each_w2s_fields_together():
    paths = [f"w2s[{n}].{k}" for n in (0, 1) for k in ("employee_ssn", "employer_ein", "box1_wages")]
    ordered = handoff.screen_order("ultratax", "w2_sheet", paths)
    assert ordered == ["w2s[0].employer_ein", "w2s[0].employee_ssn", "w2s[0].box1_wages", "w2s[1].employer_ein", "w2s[1].employee_ssn", "w2s[1].box1_wages"]
