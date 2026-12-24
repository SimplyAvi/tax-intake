"""Intent: TAI-54 text-reader. Linux has no Apple Vision, so the intake app reads page text there with RapidOCR or Tesseract and review outlines
still land on the printed value. Both sit behind ocr.read_lines and return Vision's shape, so anchor.py and the review screen do not change.
Fixtures: the lines RapidOCR 3.10 read from the clean, phone and fax renders of two held-out bench documents (a W-2, 0124-w2_2026, and a 1099-INT,
0344-irs_1099int; seed 2026, 1,000 documents), read in a Linux container by tools/bench_ocr.py --save-lines, with the generator's true values.
The measured shares over all 200 held-out documents are in the README, under "Text readers"."""
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

from conftest import load_document
from model_stub import ScriptedModel
from taipilot import anchor, config, forms, ocr, ocr_linux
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


def test_a_reader_that_is_not_installed_is_unavailable(monkeypatch, tmp_path, synthetic):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ocr.OcrUnavailable, match="Tesseract is not installed"):
        ocr.read_lines(tmp_path, synthetic("w2")["path"].read_bytes(), ".png", "tesseract")
    assert "Tesseract is not installed" in ocr.unusable("tesseract")


def test_a_reader_that_breaks_while_reading_leaves_the_document_up_for_review_without_outlines(vault, settings, synthetic, monkeypatch):
    """Intent: outlines are a convenience and reading must not fail without them (pipeline.place_values). RapidOCR runs in the app's own process and
    raises its own exception types, such as ONNX Runtime's, which must not fail the file and throw away the model's two reads."""
    def breaks(image):
        raise RuntimeError("the reader's session failed")

    monkeypatch.setattr(ocr_linux, "rapidocr_lines", breaks)
    settings.text_reader = "rapidocr"
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    did = load_document(vault, settings, model, w2)
    assert vault.one("SELECT status FROM docs WHERE id=?", (did,))["status"] == "review" and vault.one("SELECT status FROM files")["status"] == "done"
    rows = vault.q("SELECT bbox, match FROM fields WHERE doc_id=? AND value_read IS NOT NULL", (did,))
    assert rows and all(r["bbox"] is None and r["match"] is None for r in rows)
    model.close()


@has_rapidocr
def test_the_linux_reader_does_not_take_the_account_wide_lock_that_only_vision_takes(monkeypatch, tmp_path, synthetic):
    """Intent: the lock in ocr.taking_turns stays for Vision only."""
    def taken():
        raise AssertionError("the Linux reader took Vision's lock")

    monkeypatch.setattr(ocr, "taking_turns", taken)
    w2 = synthetic("w2")
    lines = ocr.read_lines(tmp_path, w2["path"].read_bytes(), ".png", "rapidocr")
    assert any(w2["truth"]["box1_wages"] in x["text"] for x in lines)


@pytest.mark.skipif(not shutil.which("tesseract"), reason="Tesseract is not installed")
def test_tesseract_lines_are_the_words_of_a_line_joined_with_a_box_in_thousandths_and_a_page_is_never_copied_to_a_temporary_file(synthetic, monkeypatch, tmp_path):
    """Intent: no copy of a client's page is written outside the encrypted database. The temporary folder is one that does not exist, so a copy
    written anywhere through tempfile, even one removed before the call returns, fails the read."""
    w2 = synthetic("w2")
    image = w2["path"].read_bytes()
    missing = str(tmp_path / "no-such-folder")
    monkeypatch.setenv("TMPDIR", missing)
    monkeypatch.setattr(tempfile, "tempdir", missing)
    lines = ocr_linux.tesseract_lines(image)
    assert any(w2["truth"]["employer_ein"] in x["text"] for x in lines)  # the number Tesseract reads on this bench page; it misses the wage figures
    assert all(0 <= c <= 1000 for x in lines for c in x["box"]) and all(x["box"][0] < x["box"][2] and x["box"][1] < x["box"][3] for x in lines)
    assert any(len(x["text"].split()) > 2 for x in lines)  # words of one printed line arrive as one line


@pytest.mark.parametrize("reader,platform,present,expected", [
    ("vision", "darwin", {"swiftc"}, None),
    ("vision", "darwin", set(), "Apple Vision needs macOS with its command line tools"),
    ("vision", "linux", {"swiftc"}, "Apple Vision needs macOS with its command line tools"),
    ("rapidocr", "linux", {"rapidocr", "onnxruntime"}, None),
    ("rapidocr", "linux", {"rapidocr"}, "pip install rapidocr onnxruntime"),
    ("rapidocr", "darwin", set(), "pip install rapidocr onnxruntime"),
    ("tesseract", "linux", {"tesseract"}, None),
    ("tesseract", "linux", set(), "apt install tesseract-ocr")])
def test_a_reader_is_usable_exactly_when_this_computer_has_what_it_needs_and_otherwise_says_what_to_install(monkeypatch, reader, platform, present, expected):
    """Every branch on every computer: the platform, the programs on the path and the Python packages are stated, not read from this computer."""
    monkeypatch.setattr(sys, "platform", platform)
    monkeypatch.setattr(shutil, "which", lambda name: f"/usr/bin/{name}" if name in present else None)
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: object() if name in present else None)
    why = ocr.unusable(reader)
    assert (why is None) if expected is None else (expected in why)
