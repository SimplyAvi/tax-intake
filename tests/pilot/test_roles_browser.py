"""Intent: the tax-roles plan the captain approved, walked in a real browser the way each person would use it (standing direction: an end-to-end test
that walks the workflow start to finish), one journey per role: the office administrator sets up, adds a preparer, reviewer and auditor and
assigns clients but cannot open a document; the preparer adds and checks a document but cannot approve; the reviewer approves, hands off and
follows a number back to its place on the page; the auditor reads the log with no values in it. Also the captain's request that each number can be
checked against its source (the hand-off sheet's Source link opens the page with the number's box outlined) and that sign-in is its own
friendly page.
Fixtures: a synthetic W-2 from the bench generator, a scripted model standing in for Ollama, real headless Chrome, a real server socket and a real encrypted database."""
import re

import pyotp
import pytest

from conftest import PASSPHRASE, PASSWORD, add_account
from test_browser import CHROME, drop_and_wait_for_review, playwright, serve, shot, stop
from model_stub import ScriptedModel

expect = playwright.expect
pytestmark = pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")


@pytest.fixture
def office(settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    server, app = serve(settings, model)
    yield server, app, w2
    stop(server, app, model)


def browser_page(p, server):
    browser = p.chromium.launch(channel="chrome", headless=True)
    return browser, browser.new_context(viewport={"width": 1280, "height": 860}, base_url=server.url).new_page()


def sign_in(page, username, secret):
    page.goto("/login")
    page.fill("[name=username]", username)
    page.fill("[name=password]", PASSWORD)
    page.fill("[name=code]", pyotp.TOTP(secret).now())
    page.click("button.primary")


def sign_out(page):
    page.click("text=Sign out")
    page.wait_for_url("**/login")


def set_up_office(page):
    page.goto("/")
    page.fill("[name=passphrase]", PASSPHRASE)
    page.fill("[name=passphrase2]", PASSPHRASE)
    page.fill("[name=username]", "dana")
    page.fill("[name=password]", PASSWORD)
    page.click("button.primary")
    secret = page.locator("code").inner_text().strip()
    page.click("a.primary")
    return secret


def nav(page):
    return page.locator("aside.side nav").inner_text()


def test_the_office_administrator_adds_people_chooses_their_clients_and_cannot_open_a_document(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        secret = set_up_office(page)
        sign_in(page, "dana", secret)
        page.wait_for_url("**/admin")
        expect(page.locator("h1")).to_have_text("People")
        assert "People" in nav(page) and "Audit log" in nav(page) and "Clients" not in nav(page)
        expect(page.locator(".rolepill")).to_have_text("office administrator")
        shot(page, "roles-01-people")

        for name, role in (("pat", "preparer"), ("riley", "reviewer"), ("morgan", "auditor")):
            page.fill("form[action='/admin/preparers'] [name=username]", name)
            page.fill("form[action='/admin/preparers'] [name=password]", PASSWORD)
            page.select_option("form[action='/admin/preparers'] [name=role]", role)
            page.click("text=Add person")
            page.locator("code").inner_text()
            page.goto("/admin")
        roles = {r["username"]: r["role"] for r in v.q("SELECT username, role FROM preparers")}
        assert roles == {"dana": "admin", "pat": "preparer", "riley": "reviewer", "morgan": "auditor"}

        # a client exists once someone adds a document; the administrator then chooses who may open it
        v.x("INSERT INTO clients(name,created) VALUES('Pat Example', 0)")
        row = page.locator("tr", has_text="pat").first
        row.get_by_role("link", name="0 clients, change").click()
        expect(page.locator("h1")).to_contain_text("Clients for pat")
        page.locator("label.client", has_text="Example, Pat").locator("input").check()
        shot(page, "roles-02-assign")
        page.get_by_role("button", name="Save clients").click()
        expect(page.locator("p.ok[role=status]")).to_contain_text("Saved")
        assert [r["client_id"] for r in v.q("SELECT client_id FROM assignments")] == [1]

        # no client content for the administrator, by link or by typing the address
        for path in ("/client/1", "/doc/1", "/page/1.img"):
            r = page.request.get(server.url + path)
            assert r.status == 403, path
        page.goto("/client/1")
        expect(page.locator("body")).to_have_text("Not allowed for your role")

        # the office always keeps one active administrator
        page.goto("/admin")
        row = page.locator("tr", has_text="dana").first
        row.locator("select[name=role]").select_option("preparer")
        row.get_by_role("button", name="Change").click()
        expect(page.locator("[role=alert]")).to_have_text("The office must keep one active administrator.")
        assert v.one("SELECT role FROM preparers WHERE username='dana'")["role"] == "admin"
        shot(page, "roles-03-last-admin")
        browser.close()


def test_a_preparer_adds_and_checks_a_document_but_a_reviewer_has_to_approve_it(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        secret = set_up_office(page)
        pat = add_account(app, "pat", "preparer")
        page.goto("/login")
        shot(page, "roles-04-sign-in")
        expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
        expect(page.locator(".gate-side")).to_contain_text("Add")
        page.fill("[name=password]", PASSWORD)
        page.click("button[data-show=password]")
        assert page.locator("[name=password]").get_attribute("type") == "text"
        sign_in(page, "pat", pat)
        page.wait_for_selector("#drop")
        assert "Clients" in nav(page) and "People" not in nav(page) and "Audit log" not in nav(page)
        expect(page.locator(".rolepill")).to_have_text("preparer")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/client/1")
        page.get_by_role("link", name="Review").click()
        page.wait_for_selector(".field.current")
        expect(page.locator("#approve")).to_have_count(0)
        expect(page.locator(".actions")).to_contain_text("A reviewer approves this form")
        page.locator(".field[data-path=employer_name]").focus()
        page.keyboard.press("f")
        page.keyboard.type("Pat Corrected LLC")
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("Saved the correction")
        shot(page, "roles-05-preparer-review")
        page.locator(".field[data-path=employer_name]").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("A reviewer approves this form")
        assert v.one("SELECT status FROM docs")["status"] == "review"
        assert page.request.post(server.url + "/doc/1/approve", headers={"x-csrf": page.locator("meta[name=csrf]").get_attribute("content")}).status == 403
        assert v.one("SELECT status FROM docs")["status"] == "review"
        # another client's address looks like an address that does not exist
        assert page.request.get(server.url + "/client/2").status == 404
        browser.close()


def test_a_reviewer_approves_hands_off_and_follows_a_number_back_to_its_place_on_the_page(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        sign_in(page, "riley", add_account(app, "riley", "reviewer"))
        page.wait_for_selector("#drop")
        expect(page.locator(".rolepill")).to_have_text("reviewer")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/doc/1")
        page.wait_for_selector(".field.current")
        expect(page.locator("#approve")).to_be_visible()
        page.click("#approve")
        page.wait_for_selector(".pill.approved")
        assert v.one("SELECT approved_by FROM docs")["approved_by"] == "riley"

        page.goto("/client/1/handoff?software=lacerte")
        row = page.locator("tr.sheetrow", has_text="Box 1 wages")
        # Source opens a crop of the value's page when the on-device text reader placed the box (it can fail to build or run), else it opens the page itself.
        crop = row.locator("button.source")
        if crop.count():
            crop.click()
            expect(page.locator("tr.croprow:not([hidden]) img")).to_be_visible()
            expect(page.locator("tr.croprow:not([hidden]) a", has_text="Open original")).to_be_visible()
            page.locator("tr.croprow:not([hidden]) a", has_text="Open in review").click()
        else:
            row.locator("a.source").click()
        page.wait_for_selector(".field.current")
        assert re.search(r"box1_wages", page.url) and page.locator(".field.current").get_attribute("data-path") == "box1_wages"
        located = page.locator(".field.current").get_attribute("data-bbox")
        expect(page.locator(".outline.now")).to_be_visible() if located else expect(page.locator(".outline")).to_have_count(0)
        shot(page, "roles-06-source-link")
        reads = [(r["action"], r["path"]) for r in v.q("SELECT action, path FROM audit WHERE preparer='riley' AND action LIKE 'read_%' OR action='export'")]
        assert ("read_handoff", None) in reads and ("read_fields", None) in reads and any(a == "read_image" for a, _ in reads)
        browser.close()


def test_an_auditor_reads_the_log_with_no_values_in_it_and_opens_no_client_page(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        sign_in(page, "riley", add_account(app, "riley", "reviewer"))
        page.wait_for_selector("#drop")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/doc/1")
        page.wait_for_selector(".field.current")
        page.locator(".field[data-path=employer_name]").focus()
        page.keyboard.press("f")
        page.keyboard.type("Typed Secret Employer")
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("Saved the correction")
        sign_out(page)

        sign_in(page, "morgan", add_account(app, "morgan", "auditor"))
        page.wait_for_url("**/audit")
        assert [w for w in nav(page).split() if w.isalpha()] == ["Weekly", "counts", "Audit", "log"]  # the nav icons are not links people read
        expect(page.locator(".rolepill")).to_have_text("auditor")
        expect(page.locator("main")).to_contain_text("correct_field")
        expect(page.locator("main")).to_contain_text("withheld")
        expect(page.locator("main")).to_contain_text("read_image")
        assert "Typed Secret Employer" not in page.locator("main").inner_text() and "intact" in page.locator("main").inner_text()
        shot(page, "roles-07-audit")
        page.select_option("select[name=action]", "read_image")  # choosing an action filters at once
        page.wait_for_url("**action=read_image**")
        assert page.locator("table.audit tbody tr").count() >= 1 and page.locator("table.audit tbody tr td:nth-child(3)").all_inner_texts() == ["read_image"] * page.locator("table.audit tbody tr").count()
        for path in ("/client/1", "/doc/1", "/admin", "/admin/settings"):
            assert page.request.get(server.url + path).status == 403, path
        browser.close()
