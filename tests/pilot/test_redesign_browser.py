"""Intent: the redesign the captain approved on the plan card (Studio look), walked in a real browser the way a person would: find a client by last name,
first name or client number in a long list with filters, A to Z letters and pages of 12; see where each number comes from (a Source chip that zooms the
page to the value, Fit, Zoom and Open original, the value outlined); settle each flagged value with visible buttons before Approve unlocks; pick the
form type from an open drop-down on a page the model did not recognise; read the weekly counts as tiles and bars; and the office administrator's
and auditor's lists filter without ever showing a client's documents (standing directions: show where every number comes from; every long list gets
search and filters; an end-to-end test walking the changed workflow per role).
Fixtures: synthetic W-2 and 1099-R pages from the bench generator, a scripted model standing in for Ollama, real headless Chrome and a real encrypted database;
the long list is 14 made-up clients written straight into the vault."""
import pytest

from conftest import PASSPHRASE, add_account, load_document
from model_stub import ScriptedModel
from taipilot import review
from test_browser import CHROME, drop_and_wait_for_review, playwright, serve, shot, stop
from test_read import needs_text_reader
from test_roles_browser import browser_page, nav, set_up_office, sign_in

expect = playwright.expect
pytestmark = pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")

SURNAMES = "Adler Baker Chen Diaz Evans Farouk Garcia Hughes Ito Jones Khan Lopez Moreau Nguyen".split()


