"""Intent: the captain's ask that every value's review outline sit on that value's printed text (TAI-21, outlines by the printed text): the right copy
of a value printed more than once, the printed text flagged when it differs from both readings, a reader glitch under the right label still matched,
and a value not on the page drawn with no outline. Also the bug a review of the redesigned review page found: on a W-2 with two state rows, line 2
of box 16 was outlined on line 1's figure and flagged as differing from it, and Use the printed text saved line 1's figure. And the bug a check of
bench W-2s found on phone photos: line 1 of box 17 or 18 was flagged against the figure of the box to its left, which sits beside the label a few
thousandths higher than the box's own figure. And a value whose own box label is printed is outlined in that box, or reported as differing or
not found, never on a copy of its text in another box or address block (a review showed box 20's PITTSBURGH outlined on the employee's address).
Fixtures: the lines Apple Vision read from three made-up W-2 pages made by the bench generator (a clean New York W-2, the same household's phone
photo, a clean W-2 whose box 6 the reader tore), with the generator's printed values; the address lines in the city test are typed to the shape of a
W-2 whose employer name repeats its city. The two-row W-2s are bench W-2s read clean, as a phone photo and as a fax: two_states is the one the bug
showed on (seed 11, 0138-w2_2026: Ohio with Columbus on line 1, Texas on line 2 of boxes 15 to 17); two_locals (seed 2026, 0756-w2_2026: Pennsylvania
with Pittsburgh on line 1, Ohio on line 2) also prints line 2 of boxes 18 to 20, Columbus city tax at 2.5% on the Ohio wages, added the way such a W-2
prints it. nj_phone and nc_phone are phone photos of bench W-2s (seed 2026, 0105-w2_2026 and 0207-w2_2026: New Jersey and North Carolina on line 1
only) on which box 17 was flagged against box 16's figure; on nc_phone box 6's figure also sits right of its label, touching the next label down.
torn_ein_phone is the phone photo of a third (seed 2026, 0109-w2_2026) whose EIN the reader tore. w2_pa is a Pennsylvania W-2 (seed 2026,
0006-w2_2026: employer and employee in Pittsburgh, box 20 too narrow for PITTSBURGH) read clean and as a phone photo; box1_unread_phone is the phone
photo of a W-2 (seed 2026, 0013-w2_2025) whose box 1 figure the reader missed while box 16 prints the same amount."""
import json
from pathlib import Path

import pytest

from taipilot import anchor, forms
from taipilot.pipeline import to_text

FIX = Path(__file__).parent / "fixtures"


def load(name, truth=None):
    return json.loads((FIX / f"ocr_{name}.json").read_text()), json.loads((FIX / f"truth_{truth or name}.json").read_text())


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


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


@pytest.mark.parametrize("name", ["w2_pa_clean", "w2_pa_phone"])
def test_box_20_that_prints_a_shortened_city_is_reported_under_box_20_never_outlined_on_an_address_that_spells_the_city_out(name):
    lines, truth = load(name, "w2_pa")
    assert truth["box20_locality1"] == "PITTSBURGH" and truth["employer_city"] == truth["employee_city"] == "Pittsburgh"
    addresses = [x["box"] for x in lines if x["text"] == "Pittsburgh, PA 15213"]
    assert len(addresses) == 2 and any(x["text"].endswith("PITTSBURG") for x in lines)  # box 20 is too narrow for the tenth letter
    res = anchor.place("w2", items_for("w2", truth), [lines])
    box20, label = res["box20_locality1"], label_of(lines, "20 Locality")
    assert box20.match == anchor.DIFFERS and box20.printed == "PITTSBURG"
    assert box20.box[1] > label[1] and box20.box[0] < label[2] and box20.box[2] > label[0]  # under box 20's own label
    assert not any(overlaps(box20.box, a) for a in addresses)
    for city in ("employer_city", "employee_city"):
        assert res[city].match == anchor.FOUND and any(overlaps(res[city].box, a) for a in addresses)


