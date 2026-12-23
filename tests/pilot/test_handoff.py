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


def test_a_long_label_wraps_inside_its_column_instead_of_printing_over_the_value():
    """A label wider than its 4-inch column wraps inside it and never reaches the value column."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    label = "Box 5 Employee contributions or designated Roth contributions or insurance premiums & more"
    sh = {"docs": [{"form": "1099-R", "number": 1, "fields": [{"label": label, "box": "box5", "value": "12,345.67"}]}], "left_out": []}
    pdf = handoff.to_pdf("Pat Example", "generic", "avery", sh)
    parts = []
    PdfReader(io.BytesIO(pdf)).pages[0].extract_text(visitor_text=lambda text, cm, tm, font, size: parts.append((cm[4] + tm[4] * cm[0], text, size)) if text.strip() else None)
    value_column = (0.7 + 0.4 + 4.0) * 72
    label_parts = [(x, t, size) for x, t, size in parts if 80 < x < value_column and size == 9 and "12,345.67" not in t]
    assert label_parts and all(x + stringWidth(t, "Helvetica", size) <= value_column for x, t, size in label_parts)
    assert "& more" in " ".join(t for _, t, _ in label_parts)


def test_a_firms_own_screen_order_is_read_from_its_data_folder_and_survives_a_reinstall(settings):
    """A profiles.json in the data folder overrides the shipped screen orders, and a reinstall of the app folder leaves it alone."""
    from taipilot.web import create_app
    settings.home.mkdir(parents=True)
    (settings.home / "profiles.json").write_text('{"ultratax": {"first": {"w2": ["box1_wages", "employee_ssn"]}}, "mine": {"name": "Our order", "first": {}}}')
    try:
        app = create_app(settings, filevault_check=lambda: True, start_worker=False)
        assert handoff.screen_order("ultratax", "w2", ["employee_ssn", "employer_ein", "box1_wages"]) == ["box1_wages", "employee_ssn", "employer_ein"]
        assert handoff.SOFTWARE["mine"] == "Our order" and handoff.SOFTWARE["ultratax"] == "UltraTax CS"
        app.state.vault.lock()
    finally:
        handoff.use_profiles()
    assert "mine" not in handoff.SOFTWARE


def test_a_broken_profiles_file_keeps_the_shipped_orders_and_the_problem_is_shown_on_the_handoff_page(settings):
    """Bug fixed in "tolerate a bad profiles file": a typo in the firm's profiles.json stopped the app."""
    from taipilot.web import create_app
    settings.home.mkdir(parents=True, exist_ok=True)
    try:
        # Python 3.13 reworded the JSON decoder's reasons (a trailing comma no longer reads "Expecting property name"); the position it reports,
        # which tells the firm where the typo is, is worded the same on every version the app supports.
        for text, why in (('{"ultratax": {"first": {"w2": ["box1_wages"]},}', "line 1 column"), ('{"ultratax": {"first": ["box1_wages"]}}', "must be an object"),
                          ('{"ultratax": {"first": {"w2": "box1_wages"}}}', "must be a list")):
            (settings.home / "profiles.json").write_text(text)
            app = create_app(settings, filevault_check=lambda: True, start_worker=False)
            assert handoff.PROFILES_ERROR["msg"] and why in handoff.PROFILES_ERROR["msg"] and "built-in screen orders" in handoff.PROFILES_ERROR["msg"]
            assert handoff.screen_order("ultratax", "w2", ["box1_wages", "employer_ein"])[0] == "employer_ein"
            if why == "line 1 column":
                from conftest import local, session_as, setup_firm
                setup_firm(local(app))
                cid = app.state.vault.x("INSERT INTO clients(name, created) VALUES('Pat Example', 1)")
                assert "was not used" in session_as(app, "pat", "preparer", cid).get(f"/client/{cid}/handoff").text
            app.state.vault.lock()
            for f in (settings.db_path, settings.kdf_path):
                f.unlink(missing_ok=True)
        (settings.home / "profiles.json").unlink()
        create_app(settings, filevault_check=lambda: True, start_worker=False).state.vault.lock()
        assert handoff.PROFILES_ERROR["msg"] is None
    finally:
        handoff.use_profiles()
