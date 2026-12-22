"""Intent: "make up like 25 people with different industries, different types of incomes and different scenarios for taxes",
run each "through the program in order to fill out whatever form", using "fake people, of course" (the request for this data
set), with every form looked up on irs.gov and tax.ny.gov. The approved plan stops at documents, the forms each household
needs and the line each box lands on, with no tax computed.
Fixtures: the 25 persona files with their hand-written answer keys, and the real blank IRS forms the documents are filled on."""
import io
import json
import random
import re
from urllib.parse import urlparse

import jsonschema
import pytest
from pypdf import PdfReader

from taibench import forms, render_html, render_pdf
from taxsim import coverage, persona as P, simulate, sources
from taxsim.catalog import FORMS
from taxsim.routing import dollars, route

PERSONAS = P.all_personas()
IDS = [P.key(p) for p in PERSONAS]
FAKE_SSNS = {f"987-65-43{n:02d}" for n in range(20, 30)}
SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")


@pytest.fixture(scope="module")
def runs():
    return {P.key(p): (p, P.documents(p)) for p in PERSONAS}


def test_there_are_25_personas_each_in_its_own_industry():
    assert len(PERSONAS) == 25
    assert len({p["industry"] for p in PERSONAS}) == 25


def test_income_types_span_wages_business_investments_retirement_and_benefits():
    income = {i for p in PERSONAS for i in p["income"]}
    assert income >= {"wages", "tips", "overtime", "self_employment", "farm", "rental", "interest", "dividends", "capital_gains", "pension",
                      "ira", "social_security", "unemployment"}


# The situations the brief listed from the request: W-2, gig and self-employed, landlord, investor, retiree, NYC freelancer,
# dependents and credits, education, mortgage, HSA, unemployment, multiple states, and NYC resident against commuter.
REQUESTED = ["w2", "gig_self_employed", "landlord", "investor", "retiree", "nyc_freelancer", "dependents_credits", "education", "mortgage",
             "hsa", "unemployment", "multi_state", "nyc_resident", "nyc_commuter"]


@pytest.mark.parametrize("tag", REQUESTED)
def test_each_requested_situation_has_a_persona_whose_return_carries_it(runs, tag):
    _, markers = coverage.SITUATIONS[tag]
    carriers = [k for k, (p, docs) in runs.items() if tag in p["situations"] and coverage.carried(route(p, docs), markers)]
    assert carriers, f"no persona's return carries {tag}"


@pytest.mark.parametrize("key", IDS)
def test_forms_needed_match_the_answer_key(runs, key):
    p, docs = runs[key]
    needs = route(p, docs).needs
    assert sorted(n.form for n in needs if n.required) == sorted(p["expected"]["forms"])
    assert sorted(n.form for n in needs if not n.required) == sorted(p["expected"].get("conditional", []))


@pytest.mark.parametrize("key", IDS)
def test_routed_lines_match_the_answer_key(runs, key):
    p, docs = runs[key]
    lines = route(p, docs).lines
    for form, want in p["expected"].get("lines", {}).items():
        got = {line: lines.get(form, {}).get(line) for line in want}
        assert {line: v.value if v else None for line, v in got.items()} == want, form


def test_new_york_amounts_round_to_whole_dollars_half_up():
    """New York's forms preprint zeros in the cents boxes and take whole dollars only: under 50 cents drops, 50 cents or
    more goes up. The two cases are the examples in the 2026 IT-201 instructions ("Entering whole dollar amounts"); IT-2
    and IT-1099-R print the same rule. Persona 15's answer key owns the per-record rounding of IT-201 line 72."""
    assert (dollars(1.39), dollars(2.50)) == (1, 3)


@pytest.mark.parametrize("key", ["14-hiroshi-tanaka", "23-fatima-rahman"])
def test_documents_the_return_cannot_use_are_not_routed(runs, key):
    """A married-filing-separately borrower's 1098-E (no student loan interest deduction) and a dependent mother's own SSA-1099."""
    p, docs = runs[key]
    cited = {s.split(".")[0] for ls in route(p, docs).lines.values() for v in ls.values() for s in v.sources}
    assert p["expected"]["not_routed"] and not cited & set(p["expected"]["not_routed"])


@pytest.mark.parametrize("key", IDS)
def test_every_ssn_anywhere_in_a_packet_is_a_reserved_advertising_number(runs, key):
    p, docs = runs[key]
    people = P.people(p)
    assert len({x["ssn"] for x in people.values()}) == len(people), "SSNs repeat within the household"
    found = set(SSN.findall(json.dumps([p, [d["truth"] for d in docs]], default=str)))
    assert found and found <= FAKE_SSNS