def test_box_1_whose_figure_the_reader_missed_is_not_outlined_on_box_16_that_prints_the_same_amount():
    lines, truth = load("w2_box1_unread_phone")
    copies = [x["box"] for x in lines if x["text"] == truth["box1_wages"]]
    assert truth["box1_wages"] == truth["box16_state1_wages"] == "22,294.19" and len(copies) == 1  # the one copy read is box 16's
    res = anchor.place("w2", items_for("w2", truth), [lines])
    assert res["box1_wages"].match == anchor.MISSING and res["box1_wages"].box is None
    assert res["box16_state1_wages"].match == anchor.FOUND and overlaps(res["box16_state1_wages"].box, copies[0])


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


def printed_at(lines, box):
    """The printed lines an outline sits on: those it overlaps whose height takes in the outline's middle."""
    mid = (box[1] + box[3]) / 2
    return [x["text"] for x in lines if x["box"][1] <= mid <= x["box"][3] and x["box"][0] < box[2] and box[0] < x["box"][2]]


# The text Vision read on line 2 of each box in each fixture. The phone photo and the fax of two_locals print no readable OH on line 2 of box 15
# (the photo lost it, the fax reads it in Cyrillic), so there is no line 2 text there to outline.
LINE2_PRINTED = {
    "w2_two_states_clean": {"state2_code": "TX", "state2_employer_id": "189578-696", "box16_state2_wages": "7,615.72", "box17_state2_tax": "304.63"},
    "w2_two_states_phone": {"state2_code": "TX", "state2_employer_id": "189578-696", "box16_state2_wages": "7,615.72", "box17_state2_tax": "304.63"},
    "w2_two_states_fax": {"state2_code": "TX", "state2_employer_id": "189578-696", "box16_state2_wages": "7,615.72", "box17_state2_tax": "304.63"},
    "w2_two_locals_clean": {"state2_code": "OH", "state2_employer_id": "540361-571", "box16_state2_wages": "6,366.55", "box17_state2_tax": "254.66",
                            "box18_local2_wages": "6,366.55", "box19_local2_tax": "159.16", "box20_locality2": "COLUMBUS"},
    "w2_two_locals_phone": {"state2_employer_id": "540361-571", "box16_state2_wages": "6,366.55", "box17_state2_tax": "254.66",
                            "box18_local2_wages": "6,366.5ął", "box19_local2_tax": "159.16 COLUMBUS", "box20_locality2": "159.16 COLUMBUS"},
    "w2_two_locals_fax": {"state2_employer_id": "540361-571", "box16_state2_wages": "6,366.55", "box17_state2_tax": "254.66",
                          "box18_local2_wages": "6,366.55", "box19_local2_tax": "159.16 COLUMBUS", "box20_locality2": "159.16 COLUMBUS"},
}


@pytest.mark.parametrize("name", LINE2_PRINTED)
def test_each_line_2_value_of_boxes_15_to_20_is_found_on_its_own_second_row(name):
    lines, truth = load(name)
    res = anchor.place("w2", items_for("w2", truth), [lines])
    for path, printed in LINE2_PRINTED[name].items():
        assert res[path].match == anchor.FOUND, (path, res[path])
        assert printed in printed_at(lines, res[path].box), (path, printed_at(lines, res[path].box))
    if "box18_local2_wages" in LINE2_PRINTED[name]:  # boxes 16 and 18 print the same Ohio wages on line 2; each takes its own
        assert res["box16_state2_wages"].box[2] < res["box18_local2_wages"].box[0]


# A misread of each line 2 amount, and the figure Vision read clean on that line, which Use the printed text offers.
MISREAD_LINE2 = {"w2_two_states": {"box16_state2_wages": ("7,615.27", "7,615.72"), "box17_state2_tax": ("304.36", "304.63")},
                 "w2_two_locals": {"box16_state2_wages": ("6,336.55", "6,366.55"), "box17_state2_tax": ("245.66", "254.66"),
                                   "box18_local2_wages": ("6,363.55", "6,366.55"), "box19_local2_tax": ("195.16", "159.16")}}