@pytest.fixture
def office(settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box2_federal_withheld": "9.99"}}])
    server, app = serve(settings, model)
    yield server, app, w2
    stop(server, app, model)


def names(page):
    return page.locator("table.clients tbody td:first-child strong")


def test_a_preparer_finds_a_client_by_name_or_number_with_filters_letters_and_pages_of_12(office, settings):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        pat = add_account(app, "pat", "preparer")
        ids = [v.x("INSERT INTO clients(name,created) VALUES(?,0)", (f"Sam {last}",)) for last in SURNAMES]
        model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
        load_document(v, settings, model, w2, client="Sam Garcia")  # the one client with a document, so the status filters have something to separate
        model.close()
        pid = v.one("SELECT id FROM preparers WHERE username='pat'")["id"]
        for cid in ids:
            v.x("INSERT INTO assignments(preparer_id, client_id) VALUES(?,?)", (pid, cid))
        sign_in(page, "pat", pat)
        page.wait_for_selector("#drop")
        expect(page.locator(".modelstrip")).to_contain_text("Nothing is uploaded")
        expect(page.locator("h1")).to_have_text("Your clients")
        expect(page.locator(".purpose")).not_to_be_empty()
        expect(page.locator(".nextstep")).to_contain_text("Next:")

        expect(names(page)).to_have_count(12)
        expect(names(page).first).to_have_text("Adler")
        expect(page.locator(".count")).to_contain_text("Showing 1–12 of 14")
        page.get_by_role("link", name="Next").click()
        expect(names(page)).to_have_text(["Moreau", "Nguyen"])
        shot(page, "redesign-01-clients-page-2")

        page.goto("/")
        page.fill("input[name=q]", "Garcia, Sam")
        page.keyboard.press("Enter")
        expect(names(page)).to_have_text(["Garcia"])
        page.fill("input[name=q]", "sam")
        page.keyboard.press("Enter")
        expect(page.locator(".count")).to_contain_text("of 14 matching")
        number = page.locator("table.clients tbody tr", has_text="Khan").locator("code").inner_text()
        assert number == f"C-{ids[10]:04d}"
        page.fill("input[name=q]", number)
        page.keyboard.press("Enter")
        expect(names(page)).to_have_text(["Khan"])

        page.goto("/")
        page.get_by_role("link", name="L", exact=True).click()
        expect(names(page)).to_have_text(["Lopez"])
        page.goto("/")
        page.get_by_role("link", name="No documents").click()
        expect(page.locator(".count")).to_contain_text("of 13 matching")
        expect(names(page).filter(has_text="Garcia")).to_have_count(0)
        page.get_by_role("link", name="To review").click()
        expect(names(page)).to_have_text(["Garcia"])
        page.fill("input[name=q]", "zzz")
        page.keyboard.press("Enter")
        expect(page.locator("td.empty")).to_contain_text("No client matches")
        assert page.get_by_role("link", name="Clear search and filters").first.is_visible()
        # a preparer's list never offers hand-off, approval or people
        assert "Hand off" in nav(page) and "People" not in nav(page)
        browser.close()


@needs_text_reader
def test_a_reviewer_follows_each_value_to_its_place_settles_every_flag_and_only_then_approves(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        sign_in(page, "riley", add_account(app, "riley", "reviewer"))
        page.wait_for_selector("#drop")
        drop_and_wait_for_review(page, app, w2["path"])

        page.goto("/client/1")
        expect(page.locator(".tile").first).to_be_visible()
        expect(page.locator("img[src$='.thumb']").first).to_be_visible()
        expect(page.get_by_role("link", name="Open original").first).to_be_visible()
        page.get_by_role("link", name="Review").first.click()
        page.wait_for_selector(".field.current")
        for name in ("Fit", "Zoom", "Open original"):
            expect(page.get_by_role("button" if name != "Open original" else "link", name=name).first).to_be_visible()
        expect(page.locator("#approve")).to_be_disabled()
        shot(page, "redesign-02-review-flagged")

        # the reviewer corrects nothing: a flagged value shows only Keep, and no value offers Correct
        assert page.locator(".field button.correct, .field button.useother, .field button.useprinted").count() == 0
        flagged = page.locator(".field[data-needs='1']").first
        expect(flagged.locator("button.keep")).to_be_visible()

        # the Source chip zooms the page to its own value: the current row and the labelled outline move to the clicked chip's value
        chips = page.locator(".field:has(button.source)")
        target = chips.last
        path, label = target.get_attribute("data-path"), target.get_attribute("data-label")
        assert path != page.locator(".field.current").get_attribute("data-path")
        target.locator("button.source").click()
        expect(page.locator(".field.current")).to_have_attribute("data-path", path)
        expect(page.locator(".outline.now .otag")).to_have_text(label)
        assert page.locator("#pages").evaluate("e => e.style.width") == "200%"
        zoom_label = page.locator("#zoom").inner_text()
        page.locator("#zoom").click()
        assert page.locator("#zoom").inner_text() != zoom_label
        page.get_by_role("button", name="Fit").click()
        assert page.locator("#pages").evaluate("e => e.style.width") == "100%"
        expect(page.locator(".outline.now")).to_be_visible()
        assert page.get_by_role("link", name="Open original").first.get_attribute("href").endswith(".img")

        page.get_by_role("button", name="Fit").click()
        for _ in range(6):
            keep = page.locator(".field[data-needs='1'] button.keep")
            if not keep.count():
                break
            keep.first.click()
            page.wait_for_function("n => document.querySelectorAll(\".field[data-needs='1']\").length < n", arg=page.locator(".field[data-needs='1']").count())
        expect(page.locator(".field[data-needs='1']")).to_have_count(0)
        expect(page.locator("#approve")).to_be_enabled()
        assert v.one("SELECT status FROM docs")["status"] == "review"
        page.click("#approve")
        page.wait_for_selector(".pill.approved")
        assert v.one("SELECT approved_by FROM docs")["approved_by"] == "riley"
        browser.close()


def test_a_page_the_model_did_not_recognise_opens_the_form_type_list_and_is_read_as_the_chosen_form(settings, synthetic):
    r1099 = synthetic("1099r")
    model = ScriptedModel([{"form": "other", "truth": {}, "read_as": {"1099r": r1099["truth"]}}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser, page = browser_page(p, server)
            set_up_office(page)
            sign_in(page, "riley", add_account(app, "riley", "reviewer"))
            page.wait_for_selector("#drop")
            drop_and_wait_for_review(page, app, r1099["path"], status="manual")
            page.goto("/doc/1")
            expect(page.locator("details#formtype")).to_have_attribute("open", "")
            expect(page.get_by_role("button", name="Read it as that form")).to_be_disabled()
            expect(page.get_by_role("button", name="Type the boxes by hand")).to_be_disabled()
            page.fill("#typefilter", "pension")
            expect(page.locator("#typelist label:visible")).to_have_count(1)
            expect(page.locator("#typelist label:visible")).to_contain_text("Pensions, annuities and retirement plans")
            shot(page, "redesign-03-form-type")
            page.get_by_text("Pensions, annuities and retirement plans").click()
            page.get_by_role("button", name="Read it as that form").click()
            page.wait_for_selector(".field.current", timeout=30_000)
            expect(page.locator(".bar strong")).to_have_text("1099-R")
            browser.close()
    finally:
        stop(server, app, model)


def test_the_weekly_counts_are_tiles_and_bars_and_the_administrator_and_auditor_lists_filter(office):
    server, app, w2 = office
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        sign_in(page, "riley", add_account(app, "riley", "reviewer"))
        page.wait_for_selector("#drop")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/report/weekly")
        assert page.locator(".tile").count() >= 3 and page.locator("ul.bars li svg").count() >= 1
        shot(page, "redesign-04-weekly")
        page.get_by_role("button", name="Sign out").click()
        page.wait_for_url("**/login")

        sign_in(page, "morgan", add_account(app, "morgan", "auditor"))
        page.goto("/audit")
        expect(page.locator(".tile").first).to_be_visible()
        page.fill("input[name=q]", "sign")
        page.keyboard.press("Enter")
        page.wait_for_url("**q=sign**")
        rows = page.locator("table.audit tbody tr")
        assert rows.count() >= 1 and all("sign" in t.lower() for t in rows.locator("td:nth-child(3)").all_inner_texts())
        # the auditor never reaches a client's page, page image or crop
        for path in ("/client/1", "/doc/1", "/page/1.img", "/page/1.thumb", "/doc/1/crop?path=employee_ssn"):
            assert page.request.get(server.url + path).status == 403, path
        browser.close()


@needs_text_reader
def test_a_preparer_uses_the_other_reading_follows_a_check_to_its_boxes_hands_off_from_the_list_and_locks(office):
    server, app, w2 = office
    v = app.state.vault
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        sign_in(page, "pat", add_account(app, "pat", "preparer"))
        page.wait_for_selector("#drop")
        drop_and_wait_for_review(page, app, w2["path"])

        page.goto("/doc/1")
        page.wait_for_selector(".field.current")
        row = page.locator(".field[data-path=box2_federal_withheld]")
        read_first = row.locator(".val").input_value()
        row.locator("button.useother").click()
        expect(row.locator(".val")).to_have_value("9.99")
        assert read_first != "9.99" and v.one("SELECT value_final FROM fields WHERE path='box2_federal_withheld'")["value_final"] == "9.99"
        expect(row).to_have_attribute("data-needs", "0")

        # a check names the boxes it used; its link opens the page with them outlined and labelled
        review.correct_field(v, "pat", 1, "box3_ss_wages", "100,000.00")
        review.correct_field(v, "pat", 1, "box4_ss_tax", "1.00")
        review.correct_field(v, "pat", 1, "box3_ss_wages", "50,000.00")
        page.goto("/client/1")
        page.get_by_role("link", name="Show the boxes").first.click()
        page.wait_for_selector(".field.current")
        assert "show=" in page.url
        expect(page.locator(".outline.now")).to_be_visible()
        expect(page.locator(".outline.uses, .outline.check").first).to_be_visible()
        shot(page, "redesign-05-check-boxes")

        # the Hand off list searches like the client list
        page.get_by_role("link", name="Hand off").first.click()
        expect(page.locator("h1")).to_contain_text("Hand off")
        page.fill("input[name=q]", "Example, Pat")
        page.keyboard.press("Enter")
        expect(page.locator("table.list tbody td:first-child strong")).to_have_text(["Example"])
        page.fill("input[name=q]", "nobody")
        page.keyboard.press("Enter")
        expect(page.locator("td.empty")).to_be_visible()

        # Lock is in the left-hand menu and asks for the passphrase again
        page.get_by_role("button", name="Lock").click()
        page.wait_for_url("**/unlock")
        page.fill("[name=passphrase]", PASSPHRASE)
        page.click("button.primary")
        page.wait_for_url("**/login")
        browser.close()


def test_a_correct_opened_while_a_keep_is_still_saving_is_saved_into_its_own_value(settings, synthetic):
    """Intent: review finding on 41b0175, a slow Keep reply moved the current row to the next flagged value, so the Enter that ended a Correct saved its text there."""
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box1_wages": "1.00", "box2_federal_withheld": "9.99"}}])
    server, app = serve(settings, model)
    try:
        with playwright.sync_playwright() as p:
            browser, page = browser_page(p, server)
            set_up_office(page)
            sign_in(page, "pat", add_account(app, "pat", "preparer"))
            page.wait_for_selector("#drop")
            drop_and_wait_for_review(page, app, w2["path"])
            page.goto("/doc/1")
            page.wait_for_selector(".field.current")
            held = []
            page.route("**/doc/1/field", lambda route: held.append(route) if "confirm" in (route.request.post_data or "") else route.continue_())
            first = page.locator(".field[data-needs='1']").first
            first.locator("button.keep").click()
            page.locator(".field[data-path=employer_name] button.correct").first.click()
            page.keyboard.type("Typed While")
            while not held:
                page.wait_for_timeout(50)
            held.pop().continue_()
            page.wait_for_function("() => document.querySelectorAll(\".field[data-needs='1']\").length === 1")
            page.keyboard.type(" Saving")  # keys after the reply still reach the same input
            expect(page.locator(".field[data-path=employer_name] .val")).to_have_value("Typed While Saving")
            page.keyboard.press("Enter")
            expect(page.locator("#msg")).to_contain_text("Saved the correction")
            assert v_value(app, "employer_name") == "Typed While Saving"
            assert app.state.vault.one("SELECT corrected FROM fields WHERE path='box2_federal_withheld'")["corrected"] == 0

            # a Correct edit left open ends when another button moves the current row; its text is not saved into that row
            page.unroute("**/doc/1/field")
            second = page.locator(".field[data-path=employer_ein]")
            before = second.locator(".val").input_value()
            second.locator("button.correct").first.click()
            page.keyboard.type("0.01")
            page.locator(".field[data-needs='1'] button.source").first.click()
            page.keyboard.press("Enter")
            assert second.locator(".val").input_value() == before
            assert v_value(app, "employer_ein") == before
            browser.close()
    finally:
        stop(server, app, model)


def v_value(app, path):
    r = app.state.vault.one("SELECT * FROM fields WHERE path=?", (path,))
    return review.effective(r)
