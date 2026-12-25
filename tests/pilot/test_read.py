"""Intent: flow step 3 of the captain's brief: read with the bench's schemas, twice at two image scales, flagging fields where the reads differ;
and the plan's rule that the model server is on this computer only (no telemetry, nothing leaves the machine).
Fixtures: a synthetic W-2 image and its ground truth; the model is a scripted stand-in whose second read differs on chosen boxes."""
import base64
import importlib.util
import io
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from PIL import Image

from conftest import PASSPHRASE, assign, load_document, session_as
from model_stub import ScriptedModel
from taipilot import config, forms, ocr, ollama, pipeline, review


def image_sizes(body):
    return [Image.open(io.BytesIO(base64.b64decode(i))).size for i in body["messages"][0]["images"]]


def test_a_page_is_read_twice_at_two_scales_and_a_differing_field_is_flagged_with_both_values(vault, settings, synthetic):
    w2 = synthetic("w2")
    wages = w2["truth"]["box1_wages"]
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box1_wages": "1" + wages}}])
    did = load_document(vault, settings, model, w2)
    reads = [r for r in model.requests if "box1_wages" in r["format"].get("properties", {})]
    assert len(reads) == 2
    (aw, ah), (bw, bh) = image_sizes(reads[0])[0], image_sizes(reads[1])[0]
    assert max(aw, ah) <= settings.scales[0] and max(bw, bh) <= settings.scales[1] < max(aw, ah)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path='box1_wages'", (did,))
    assert (row["value_read"], row["value_alt"]) == (wages, "1" + wages)
    flagged = [r["path"] for r in vault.q("SELECT path FROM fields WHERE doc_id=? AND flags LIKE '%differ%'", (did,))]
    assert flagged == ["box1_wages"]
    model.close()


def test_reads_that_agree_after_formatting_are_not_flagged(vault, settings, synthetic):
    w2 = synthetic("w2")
    wages = w2["truth"]["box1_wages"]
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box1_wages": "$" + wages.replace(",", ""), "employer_name": w2["truth"]["employer_name"].upper() + " "}}])
    did = load_document(vault, settings, model, w2)
    assert vault.q("SELECT path FROM fields WHERE doc_id=? AND flags LIKE '%differ%'", (did,)) == []
    model.close()


