"""Intent: the captain's whole flow in a real browser, the way a preparer uses it (standing direction: an end-to-end test that walks the workflow
start to finish): first-time setup, sign in with password and one-time code, drop a document, review it by keyboard with the source box outlined,
flagged fields confirmed one by one, a correction, approval, and the entry sheet with one-click copy.
Fixtures: a synthetic W-2 from the bench generator, a scripted model standing in for Ollama, real headless Chrome, a real server socket and a real encrypted database."""
import os
import time
from pathlib import Path

import pyotp
import pytest

from conftest import LiveServer, PASSPHRASE, PASSWORD
from model_stub import ScriptedModel
from taipilot import review
from taipilot.web import create_app

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect
CHROME = Path("/Applications/Google Chrome.app")
SHOTS = os.environ.get("TAI_SHOTS")


def shot(page, name):
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


@pytest.fixture
def stack(settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box2_federal_withheld": "9.99"}}])
    settings.ollama_host = model.url
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    app.state.worker.poll = 0.2
    app.state.worker.start()
    server = LiveServer(app)
    yield server, app, w2
    server.close()
    app.state.worker.stop()
    app.state.vault.lock()
    model.close()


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
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.fill("[name=code]", pyotp.TOTP(secret).now())
        page.click("button.primary")
        page.wait_for_selector("#drop")
        shot(page, "02-clients")

        # drop a document for a new client
        page.fill("#newclient", "Pat Example")
        page.set_input_files("#pick", str(w2["path"]))
        page.wait_for_selector("#notes li")
        deadline = time.time() + 30
        while time.time() < deadline and not app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"):
            time.sleep(0.2)
        assert app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"), app.state.worker.last_error
        page.goto("/client/1")
        page.get_by_role("link", name="Review").click()

        # review by keyboard: the image is beside the fields and the flagged field is current with its box outlined
        page.wait_for_selector("tr.field.current")
        assert page.locator("#pages img").is_visible()
        current = page.locator("tr.field.current")
        assert current.get_attribute("data-path") == "box2_federal_withheld" and current.get_attribute("data-needs") == "1"
        assert page.locator(".outline").is_visible()
        shot(page, "03-review-flagged")

        # Enter confirms the current flagged field
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("All flagged fields confirmed")
        # fix a field by keyboard: F opens it with its text selected
        page.locator("tr.field[data-path=employer_name]").focus()
        page.keyboard.press("f")
        page.keyboard.type("Corrected Employer LLC")
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("Saved the correction")
        shot(page, "04-review-corrected")
        page.keyboard.press("Enter")
        page.wait_for_selector(".pill.approved")
        shot(page, "05-approved")

        audit = [(r["preparer"], r["action"], r["path"]) for r in app.state.vault.q("SELECT * FROM audit WHERE action LIKE '%field' OR action LIKE '%document'")]
        assert ("avery", "confirm_field", "box2_federal_withheld") in audit and ("avery", "correct_field", "employer_name") in audit
        assert audit.count(("avery", "approve_field", "employer_name")) == 1 and ("avery", "approve_document", None) in audit
        assert app.state.vault.one("SELECT value_final FROM fields WHERE path='employer_name'")["value_final"] == "Corrected Employer LLC"

        # hand-off: the entry sheet in a chosen screen order, one click copies a field
        page.goto("/client/1/handoff?software=lacerte")
        first = page.locator("table.sheet tr").first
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
        page.goto("/setup")
        page.fill("[name=passphrase]", PASSPHRASE)
        page.fill("[name=passphrase2]", PASSPHRASE)
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.click("text=Create database")
        secret = page.locator("code").inner_text().strip()
        page.goto("/login")
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.fill("[name=code]", pyotp.TOTP(secret).now())
        page.click("button.primary")
        page.set_input_files("#pick", str(w2["path"]))
        deadline = time.time() + 30
        while time.time() < deadline and not app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"):
            time.sleep(0.2)
        page.goto("/doc/1")
        page.wait_for_selector("tr.field.current")
        page.locator("tr.field[data-path=employee_ssn]").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("must be confirmed first")
        page.click("#approve")
        expect(page.locator("#msg")).to_contain_text("flagged field")
        assert app.state.vault.one("SELECT status FROM docs")["status"] == "review"
        browser.close()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_copy_works_on_a_plain_http_page_and_review_keys_act_only_on_field_rows(stack):
    """Review findings: the office computer reaches the page over plain http where navigator.clipboard does not exist, so Copy needs a fallback;
    Escape must put back the stored value, and Enter on a header link must follow the link, not approve."""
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
        page.goto("/setup")
        page.fill("[name=passphrase]", PASSPHRASE)
        page.fill("[name=passphrase2]", PASSPHRASE)
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.click("text=Create database")
        secret = page.locator("code").inner_text().strip()
        page.goto("/login")
        page.fill("[name=username]", "avery")
        page.fill("[name=password]", PASSWORD)
        page.fill("[name=code]", pyotp.TOTP(secret).now())
        page.click("button.primary")
        page.set_input_files("#pick", str(w2["path"]))
        deadline = time.time() + 30
        while time.time() < deadline and not app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"):
            time.sleep(0.2)
        page.goto("/doc/1")
        page.wait_for_selector("tr.field.current")

        row = page.locator("tr.field[data-path=employer_name]")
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
        first = page.locator("table.sheet tr").first
        first.locator("button.copy").click()
        expect(first.locator("button.copy")).to_have_text("Copied")
        assert page.evaluate("() => window.__copied") == w2["truth"]["employee_ssn"]
        browser.close()