@pytest.mark.parametrize("key", IDS)
def test_each_document_validates_against_its_committed_schema(runs, key):
    for d in runs[key][1]:
        schema = json.loads((P.ROOT / "schemas" / f"{d['form_type']}.schema.json").read_text())
        jsonschema.validate(d["truth"], schema)


def test_committed_source_schema_files_match_the_catalog():
    sources.register()
    for ft in sources.SOURCES:
        assert json.loads((P.ROOT / "schemas" / f"{ft}.schema.json").read_text()) == forms.schema_for(ft), f"run python -m taxsim.schemas ({ft})"


def _first_doc_of_each_layout(runs):
    seen = {}
    for _, docs in runs.values():
        for d in docs:
            seen.setdefault(d["layout"], d)
    return seen


def _amounts(truth: dict) -> set[str]:
    return {v for v in truth.values() if isinstance(v, str) and re.fullmatch(r"[\d,]+\.\d\d", v) and v != "0.00"}


@pytest.mark.parametrize("layout", sorted(set(sources.BLANKS)))
def test_filled_source_pdf_carries_every_amount_of_its_document(runs, layout):
    d = _first_doc_of_each_layout(runs)[layout]
    fields = PdfReader(io.BytesIO(render_pdf.fill(layout, d["truth"], d["meta"]))).get_fields()
    on_form = {str(f.get("/V")) for f in fields.values() if f.get("/V")}
    assert _amounts(d["truth"]) and _amounts(d["truth"]) <= on_form


def test_client_sheets_print_every_amount_of_their_document(runs):
    kinds = {d["form_type"] for _, docs in runs.values() for d in docs if d["layout"] == "client_sheet"}
    assert kinds == {"rent_ledger", "mileage_log", "care_statement", "business_ledger", "farm_ledger"}
    for kind in sorted(kinds):
        d = next(d for _, docs in runs.values() for d in docs if d["form_type"] == kind)
        pdf = render_html.RENDERERS["client_sheet"](d["truth"], d["meta"], random.Random(0))[0]
        text = "\n".join(pg.extract_text() for pg in PdfReader(io.BytesIO(pdf)).pages)
        assert _amounts(d["truth"]) and all(a in text for a in _amounts(d["truth"])), kind


def test_every_form_a_return_needs_links_to_its_issuer():
    hosts = {"IRS": "www.irs.gov", "New York State": "www.tax.ny.gov", "New York City": "nyc.gov", "New Jersey": "www.nj.gov",
             "Connecticut": "portal.ct.gov", "Pennsylvania": "www.pa.gov"}
    needed = {n.form for p in PERSONAS for n in route(p, P.documents(p)).needs}
    for form in needed:
        f = FORMS[form]
        assert urlparse(f.about).netloc == hosts[f.issuer], form
        assert f.pdf is None and f.status == "not located" or urlparse(f.pdf).netloc.endswith(hosts[f.issuer].removeprefix("www.")), form


def test_coverage_doc_is_current():
    assert (P.ROOT / "docs" / "coverage.md").read_text() == coverage.render(coverage.runs()), "run python -m taxsim.coverage"


def test_simulation_writes_a_worksheet_and_matches_the_answer_key(tmp_path):
    assert simulate.main(["--only", "05", "--out", str(tmp_path)]) == 0
    sheet = (tmp_path / "05-carlos-ibarra" / "worksheet.md").read_text()
    assert "| 8962 Premium Tax Credit | required |" in sheet
    assert "| 1 | 118,200.00 | sum | `1099k-rideloop.box1a`, `1099nec-quickcrate.box1` |" in sheet
    assert "Forms and every expected line match the answer key." in sheet


def test_a_misread_box_shows_up_as_a_line_that_differs_from_the_answer_key():
    """A reader that sees the 8 in Carlos's $31,800 1099-NEC as a 3, as a fax copy can make it look."""
    p = next(p for p in PERSONAS if p["id"] == 5)
    docs = P.documents(p)
    nec = next(d for d in docs if d["form_type"] == "1099nec")
    nec["truth"]["box1_nonemployee_compensation"] = "31,300.00"
    r = route(p, docs)
    c = simulate.check(p, r)
    assert c["lines"] == [{"form": "Schedule C", "line": "1", "expected": "118,200.00", "got": "117,700.00"}]
    assert not c["missing_forms"] and not c["extra_forms"]
    assert "| Schedule C | 1 | 118,200.00 | 117,700.00 |" in simulate.worksheet(p, docs, r, c, None)