def test_every_field_of_the_form_schema_becomes_a_row_in_printed_order_with_the_schema_label(vault, settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    did = load_document(vault, settings, model, w2)
    rows = vault.q("SELECT path, label, value_read FROM fields WHERE doc_id=? ORDER BY ord", (did,))
    assert [r["path"] for r in rows] == list(forms.schema_for("w2")["properties"])
    assert rows[0]["label"] == "Box a employee's social security number"
    assert {r["path"]: r["value_read"] for r in rows}["employee_ssn"] == w2["truth"]["employee_ssn"]
    model.close()


needs_text_reader = pytest.mark.skipif(sys.platform != "darwin" or not shutil.which("swiftc"), reason="Apple Vision, the Mac's text reader, is built with swiftc")


@needs_text_reader
def test_each_value_is_stored_with_the_page_box_and_match_found_by_its_printed_text_and_the_model_is_not_asked_for_boxes(vault, settings, synthetic):
    """Intent: TAI-21. The old box call took about 63 s a page and drifted; the page, box and match come from the printed text."""
    w2 = synthetic("w2")
    truth = {**w2["truth"], "control_number": "ZZ-9999-NOT-PRINTED"}
    model = ScriptedModel([{"form": "w2", "truth": truth}])
    did = load_document(vault, settings, model, w2)
    assert not [r for r in model.requests if "f0" in r["format"].get("properties", {})]
    rows = {r["path"]: r for r in vault.q("SELECT * FROM fields WHERE doc_id=?", (did,))}
    wages = rows["box1_wages"]
    x1, y1, x2, y2 = json.loads(wages["bbox"])
    assert (wages["page"], wages["match"]) == (0, "found") and 0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000
    assert json.loads(rows["box2_federal_withheld"]["bbox"])[1] < json.loads(rows["box3_ss_wages"]["bbox"])[1]
    assert (rows["control_number"]["match"], rows["control_number"]["bbox"]) == ("missing", None)
    assert rows["box7_ss_tips"]["match"] is None  # a box with no value read has nothing to find
    model.close()


@needs_text_reader
def test_reads_that_start_together_while_the_readers_model_cache_is_cold_each_get_the_pages_text(settings, synthetic, monkeypatch, tmp_path):
    """Intent: TAI-36. In full test runs the review page sometimes had no outlines: runs of the helper that started together while Vision's model
    cache was cold exited with e5rt errors. Vision keeps that cache per helper file name, so the built helper copied under a name no run has used
    starts with it cold, while it stays the same signed program as the other reads, so no run builds a Neural Engine model of its own."""
    w2 = synthetic("w2")
    cold = tmp_path / f"ocr-cold-{uuid.uuid4().hex[:12]}"
    shutil.copy2(ocr.helper(settings.home / "bin"), cold)
    monkeypatch.setattr(ocr, "helper", lambda bin_dir: cold)
    # Vision puts the cache under the account's home directory, whatever HOME says.
    cache = Path(pwd.getpwuid(os.getuid()).pw_dir) / "Library" / "Caches" / cold.name
    image = w2["path"].read_bytes()
    together = threading.Barrier(4)

    def read(_):
        together.wait()
        return ocr.read_lines(tmp_path, image)

    try:
        with ThreadPoolExecutor(4) as pool:
            reads = list(pool.map(read, range(4)))
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    wages = w2["truth"]["box1_wages"]
    assert [any(wages in line["text"] for line in r) for r in reads] == [True] * 4


@needs_text_reader
def test_two_processes_that_build_the_reader_build_the_same_file(tmp_path):
    """Intent: TAI-36. Vision builds its model once per signed program, and the linker signs the helper with the file name it writes: built as
    .build-<pid>, each test run's helper was a new program, about 27 s to build its model and about 4 s a read while two took turns."""
    build = "import sys; from pathlib import Path; from taipilot import ocr; print(ocr.helper(Path(sys.argv[1])))"
    exes = [Path(subprocess.run([sys.executable, "-c", build, str(tmp_path / home / "bin")], check=True, capture_output=True, text=True).stdout.strip())
            for home in ("first", "second")]
    assert exes[0] != exes[1] and exes[0].read_bytes() == exes[1].read_bytes()


@needs_text_reader
def test_a_page_is_placed_in_under_a_second_once_the_reader_is_built(vault, settings, synthetic):
    """Intent: TAI-21's target of under 1 s a page, against the model call's 63 s."""
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    load_document(vault, settings, model, w2)  # builds the reader
    pid = vault.one("SELECT id FROM pages")["id"]
    a = {p: v for p, _, _, v in forms.leaves("w2", w2["truth"])}
    start = time.perf_counter()
    places = pipeline.place_values(settings, "w2", vault, [pid], a, a)
    assert time.perf_counter() - start < 1.0 and sum(p.match == "found" for p in places.values()) >= 20
    model.close()


@needs_text_reader
def test_a_figure_read_from_another_box_is_flagged_with_the_printed_text_and_the_printed_text_can_be_used(vault, settings, synthetic):
    """Intent: TAI-21. On Maria Alvarez's W-2 box 2 got box 19's 520.00; here box 2 is read with box 1's figure and the printed box 2 differs from both reads."""
    w2 = synthetic("w2")
    t = w2["truth"]
    model = ScriptedModel([{"form": "w2", "truth": {**t, "box2_federal_withheld": t["box1_wages"]}}])
    did = load_document(vault, settings, model, w2)
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path='box2_federal_withheld'", (did,))
    assert (row["match"], row["printed"]) == ("differs", t["box2_federal_withheld"])
    flags = json.loads(row["flags"])
    assert [f["kind"] for f in flags] == ["printed"] and t["box2_federal_withheld"] in flags[0]["msg"]
    assert review.needs_confirm(row)
    review.use_printed_text(vault, "avery", did, "box2_federal_withheld")
    row = vault.one("SELECT * FROM fields WHERE doc_id=? AND path='box2_federal_withheld'", (did,))
    assert review.effective(row) == t["box2_federal_withheld"] and json.loads(row["flags"]) == []
    assert vault.one("SELECT old, new FROM audit WHERE action='correct_field'")["new"] == t["box2_federal_withheld"]
    with pytest.raises(review.ReviewError, match="no different printed text"):
        review.use_printed_text(vault, "avery", did, "box1_wages")
    model.close()


@needs_text_reader
def test_the_review_page_says_not_found_with_an_open_original_link_and_offers_the_printed_text(app, reviewer_in, settings, synthetic):
    """Intent: TAI-21: a value not found is drawn with no outline and says so in its row with Open original."""
    w2 = synthetic("w2")
    t = w2["truth"]
    model = ScriptedModel([{"form": "w2", "truth": {**t, "control_number": "ZZ-9999-NOT-PRINTED", "box2_federal_withheld": t["box1_wages"]}}])
    did = load_document(app.state.vault, settings, model, w2)
    cid = app.state.vault.one("SELECT client_id FROM docs WHERE id=?", (did,))["client_id"]
    html = session_as(app, "pat", "preparer", cid).get(f"/doc/{did}").text  # corrections, the printed text included, are offered to the preparer only
    pid = app.state.vault.one("SELECT id FROM pages")["id"]
    ctl = html[html.index('data-path="control_number"'):]
    ctl = ctl.split('<div class="field')[0]
    assert 'data-bbox=""' in ctl and "Not found on the page" in ctl and f'href="/page/{pid}.img"' in ctl and "Open original" in ctl
    box2 = html[html.index('data-path="box2_federal_withheld"'):]
    assert "Use the printed text" in box2.split('<div class="field')[0]
    model.close()


# Each reader's own condition, written here and not asked of ocr.unusable, which is code under test elsewhere in this change.
HAS_READER = {"vision": sys.platform == "darwin" and bool(shutil.which("swiftc")),
              "rapidocr": all(importlib.util.find_spec(m) for m in ("rapidocr", "onnxruntime")), "tesseract": bool(shutil.which("tesseract"))}


@pytest.mark.parametrize("reader", [pytest.param(r, marks=pytest.mark.skipif(not HAS_READER[r], reason=f"{r} is not installed on this computer")) for r in ocr.READERS])
def test_the_review_page_outlines_a_value_on_its_printed_text_and_says_not_found_for_one_not_printed_whichever_reader_found_the_text(reader, app, reviewer_in, settings, synthetic):
    """Intent: TAI-54 text-reader's end-to-end test: a page goes through the reader to the review screen's outline (the row's data-bbox the page draws
    its outline from) and its Not found row. Apple Vision on a Mac, RapidOCR and Tesseract on Linux, each where this computer has it. The employer's
    identification number is the value, as Tesseract reads it on this bench page where it misses the wage figures."""
    settings.text_reader = reader
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": {**w2["truth"], "control_number": "ZZ-9999-NOT-PRINTED"}}])
    did = load_document(app.state.vault, settings, model, w2)
    assign(app, "riley", app.state.vault.one("SELECT client_id FROM docs WHERE id=?", (did,))["client_id"])
    html = reviewer_in.get(f"/doc/{did}").text
    ein = html[html.index('data-path="employer_ein"'):].split('<div class="field')[0]
    x1, y1, x2, y2 = json.loads(re.search(r'data-bbox="([^"]*)"', ein).group(1).replace("&#34;", '"'))
    assert 0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000 and 'data-match="found"' in ein
    ctl = html[html.index('data-path="control_number"'):].split('<div class="field')[0]
    assert 'data-bbox=""' in ctl and "Not found on the page" in ctl and "Open original" in ctl
    model.close()


def test_a_model_failure_marks_the_file_failed_and_a_retry_reads_it(vault, settings, synthetic):
    w2 = synthetic("w2")
    down = ScriptedModel([{"form": "w2", "truth": w2["truth"]}], fail_reads=True)
    settings.ollama_host = down.url
    fid, _ = pipeline.ingest(vault, pipeline.client_id_for(vault, "Pat"), "w2.png", w2["path"].read_bytes(), "upload", "avery")
    with pytest.raises(ollama.ModelError):
        pipeline.process_file(vault, settings, fid)
    assert vault.one("SELECT status FROM files")["status"] == "error"
    assert "did not answer" in vault.one("SELECT error FROM files")["error"]
    down.close()
    up = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    settings.ollama_host = up.url
    # The failed run left a document row without fields; a retry must read the page again, not leave it empty.
    pipeline.process_file(vault, settings, fid)
    assert vault.one("SELECT status FROM files")["status"] == "done"
    assert vault.one("SELECT count(*) n FROM fields")["n"] == len(list(forms.leaves("w2")))
    up.close()


@pytest.mark.parametrize("host", ["http://example.com:11434", "http://192.168.1.20:11434", "http://10.0.0.5:11434"])
def test_a_model_server_that_is_not_on_this_computer_is_refused(host, tmp_path):
    with pytest.raises(config.ConfigError, match="on this computer"):
        config.Settings(home=tmp_path, ollama_host=host).validate()
    with pytest.raises(config.ConfigError):
        ollama.chat(host, "m", {}, "p", [])


def test_the_model_is_called_with_thinking_off_and_the_form_schema_as_the_answer_format(vault, settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    load_document(vault, settings, model, w2)
    read = [r for r in model.requests if "employee_ssn" in r["format"].get("properties", {})][0]
    assert read["think"] is False and read["format"]["properties"] == forms.schema_for("w2")["properties"] and read["options"]["temperature"] == 0
    assert "as text" in read["messages"][0]["content"]
    model.close()


def test_a_database_made_before_the_printed_text_columns_opens_and_gains_them(vault, settings):
    """Intent: TAI-21 stores page, box and match; a firm's existing database must keep opening."""
    for col in ("page", "match", "printed"):
        vault.x(f"ALTER TABLE fields DROP COLUMN {col}")
    vault.lock()
    vault.unlock(PASSPHRASE)
    assert {"page", "match", "printed"} <= {r["name"] for r in vault.q("PRAGMA table_info(fields)")}
