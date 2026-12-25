"""Intent: the captain's whole flow in a real browser, the way a preparer uses it (standing direction: an end-to-end test that walks the workflow
start to finish): first-time setup, sign in with password and one-time code, drop a document, review it by keyboard with the source box outlined,
flagged fields confirmed one by one, a correction, approval, and the entry sheet with one-click copy. Also the fix for a 1099-R the model called a
1099-INT in the pilot training run: the preparer gives the page its right type on the review screen and reviews the new reading. And the bug a
review of the redesigned review page found on a W-2 with two state rows: line 2 of box 16 was outlined on line 1's figure and flagged against it,
and Use the printed text saved line 1's figure. And the bug a check of bench W-2s found on phone photos: box 17 was flagged against box 16's
figure, which sits beside box 17's label, so a correct reading could not be approved without confirming a false flag. And a value outlined in its
own box, never on another box's copy of its text: on a Pennsylvania W-2 whose box 20 prints a shortened city, box 20 was outlined on the employee's
address and shown as a match.
Fixtures: synthetic W-2s from the bench generator (the two-state one is the W-2 that bug showed on: seed 11, 0138-w2_2026, and the phone photos are
seed 2026, 0105-w2_2026 and the Pennsylvania 0006-w2_2026, each read through Apple Vision's recorded reading of that page), a scripted model standing
in for Ollama, real headless Chrome, a real server socket and a real encrypted database."""
import json
import os
import time
from pathlib import Path

import pyotp
import pytest

from conftest import LiveServer, PASSPHRASE, PASSWORD, add_account, misread_as_1099int
from model_stub import ScriptedModel
from taibench import generate
from taipilot import ocr, review
from taipilot.web import create_app

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect
CHROME = Path("/Applications/Google Chrome.app")
SHOTS = os.environ.get("TAI_SHOTS")


def shot(page, name):
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def drop_and_wait_for_review(page, app, path, status="review"):
    """Drop one file, wait for the page's own reload after the upload (it clears the notes list), then for the worker to reach review
    (or manual entry, for a page the model did not recognise)."""
    page.fill("#newclient", "Pat Example")  # a document must name its client; there is no shared Unassigned client for a signed-in person
    page.set_input_files("#pick", str(path))
    expect(page.locator("#notes li")).to_have_count(1)
    expect(page.locator("#notes li")).to_have_count(0)
    deadline = time.time() + 60
    while time.time() < deadline and not app.state.vault.q("SELECT 1 FROM docs WHERE status=?", (status,)):
        time.sleep(0.2)
    assert app.state.vault.q("SELECT 1 FROM docs WHERE status=?", (status,)), app.state.worker.last_error


def serve(settings, model):
    settings.ollama_host = model.url
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    app.state.worker.poll = 0.2
    app.state.worker.start()
    return LiveServer(app), app


def stop(server, app, model):
    server.close()
    app.state.worker.stop()
    app.state.vault.lock()
    model.close()


def sign_in_page(page, username, secret):
    page.goto("/login")
    page.fill("[name=username]", username)
    page.fill("[name=password]", PASSWORD)
    page.fill("[name=code]", pyotp.TOTP(secret).now())
    page.click("button.primary")


def set_up_and_sign_in(page, app, role="reviewer"):
    """The office administrator sets the office up; the work is then done as a reviewer, who reviews and approves, or as a preparer, who corrects values."""
    page.goto("/setup")
    page.fill("[name=passphrase]", PASSPHRASE)
    page.fill("[name=passphrase2]", PASSPHRASE)
    page.fill("[name=username]", "avery")
    page.fill("[name=password]", PASSWORD)
    page.click("text=Create database")
    page.locator("code").inner_text()
    name = "riley" if role == "reviewer" else "pat"
    sign_in_page(page, name, add_account(app, name, role))


def reviewer_approves(page, app, doc=1):
    """The preparer cannot approve: a reviewer does, and the preparer's page then shows the approved form."""
    review.approve_doc(app.state.vault, "riley", doc)
    page.reload()
    page.wait_for_selector(".pill.approved")


