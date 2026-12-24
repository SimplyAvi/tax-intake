"""Intent: TAI-54 text-reader. Linux has no Apple Vision, so the intake app reads page text there with RapidOCR or Tesseract and review outlines
still land on the printed value. Both sit behind ocr.read_lines and return Vision's shape, so anchor.py and the review screen do not change.
Fixtures: the lines RapidOCR 3.10 read from the clean, phone and fax renders of two held-out bench documents (a W-2, 0124-w2_2026, and a 1099-INT,
0344-irs_1099int; seed 2026, 1,000 documents), read in a Linux container by tools/bench_ocr.py --save-lines, with the generator's true values.
The measured shares over all 200 held-out documents are in the README, under "Text readers"."""
import fcntl
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import anchor, config, forms, ocr
from taipilot.pipeline import to_text

FIX = Path(__file__).parent / "fixtures"
has_rapidocr = pytest.mark.skipif(not __import__("importlib").util.find_spec("rapidocr"), reason="RapidOCR is not installed")


def placed(short, form, quality):
    lines = json.loads((FIX / f"ocr_rapidocr_{short}_{quality}.json").read_text())
    truth = json.loads((FIX / f"truth_rapidocr_{short}.json").read_text())
    items = [anchor.Item(p, k, to_text(v), None) for p, _, k, v in forms.leaves(form, truth) if k != "bool" and v not in (None, "", False)]
    return items, anchor.place(form, items, [lines])


@pytest.mark.parametrize("short,form", [("w2_0124", "w2"), ("1099int", "1099int")])
@pytest.mark.parametrize("quality", ["clean", "phone", "fax"])
def test_every_value_but_at_most_one_is_found_on_the_lines_rapidocr_read_from_a_bench_page(short, form, quality):
    items, res = placed(short, form, quality)
    missing = [i.path for i in items if res[i.path].match != anchor.FOUND]
    assert len(missing) <= 1 and not [i for i in items if res[i.path].match == anchor.DIFFERS], missing


def test_a_found_value_is_outlined_inside_its_own_row_of_the_page_not_on_another_copy():
    items, res = placed("w2_0124", "w2", "phone")
    wages, tax = res["box1_wages"], res["box2_federal_withheld"]
    assert wages.match == tax.match == anchor.FOUND and wages.box != tax.box
    assert wages.box[0] < tax.box[0] and abs(wages.box[1] - tax.box[1]) < 20  # box 1 is left of box 2 on the same row of the bench's W-2
    assert all(0 <= c <= 1000 for c in wages.box) and wages.box[0] < wages.box[2] and wages.box[1] < wages.box[3]


@pytest.mark.parametrize("choice,platform,expected", [(None, "darwin", "vision"), ("auto", "darwin", "vision"), (None, "linux", ocr.LINUX_DEFAULT),
                                                       ("auto", "linux", ocr.LINUX_DEFAULT), ("tesseract", "linux", "tesseract"), ("rapidocr", "darwin", "rapidocr"),
                                                       ("vision", "darwin", "vision")])
def test_the_reader_is_vision_on_a_mac_the_measured_default_on_linux_and_whatever_the_setting_names(monkeypatch, choice, platform, expected):
    monkeypatch.setattr(sys, "platform", platform)
    assert ocr.reader_for(choice) == expected


def test_the_default_on_linux_is_the_reader_that_found_more_values_in_the_held_out_run():
    """The run's numbers (README, "Text readers"): found 98.4, 96.0 and 94.3 percent with RapidOCR, 89.4, 80.1 and 80.7 with Tesseract."""
    assert ocr.LINUX_DEFAULT == "rapidocr"


def test_an_unknown_reader_is_refused_by_the_settings_and_by_the_reader():
    s = config.Settings(home=Path("/nonexistent"), text_reader="paddle")
    with pytest.raises(config.ConfigError):
        s.validate()
    with pytest.raises(ValueError):
        ocr.reader_for("paddle")


def test_a_reader_that_is_not_installed_is_unavailable_so_review_goes_on_without_outlines(monkeypatch, tmp_path, synthetic):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ocr.OcrUnavailable, match="Tesseract is not installed"):
        ocr.read_lines(tmp_path, synthetic("w2")["path"].read_bytes(), ".png", "tesseract")


@has_rapidocr
def test_the_linux_reader_does_not_wait_for_the_account_wide_lock_that_only_vision_takes(tmp_path, synthetic):
    """Intent: the lock in ocr.taking_turns stays for Vision only. Another open file description holds it, as another process would."""
    with open(Path(tempfile.gettempdir()) / "taipilot-ocr.lock", "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        try:
            lines = ocr.read_lines(tmp_path, synthetic("w2")["path"].read_bytes(), ".png", "rapidocr")
        finally:
            fcntl.flock(held, fcntl.LOCK_UN)
    assert any(synthetic("w2")["truth"]["box1_wages"] in x["text"] for x in lines)


@has_rapidocr
def test_a_page_goes_through_the_linux_reader_to_the_review_screens_outlines(vault, settings, synthetic):
    """Intent: TAI-54 text-reader's end-to-end test. A phone photo of a W-2 is read by the scripted model and located by RapidOCR, and each value
    is stored with its page, box and match, the rows the review screen draws its outlines from."""
    w2 = synthetic("w2")
    settings.text_reader = "rapidocr"
    truth = {**w2["truth"], "control_number": "ZZ-9999-NOT-PRINTED"}
    model = ScriptedModel([{"form": "w2", "truth": truth}])
    did = load_document(vault, settings, model, w2, quality="phone")
    rows = {r["path"]: r for r in vault.q("SELECT * FROM fields WHERE doc_id=?", (did,))}
    wages = rows["box1_wages"]
    x1, y1, x2, y2 = json.loads(wages["bbox"])
    assert (wages["page"], wages["match"]) == (0, "found") and 0 <= x1 < x2 <= 1000 and 0 <= y1 < y2 <= 1000
    assert json.loads(rows["box2_federal_withheld"]["bbox"])[1] < json.loads(rows["box3_ss_wages"]["bbox"])[1]
    assert (rows["control_number"]["match"], rows["control_number"]["bbox"]) == ("missing", None)
    model.close()
