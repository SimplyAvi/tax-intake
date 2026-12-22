"""Intent: at least 1,000 documents with 200 held out; fill blank IRS PDFs and HTML templates; render a clean scan, a phone
photo and a fax copy of each (brief). Fixtures: real blank IRS PDFs from irs.gov."""
import io
import json
import random
from collections import Counter

import numpy as np
import pytest
from PIL import Image
from pypdf import PdfReader

from taibench import degrade, forms, generate, render_pdf


def test_plan_makes_1000_documents_with_exactly_200_held_out_spread_over_every_layout():
    docs = generate.plan(1000)
    assert len(docs) == 1000
    assert Counter(d["split"] for d in docs) == {"train": 800, "heldout": 200}
    for ft, layout, _ in forms.LAYOUTS:
        held = [d for d in docs if d["layout"] == layout and d["split"] == "heldout"]
        assert len(held) >= 10, layout
    assert len({d["doc_id"] for d in docs}) == 1000


def test_filled_pdf_carries_the_ground_truth_in_its_boxes():
    t, meta = forms.make_truth("w2", "w2_2026", random.Random(4))
    fields = PdfReader(io.BytesIO(render_pdf.fill("w2_2026", t, meta))).get_fields()
    by_tail = {k.split(".")[-1].split("[")[0]: v.get("/V") for k, v in fields.items()}
    assert by_tail["f2_09"] == t["box1_wages"] and by_tail["f2_10"] == t["box2_federal_withheld"]
    assert by_tail["f2_01"] == t["employee_ssn"]


def test_earlier_nec_revision_has_no_box_1b_widgets_so_ttoc_is_blank():
    t, meta = forms.make_truth("1099nec", "nec_apr2025", random.Random(1))
    assert t["box1c_ttoc"] is None and t["box1b_cash_tips"] is None and t["box1d_overtime_compensation"] is None
    pdf = render_pdf.fill("nec_apr2025", t, meta)
    assert "Rev. April 2025" in PdfReader(io.BytesIO(pdf)).pages[0].extract_text()


def test_rendering_a_filled_form_gives_a_page_with_ink_where_boxes_are_filled():
    t, meta = forms.make_truth("1098", "irs_1098", random.Random(2))
    img = render_pdf.rasterize(render_pdf.fill("irs_1098", t, meta), "irs_1098", 100)[0].convert("L")
    blank_t = {k: (False if isinstance(v, bool) else None) for k, v in t.items()}
    blank = render_pdf.rasterize(render_pdf.fill("irs_1098", blank_t, meta), "irs_1098", 100)[0].convert("L")
    dark = lambda im: int((np.asarray(im) < 100).sum())
    assert dark(img) > dark(blank) * 1.0 + 500


def test_degrade_phone_tilts_and_fax_is_1728_wide_one_bit():
    page = Image.new("RGB", (1700, 1100), "white")
    for x in range(100, 1600, 40):
        page.paste((0, 0, 0), (x, 100, x + 6, 1000))
    phone = degrade.phone(page, random.Random(1))
    assert phone.size != page.size and max(phone.size) <= 1600
    corner = phone.getpixel((5, 5))
    assert corner != (255, 255, 255), "a phone photo shows the table around the page"
    fax = degrade.fax(page, random.Random(1))
    assert fax.width == 1728 and set(np.unique(np.asarray(fax.convert("L")))) <= {0, 255}


def test_degrade_is_deterministic_for_a_seed():
    page = Image.new("RGB", (800, 600), (240, 240, 240))
    a, b = degrade.phone(page, random.Random(9)), degrade.phone(page, random.Random(9))
    assert np.array_equal(np.asarray(a), np.asarray(b))


@pytest.mark.parametrize("layout", ["irs_1099div", "ssa1099_html", "brokerage_statement"])
def test_build_one_writes_three_qualities_and_truth(tmp_path, layout):
    spec = {"doc_id": f"0000-{layout}", "layout": layout, "split": "heldout", "form_type": next(ft for ft, l, _ in forms.LAYOUTS if l == layout)}
    row = generate.build_one((spec, str(tmp_path), 7))
    assert set(row["images"]) == {"clean", "phone", "fax"}
    pages = {len(v) for v in row["images"].values()}
    assert len(pages) == 1 and (pages == {1} or layout == "brokerage_statement" and pages.pop() >= 3)
    for paths in row["images"].values():
        for p in paths:
            Image.open(tmp_path / p).verify()
    truth = json.loads((tmp_path / row["truth"]).read_text())
    assert truth["layout"] == layout


def test_w2_2026_layout_is_the_2026_form_not_the_2027_one():
    """The IRS "current" fw2.pdf became the 2027 W-2 (Copy B reads 2027, adds box 14c); the 2026 form lives under irs-prior."""
    t, meta = forms.make_truth("w2", "w2_2026", random.Random(3))
    text = PdfReader(io.BytesIO(render_pdf.fill("w2_2026", t, meta))).pages[0].extract_text()
    assert "Wage and Tax Statement 2026" in text and "2027" not in text and "Saver" not in text


def test_earlier_nec_revision_prints_the_payer_phone_so_the_truth_records_it():
    """qwen3.8:27b read the phone from the payer block of every nec_apr2025 page; the truth had it blank, so the bench called a correct read invented."""
    t, meta = forms.make_truth("1099nec", "nec_apr2025", random.Random(1))
    printed = PdfReader(io.BytesIO(render_pdf.fill("nec_apr2025", t, meta))).get_fields()["topmostSubform[0].CopyB[0].LeftCol[0].f2_2[0]"]["/V"]
    assert t["payer_phone"] and t["payer_phone"] in printed
