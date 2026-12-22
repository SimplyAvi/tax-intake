"""Intent: flow step 3 of the captain's brief: read with the bench's schemas, twice at two image scales, flagging fields where the reads differ;
and the plan's rule that the model server is on this computer only (no telemetry, nothing leaves the machine).
Fixtures: a synthetic W-2 image and its ground truth; the model is a scripted stand-in whose second read differs on chosen boxes."""
import base64
import io
import json

import pytest
from PIL import Image

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import config, forms, ollama, pipeline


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


def test_the_box_the_model_gives_is_stored_so_the_review_screen_can_outline_it(vault, settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    did = load_document(vault, settings, model, w2)
    stored = [json.loads(r["bbox"]) for r in vault.q("SELECT bbox FROM fields WHERE doc_id=? AND bbox IS NOT NULL ORDER BY ord", (did,))]
    assert stored and all(0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000 for x1, y1, x2, y2 in stored)
    assert stored[0] == [92, 16, 408, 49]  # the stand-in answers [100, 20, 400, 45] for the first field; boxes are widened 8 and 4 thousandths
    model.close()
    none = ScriptedModel([{"form": "w2", "truth": w2["truth"]}], boxes=False)
    did = load_document(vault, settings, none, w2, client="Other client", name="again.png", quality="phone")
    assert vault.one("SELECT count(*) n FROM fields WHERE doc_id=? AND bbox IS NOT NULL", (did,))["n"] == 0
    assert vault.one("SELECT status FROM docs WHERE id=?", (did,))["status"] == "review"  # missing outlines never block review
    none.close()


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