@pytest.fixture
def stack(settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box2_federal_withheld": "9.99"}}])
    server, app = serve(settings, model)
    yield server, app, w2
    stop(server, app, model)


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_preparer_sets_up_signs_in_drops_a_form_reviews_it_by_keyboard_and_copies_a_field(stack, tmp_path):
    server, app, w2 = stack
    truth = w2["truth"]
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 900}, permissions=["clipboard-read", "clipboard-write"], base_url=server.url)
        page = ctx.new_page()

        # first-time setup, then enrol the authenticator and sign in
        page.goto("/")
        assert page.url.endswith("/setup")
        page.fill("[name=passphrase]", PASSPHRASE)
        page.fill("[name=passphrase2]", PASSPHRASE)
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.click("text=Create database")
        secret = page.locator("code").inner_text().strip()
        shot(page, "01-enroll")
        page.click("text=Continue")
        assert page.url.endswith("/login")
        assert secret
        sign_in_page(page, "pat", add_account(app, "pat", "preparer"))
        page.wait_for_selector("#drop")
        shot(page, "02-clients")

        # drop a document for a new client
        page.fill("#newclient", "Pat Example")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/client/1")
        page.get_by_role("link", name="Review").click()

        # review by keyboard: the image is beside the fields and the flagged field is current with its box outlined
        page.wait_for_selector(".field.current")
        assert page.locator("#pages img").is_visible()
        current = page.locator(".field.current")
        assert current.get_attribute("data-path") == "box2_federal_withheld" and current.get_attribute("data-needs") == "1"
        assert page.locator(".outline.now").is_visible()
        shot(page, "03-review-flagged")

        # Enter confirms the current flagged field
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("All flagged fields confirmed")
        # fix a field by keyboard: F opens it with its text selected
        page.locator(".field[data-path=employer_name]").focus()
        page.keyboard.press("f")
        page.keyboard.type("Corrected Employer LLC")
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("Saved the correction")
        shot(page, "04-review-corrected")
        # a preparer cannot approve; the reviewer does, and the page then shows the approved form
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("A reviewer approves this form")
        review.approve_doc(app.state.vault, "riley", 1)
        page.reload()
        page.wait_for_selector(".pill.approved")
        shot(page, "05-approved")

        audit = [(r["preparer"], r["action"], r["path"]) for r in app.state.vault.q("SELECT * FROM audit WHERE action LIKE '%field' OR action LIKE '%document'")]
        assert ("pat", "confirm_field", "box2_federal_withheld") in audit and ("pat", "correct_field", "employer_name") in audit
        assert audit.count(("riley", "approve_field", "employer_name")) == 1 and ("riley", "approve_document", None) in audit
        assert app.state.vault.one("SELECT value_final FROM fields WHERE path='employer_name'")["value_final"] == "Corrected Employer LLC"

        # hand-off: the entry sheet in a chosen screen order, one click copies a field
        page.goto("/client/1/handoff?software=lacerte")
        first = page.locator("tr.sheetrow").first
        assert first.locator("td").nth(1).inner_text().startswith("Box a employee's social security number")
        first.locator("button.copy").click()
        assert page.evaluate("() => navigator.clipboard.readText()") == truth["employee_ssn"]
        shot(page, "06-entry-sheet")
        with page.expect_download() as d:
            page.click("text=Download PDF")
        assert Path(d.value.path()).read_bytes().startswith(b"%PDF")
        browser.close()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_approve_by_keyboard_is_refused_while_a_flagged_field_is_unconfirmed(stack):
    server, app, w2 = stack
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
        set_up_and_sign_in(page, app)
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/doc/1")
        page.wait_for_selector(".field.current")
        page.locator(".field[data-path=employee_ssn]").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("must be confirmed first")
        expect(page.locator("#approve")).to_be_disabled()
        expect(page.locator("#msg")).to_contain_text("must be confirmed first")
        assert app.state.vault.one("SELECT status FROM docs")["status"] == "review"
        browser.close()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_copy_works_on_a_plain_http_page_and_review_keys_act_only_on_field_rows(stack):
    """Copy works on a plain-http page, where the office computer has no navigator.clipboard; Escape puts back the stored value;
    Enter on a header link follows the link and does not approve the form."""
    server, app, w2 = stack
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url)
        ctx.add_init_script("""
            Object.defineProperty(navigator, 'clipboard', {value: undefined});
            const real = document.execCommand.bind(document);
            document.execCommand = c => { if (c === 'copy') window.__copied = document.activeElement.value; return real(c); };
        """)
        page = ctx.new_page()
        set_up_and_sign_in(page, app)
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/doc/1")
        page.wait_for_selector(".field.current")

        row = page.locator(".field[data-path=employer_name]")
        stored = row.locator(".val").input_value()
        row.focus()
        page.keyboard.press("f")
        page.keyboard.type("Typed then abandoned")
        page.keyboard.press("Escape")
        assert row.locator(".val").input_value() == stored

        page.locator(".bar a").first.focus()
        page.keyboard.press("Enter")
        page.wait_for_url("**/client/1")
        assert app.state.vault.one("SELECT status FROM docs")["status"] == "review"

        v = app.state.vault
        for f in v.q("SELECT * FROM fields WHERE doc_id=1"):
            if review.needs_confirm(f):
                review.confirm_field(v, "avery", 1, f["path"])
        review.approve_doc(v, "avery", 1)
        page.goto("/client/1/handoff?software=lacerte")
        first = page.locator("tr.sheetrow").first
        first.locator("button.copy").click()
        expect(first.locator("button.copy")).to_have_text("Copied")
        assert page.evaluate("() => window.__copied") == w2["truth"]["employee_ssn"]
        browser.close()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_preparer_gives_a_misread_1099_r_its_form_type_and_reviews_the_new_reading(settings, synthetic):
    r = synthetic("1099r")
    truth = r["truth"]
    model = ScriptedModel([{"form": "1099int", "truth": misread_as_1099int(truth), "read_as": {"1099r": truth}}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
            set_up_and_sign_in(page, app)
            page.fill("#newclient", "Pat Example")
            drop_and_wait_for_review(page, app, r["path"])
            page.goto("/client/1")
            page.get_by_role("link", name="Review").click()
            page.wait_for_selector(".field.current")
            expect(page.locator(".bar strong")).to_have_text("1099-INT")
            assert page.locator(".field[data-path=box1_interest_income] .val").input_value() == truth["box1_gross_distribution"]

            page.get_by_text("Not a 1099-INT?").click()
            page.get_by_label("This page is a").select_option(label="1099-R")
            page.get_by_role("button", name="Read it again as this form").click()
            expect(page.locator(".reading h2")).to_have_text("Reading this page as a 1099-R")
            shot(page, "07-reading-as-1099r")

            page.wait_for_selector(".field.current", timeout=30_000)  # the waiting page reloads itself until the fields are read
            expect(page.locator(".bar strong")).to_have_text("1099-R")
            assert page.locator(".field[data-path=box1_gross_distribution] .val").input_value() == truth["box1_gross_distribution"]
            assert page.locator(".field[data-path=box1_interest_income]").count() == 0
            shot(page, "08-reread-as-1099r")
            page.keyboard.press("Enter")
            page.wait_for_selector(".pill.approved")
            browser.close()
        v = app.state.vault
        assert [(e["preparer"], e["old"], e["new"]) for e in v.q("SELECT * FROM audit WHERE action='change_form_type'")] == [("riley", "1099int", "1099r")]
        assert v.one("SELECT value_final FROM fields WHERE path='box1_gross_distribution'")["value_final"] == truth["box1_gross_distribution"]
    finally:
        stop(server, app, model)


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_page_waiting_for_manual_entry_is_read_by_the_model_as_the_form_the_preparer_picks(settings, synthetic):
    r = synthetic("1099r")
    model = ScriptedModel([{"form": "other", "truth": {}, "read_as": {"1099r": r["truth"]}}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
            set_up_and_sign_in(page, app)
            drop_and_wait_for_review(page, app, r["path"], status="manual")
            page.goto("/doc/1")
            expect(page.locator("details#formtype")).to_have_attribute("open", "")  # the form type list is open on arrival
            page.get_by_text("Pensions, annuities and retirement plans").click()
            page.get_by_role("button", name="Read it as that form").click()
            page.wait_for_selector(".field.current", timeout=30_000)
            expect(page.locator(".bar strong")).to_have_text("1099-R")
            assert page.locator(".field[data-path=box1_gross_distribution] .val").input_value() == r["truth"]["box1_gross_distribution"]
            browser.close()
    finally:
        stop(server, app, model)


def bench_w2(tmp_path_factory, seed, doc_id, quality, reading):
    """One bench W-2 page as a file to drop, its truth, and Apple Vision's recorded reading of that page from tests/pilot/fixtures."""
    out = tmp_path_factory.mktemp(doc_id)
    row = generate.build_one(({"form_type": "w2", "layout": "w2_2026", "doc_id": doc_id, "split": "train"}, str(out), seed))
    reading = json.loads((Path(__file__).parent / "fixtures" / f"ocr_{reading}.json").read_text())
    return {"truth": json.loads((out / row["truth"]).read_text())["fields"], "path": out / row["images"][quality][0], "reading": reading}


def read_as_recorded(monkeypatch, w2):
    """The journeys about where a value is placed and which printed figure it is checked against read the page as Vision recorded it."""
    monkeypatch.setattr(ocr, "read_lines", lambda bin_dir, image, suffix=".png", reader=None: [dict(x) for x in w2["reading"]])


@pytest.fixture(scope="session")
def two_state_w2(tmp_path_factory):
    return bench_w2(tmp_path_factory, 11, "0138-w2_2026", "clean", "w2_two_states_clean")


@pytest.fixture(scope="session")
def nj_phone_w2(tmp_path_factory):
    return bench_w2(tmp_path_factory, 2026, "0105-w2_2026", "phone", "w2_nj_phone")


@pytest.fixture(scope="session")
def pa_phone_w2(tmp_path_factory):
    return bench_w2(tmp_path_factory, 2026, "0006-w2_2026", "phone", "w2_pa_phone")


def outline_on_image(page):
    """The current value's outline: its top and its left and right edges, as fractions of the page image."""
    o, img = page.locator(".pagebox .outline.now").bounding_box(), page.locator(".pagebox img").bounding_box()
    return (o["y"] - img["y"]) / img["height"], (o["x"] - img["x"]) / img["width"], (o["x"] + o["width"] - img["x"]) / img["width"]


def open_in_review_from_the_sheet(page, label, value):
    row = page.locator("tr.sheetrow", has_text=label)
    expect(row.locator("code")).to_have_text(value)
    row.locator("button.source").click()
    crop = page.locator("tr.croprow:not([hidden])")
    expect(crop.locator("img")).to_be_visible()
    crop.get_by_role("link", name="Open in review").click()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_preparer_checks_a_two_state_w2_whose_line_2_is_outlined_and_checked_on_its_own_row(settings, two_state_w2, monkeypatch):
    truth = two_state_w2["truth"]
    read_as_recorded(monkeypatch, two_state_w2)
    assert (truth["state1_code"], truth["box16_state1_wages"], truth["state2_code"], truth["box16_state2_wages"], truth["box17_state2_tax"]) == \
        ("OH", "38,078.62", "TX", "7,615.72", "304.63")
    model = ScriptedModel([{"form": "w2", "truth": {**truth, "box17_state2_tax": "304.68"}}])  # both reads miss one digit of box 17, line 2
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
            set_up_and_sign_in(page, app, "preparer")
            drop_and_wait_for_review(page, app, two_state_w2["path"])
            page.goto("/client/1")
            page.get_by_role("link", name="Review").click()
            page.wait_for_selector(".field.current")

            # line 2 of box 16 matches its own printed row, so it carries no flag
            wages2, tax2 = page.locator(".field[data-path=box16_state2_wages]"), page.locator(".field[data-path=box17_state2_tax]")
            expect(wages2.locator(".flag")).to_have_count(0)
            assert wages2.get_attribute("data-match") == "found"
            # the misread line 2 of box 17 is flagged against line 2's printed figure, and that is the figure Use the printed text saves
            expect(tax2.locator(".flag")).to_have_text("the printed text reads 304.63, not 304.68")
            tax2.focus()
            shot(page, "09-two-state-line-2-flagged")
            tax2.locator("button.useprinted").click()
            expect(page.locator("#msg")).to_contain_text("Used the printed text")
            expect(tax2.locator(".val")).to_have_value("304.63")
            reviewer_approves(page, app)

            # from the entry sheet's Source crop, Open in review shows line 2 of box 16 outlined below line 1's figure, in the same column
            page.goto("/client/1/handoff?software=lacerte")
            open_in_review_from_the_sheet(page, "Box 16 state wages, line 2", "7,615.72")
            page.wait_for_selector(".field.current[data-path=box16_state2_wages]")
            shot(page, "10-two-state-line-2-source")
            top2, left2, right2 = outline_on_image(page)
            page.locator(".field[data-path=box16_state1_wages]").focus()
            top1, left1, right1 = outline_on_image(page)
            assert top2 > top1 + 0.03 and left2 < right1 and left1 < right2, ((top1, left1, right1), (top2, left2, right2))
            browser.close()
        v = app.state.vault
        assert {r["path"]: r["value_final"] for r in v.q("SELECT * FROM fields WHERE path IN ('box16_state2_wages', 'box17_state2_tax')")} == \
            {"box16_state2_wages": "7,615.72", "box17_state2_tax": "304.63"}
    finally:
        stop(server, app, model)


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_reviewer_approves_a_phone_photo_of_a_w2_whose_box_17_is_checked_against_its_own_figure_not_box_16s(settings, nj_phone_w2, monkeypatch):
    truth = nj_phone_w2["truth"]
    read_as_recorded(monkeypatch, nj_phone_w2)
    assert (truth["state1_code"], truth["box16_state1_wages"], truth["box17_state1_tax"]) == ("NJ", "40,791.10", "1,951.84")
    model = ScriptedModel([{"form": "w2", "truth": truth}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
            set_up_and_sign_in(page, app)
            drop_and_wait_for_review(page, app, nj_phone_w2["path"])
            page.goto("/client/1")
            page.get_by_role("link", name="Review").click()
            page.wait_for_selector(".field.current")

            # box 17 matches its own printed figure, not box 16's figure beside its label, so nothing is flagged and approval goes straight through
            wages, tax = page.locator(".field[data-path=box16_state1_wages]"), page.locator(".field[data-path=box17_state1_tax]")
            expect(tax.locator(".flag")).to_have_count(0)
            assert (wages.get_attribute("data-match"), tax.get_attribute("data-match")) == ("found", "found")
            tax.focus()
            shot(page, "11-phone-box-17-found")
            page.click("#approve")
            page.wait_for_selector(".pill.approved")

            # from the entry sheet's Source crop, Open in review shows box 17 outlined on its own figure: on box 16's row, to the right of box 16's outline
            page.goto("/client/1/handoff?software=lacerte")
            open_in_review_from_the_sheet(page, "Box 17 state income tax, line 1", "1,951.84")
            page.wait_for_selector(".field.current[data-path=box17_state1_tax]")
            shot(page, "12-phone-box-17-source")
            top17, left17, right17 = outline_on_image(page)
            page.locator(".field[data-path=box16_state1_wages]").focus()
            top16, left16, right16 = outline_on_image(page)
            assert left17 > right16 and abs(top17 - top16) < 0.02, ((top16, left16, right16), (top17, left17, right17))
            browser.close()
        assert app.state.vault.one("SELECT value_final FROM fields WHERE path='box17_state1_tax'")["value_final"] == "1,951.84"
    finally:
        stop(server, app, model)


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_a_preparer_finds_box_20_outlined_in_box_20_where_it_prints_a_shortened_city_uses_the_printed_text_and_is_led_back_to_it(settings, pa_phone_w2, monkeypatch):
    truth = pa_phone_w2["truth"]
    read_as_recorded(monkeypatch, pa_phone_w2)
    assert (truth["employer_city"], truth["employee_city"], truth["box20_locality1"]) == ("Pittsburgh", "Pittsburgh", "PITTSBURGH")
    model = ScriptedModel([{"form": "w2", "truth": truth}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_context(viewport={"width": 1400, "height": 900}, base_url=server.url).new_page()
            set_up_and_sign_in(page, app, "preparer")
            drop_and_wait_for_review(page, app, pa_phone_w2["path"])
            page.goto("/client/1")
            page.get_by_role("link", name="Review").click()
            page.wait_for_selector(".field.current")

            # box 20 is too narrow for PITTSBURGH; it sits right of box 19 on the same row, and both address blocks lie left of it
            box20 = page.locator(".field[data-path=box20_locality1]")
            expect(box20.locator(".flag")).to_have_text("the printed text reads PITTSBURG, not PITTSBURGH")
            outlines = {}
            for path in ("employer_city", "employee_city", "box19_local1_tax", "box20_locality1"):
                page.locator(f".field[data-path={path}]").focus()
                outlines[path] = outline_on_image(page)
            top20, left20, _ = outlines["box20_locality1"]
            top19, left19, _ = outlines["box19_local1_tax"]
            assert left20 > left19 and abs(top20 - top19) < 0.02, outlines
            assert all(left20 > right for _, _, right in (outlines["employer_city"], outlines["employee_city"])), outlines
            shot(page, "13-box-20-shortened-city")

            box20.locator("button.useprinted").click()
            expect(page.locator("#msg")).to_contain_text("Used the printed text")
            expect(box20.locator(".val")).to_have_value("PITTSBURG")
            reviewer_approves(page, app)

            page.goto("/client/1/handoff?software=lacerte")
            open_in_review_from_the_sheet(page, "Box 20 locality name, line 1", "PITTSBURG")
            page.wait_for_selector(".field.current[data-path=box20_locality1]")
            assert outline_on_image(page) == pytest.approx(outlines["box20_locality1"], abs=0.002)
            browser.close()
        assert app.state.vault.one("SELECT value_final FROM fields WHERE path='box20_locality1'")["value_final"] == "PITTSBURG"
    finally:
        stop(server, app, model)