@pytest.mark.parametrize("name", [f"{w}_{q}" for w in MISREAD_LINE2 for q in ("clean", "phone", "fax")])
def test_a_misread_line_2_amount_is_reported_against_its_own_second_rows_figure_never_line_1s(name):
    lines, truth = load(name)
    misread = dict(MISREAD_LINE2[name.rsplit("_", 1)[0]])
    if name == "w2_two_locals_phone":
        del misread["box18_local2_wages"]  # the photo tore line 2 of box 18 (6,366.5ął), and a torn figure contradicts no reading
    res = anchor.place("w2", items_for("w2", truth, **{p: wrong for p, (wrong, _) in misread.items()}), [lines])
    for path, (wrong, printed) in misread.items():
        assert (res[path].match, res[path].printed) == (anchor.DIFFERS, printed), path
        assert any(printed in t for t in printed_at(lines, res[path].box)), path


# Line 1 of boxes 16 to 19 on three photos the bug showed on: a misread of each amount, and the figure Vision read under that box's own label,
# which Use the printed text offers. On nj_phone and nc_phone box 16's figure sits beside box 17's label a few thousandths higher than box 17's own
# figure, and on two_locals_phone box 17's figure sits beside box 18's label the same way.
LINE1_ON_PHOTO = {"w2_nj_phone": {"box16_state1_wages": ("40,971.10", "40,791.10"), "box17_state1_tax": ("1,915.84", "1,951.84")},
                  "w2_nc_phone": {"box16_state1_wages": ("94,846.40", "94,864.40"), "box17_state1_tax": ("3,617.09", "3,671.09")},
                  "w2_two_locals_phone": {"box16_state1_wages": ("31,823.74", "31,832.74"), "box17_state1_tax": ("1,265.39", "1,256.39"),
                                          "box18_local1_wages": ("31,382.74", "31,832.74"), "box19_local1_tax": ("1,072.61", "1,027.61")}}


@pytest.mark.parametrize("name", LINE1_ON_PHOTO)
def test_each_line_1_amount_of_boxes_16_to_19_on_a_photo_is_found_on_its_own_figure_not_the_one_beside_its_label(name):
    lines, truth = load(name)
    res = anchor.place("w2", items_for("w2", truth), [lines])
    for path, (_, printed) in LINE1_ON_PHOTO[name].items():
        assert res[path].match == anchor.FOUND, (path, res[path])
        assert any(printed in t for t in printed_at(lines, res[path].box)), (path, printed_at(lines, res[path].box))


@pytest.mark.parametrize("name", LINE1_ON_PHOTO)
def test_a_misread_line_1_amount_on_a_photo_is_reported_against_its_own_boxs_figure_never_the_next_boxs(name):
    lines, truth = load(name)
    misread = LINE1_ON_PHOTO[name]
    res = anchor.place("w2", items_for("w2", truth, **{p: wrong for p, (wrong, _) in misread.items()}), [lines])
    for path, (wrong, printed) in misread.items():
        assert (res[path].match, res[path].printed) == (anchor.DIFFERS, printed), path
        assert any(printed in t for t in printed_at(lines, res[path].box)), path


def test_a_misread_amount_whose_figure_sits_right_of_its_label_is_reported_against_that_figure_not_the_next_label_down():
    # A figure beside a label gives way to a line on its own row under the label. On this tilted photo box 6's own figure (1,537.47) lies right of
    # "6 Medicare tax withheld" and its foot touches "8 Allocated tips", which is under the label but not on the same row.
    lines, truth = load("w2_nc_phone")
    res = anchor.place("w2", items_for("w2", truth, box6_medicare_tax="1,573.47"), [lines])
    assert (res["box6_medicare_tax"].match, res["box6_medicare_tax"].printed) == (anchor.DIFFERS, "1,537.47")


def test_a_torn_figure_under_its_label_on_a_photo_still_matches_though_the_next_label_down_shares_more_width():
    # Only a line that shares no width with the label gives way to another on its row. On this tilted photo the reader tore the EIN, which shares
    # a little width with box b's label, while "c Employer's name, address, and ZIP code", on nearly the same row, shares far more.
    lines, truth = load("w2_torn_ein_phone")
    assert truth["employer_ein"] == "48-7203334" and not any(x["text"] == "48-7203334" for x in lines)
    res = anchor.place("w2", items_for("w2", truth), [lines])
    assert res["employer_ein"].match == anchor.FOUND and "48-720333ęź" in printed_at(lines, res["employer_ein"].box)
