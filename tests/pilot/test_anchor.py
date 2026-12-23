"""Intent: the captain's ask that every value's review outline sit on that value's printed text (TAI-21, outlines by the printed text): the right copy
of a value printed more than once, the printed text flagged when it differs from both readings, a reader glitch under the right label still matched,
and a value not on the page drawn with no outline.
Fixtures: the lines Apple Vision read from three made-up W-2 pages made by the bench generator (a clean New York W-2, the same household's phone
photo, a clean W-2 whose box 6 the reader tore), with the generator's printed values; the address lines in the city test are typed to the shape of a
W-2 whose employer name repeats its city."""
import json
from pathlib import Path

import pytest

from taipilot import anchor, forms
from taipilot.pipeline import to_text

FIX = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIX / f"ocr_{name}.json").read_text()), json.loads((FIX / f"truth_{name}.json").read_text())


def items_for(form, truth, **changes):
    t = {**truth, **changes}
    return [anchor.Item(p, k, None if v in (None, "", False) else to_text(v), None) for p, _, k, v in forms.leaves(form, t) if k != "bool"]


def label_of(lines, start):
    return next(x["box"] for x in lines if x["text"].startswith(start))


def test_box_2_read_with_box_19s_amount_is_not_outlined_on_box_19_but_reported_against_the_printed_box_2_figure():
    lines, truth = load("w2_ny_clean")
    wrong = truth["box19_local1_tax"]  # the drift the model's box call made: box 2 given the figure printed in box 19
    res = anchor.place("w2", items_for("w2", truth, box2_federal_withheld=wrong), [lines])
    box2, box19 = res["box2_federal_withheld"], res["box19_local1_tax"]
    label2 = label_of(lines, "2 Federal")
    assert box2.match == anchor.DIFFERS and box2.printed == truth["box2_federal_withheld"] == "11,615.03"
    assert box2.box[1] > label2[3] - anchor.PAD_Y - 8 and box2.box[0] < label2[2] and box2.box[2] > label2[0]  # in box 2's own column, below its label
    assert box19.match == anchor.FOUND and box19.box[0] > 700 and box19.box[1] > 700  # box 19's figure is on the lower right
    assert box2.box != box19.box


@pytest.mark.parametrize("name", ["w2_ny_clean", "w2_ny_phone", "w2_glitch_clean"])
def test_at_least_96_percent_of_the_values_read_are_found_and_every_amount_is_on_its_own_box(name):
    lines, truth = load(name)
    items = [i for i in items_for("w2", truth) if i.read]
    res = anchor.place("w2", items, [lines])
    found = [i.path for i in items if res[i.path].match == anchor.FOUND]
    assert len(found) / len(items) >= 0.96, [i.path for i in items if i.path not in found]
    boxes = [tuple(res[p].box) for p in found]
    assert len(set(boxes)) == len(boxes)  # no two fields share one printed copy
    assert res["box1_wages"].box[1] < res["box3_ss_wages"].box[1] < res["box5_medicare_wages"].box[1]  # boxes 1, 3 and 5 print the same amount; each takes its own


def test_a_figure_the_reader_tore_under_the_right_label_still_matches_that_box():
    lines, truth = load("w2_glitch_clean")
    assert "1,924.89" == truth["box6_medicare_tax"] and not any(x["text"] == "1,924.89" for x in lines)  # the reader printed 1,924.8ął
    res = anchor.place("w2", items_for("w2", truth), [lines])
    assert res["box6_medicare_tax"].match == anchor.FOUND
    assert res["box6_medicare_tax"].box[0] > label_of(lines, "6 Medicare")[0] - 20


def lines_of(*rows):
    return [{"text": t, "box": b} for t, b in rows]


def test_the_employer_city_is_the_city_line_not_the_employer_name_line_that_repeats_it():
    lines = lines_of(("c Employer's name, address, and ZIP code", [66, 219, 295, 242]), ("Bronx Riverside Home Care Agency Inc", [60, 247, 300, 272]),
                     ("2100 Westchester Ave, Suite 300", [62, 274, 250, 292]), ("Bronx, NY 10462", [60, 294, 181, 323]))
    items = [anchor.Item("employer_name", "text", "Bronx Riverside Home Care Agency Inc", None), anchor.Item("employer_city", "text", "Bronx", None),
             anchor.Item("employer_state", "text", "NY", None), anchor.Item("employer_zip", "text", "10462", None)]
    res = anchor.place("w2", items, [lines])
    assert res["employer_name"].box[1] < 260 and res["employer_city"].box[1] >= 290 and res["employer_state"].box[1] >= 290


def test_a_value_that_is_not_printed_has_no_box_and_says_so():
    lines, truth = load("w2_ny_clean")
    res = anchor.place("w2", items_for("w2", truth, employer_name="Not On This Page Inc"), [lines])
    assert res["employer_name"].match == anchor.MISSING and res["employer_name"].box is None


def test_values_are_placed_on_the_page_that_prints_them():
    ny, truth = load("w2_ny_clean")
    other = lines_of(("Instructions for the employee", [100, 100, 500, 130]))
    res = anchor.place("w2", items_for("w2", truth), [other, ny])
    assert {r.page for r in res.values() if r.match == anchor.FOUND} == {1}


def test_copies_of_a_value_that_lie_in_the_same_party_block_follow_that_party():
    lines = lines_of(("PAYER'S name, street address", [60, 100, 300, 120]), ("Acme Bank", [60, 125, 200, 145]), ("1 Main Street", [60, 150, 200, 170]),
                     ("Albany, NY 12203", [60, 175, 220, 195]), ("RECIPIENT'S name", [60, 400, 300, 420]), ("Pat Doe", [60, 425, 200, 445]),
                     ("9 Oak Road", [60, 450, 200, 470]), ("Troy, NY 12180", [60, 475, 220, 495]))
    items = [anchor.Item(p, "text", v, None) for p, v in (("payer_name", "Acme Bank"), ("payer_street", "1 Main Street"), ("payer_state", "NY"),
                                                        ("recipient_name", "Pat Doe"), ("recipient_street", "9 Oak Road"), ("recipient_state", "NY"))]
    res = anchor.place("1099int", items, [lines])
    assert res["payer_state"].box[1] < 200 and res["recipient_state"].box[1] > 470
