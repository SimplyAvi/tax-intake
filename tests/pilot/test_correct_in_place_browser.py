"""Intent: the captain's ask that a preparer can double-click a flagged value to overwrite it while preparing, staying on the same form, with the
outline back to the source page kept and the model's original value and who changed it, and when, kept for the reviewer; an approved form stays
as approved. Walked in a real browser the way the preparer and then the reviewer use it (standing direction: an end-to-end test that walks the
workflow start to finish).
Fixtures: a synthetic W-2 from the bench generator, a scripted model standing in for Ollama whose second read of box 2 differs (so box 2 is
flagged), real headless Chrome, a real server socket and a real encrypted database."""
import time

import pytest

from conftest import add_account, assign
from model_stub import ScriptedModel
from test_browser import CHROME, drop_and_wait_for_review, outline_on_image, playwright, serve, shot, stop
from test_roles_browser import browser_page, set_up_office, sign_in

expect = playwright.expect
pytestmark = pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
BOX2 = ".field[data-path=box2_federal_withheld]"


@pytest.fixture
def office(settings, synthetic):
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"], "b_changes": {"box2_federal_withheld": "9.99"}}])
    server, app = serve(settings, model)
    yield server, app, w2
    stop(server, app, model)


def test_a_preparer_double_clicks_a_flagged_value_to_correct_it_in_place_and_the_reviewer_sees_who_changed_it(office):
    server, app, w2 = office
    v, read = app.state.vault, w2["truth"]["box2_federal_withheld"]
    with playwright.sync_playwright() as p:
        browser, page = browser_page(p, server)
        set_up_office(page)
        pat, riley = add_account(app, "pat", "preparer"), add_account(app, "riley", "reviewer")

        # the preparer adds a W-2 and opens it: box 2 is flagged, current and outlined on the page
        sign_in(page, "pat", pat)
        page.wait_for_selector("#drop")
        drop_and_wait_for_review(page, app, w2["path"])
        page.goto("/client/1")
        page.get_by_role("link", name="Review").click()
        page.wait_for_selector(f".field.current{BOX2}")
        row, url = page.locator(BOX2), page.url
        expect(row.locator(".val")).to_have_value(read)
        assert row.get_attribute("data-needs") == "1"
        place = outline_on_image(page)

        # a double-click opens the value for typing with its text selected, and says how to save
        row.locator(".val").dblclick()
        expect(row.locator(".val")).to_be_editable()
        expect(row.locator(".val")).to_be_focused()
        assert row.locator(".val").evaluate("e => [e.selectionStart, e.selectionEnd]") == [0, len(read)]
        expect(page.locator("#msg")).to_contain_text("Enter saves it")
        page.keyboard.type("1,234.56")
        shot(page, "correct-in-place-01-typing")
        page.keyboard.press("Enter")
        expect(page.locator("#msg")).to_contain_text("Saved the correction")

        # still the same form and the same row, outlined where box 2 is printed, its flag settled, and the change named
        assert page.url == url
        expect(page.locator(".field.current")).to_have_attribute("data-path", "box2_federal_withheld")
        expect(row.locator(".val")).to_have_value("1,234.56")
        expect(row.locator(".val")).not_to_be_editable()
        assert row.get_attribute("data-needs") == "0"
        expect(row.locator("button.source")).to_be_visible()
        assert outline_on_image(page) == place
        expect(row.locator(".changed")).to_have_text(f"Changed by pat on {row.locator('.changed time').inner_text()}. The model read {read} and 9.99.")
        expect(page.locator("#counts")).not_to_contain_text("need you")
        shot(page, "correct-in-place-02-saved")
        page.context.close()

        # the reviewer opens the same form and sees who changed box 2, when, and the model's two readings
        assign(app, "riley", 1)
        page = browser.new_context(viewport={"width": 1280, "height": 860}, base_url=server.url).new_page()
        sign_in(page, "riley", riley)
        page.wait_for_selector("#drop")
        page.goto(f"{url}?field=box2_federal_withheld")
        row = page.locator(BOX2)
        expect(row.locator(".changed strong")).to_have_text("pat")
        expect(row.locator(".changed code")).to_have_text([read, "9.99"])
        entry = v.one("SELECT preparer, ts, old, new FROM audit WHERE action='correct_field'")
        assert (entry["preparer"], entry["old"], entry["new"]) == ("pat", read, "1,234.56")
        expect(row.locator(".changed time")).to_have_attribute("datetime", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(entry["ts"])))
        shot(page, "correct-in-place-03-reviewer")

        # a reviewer's double-click opens nothing: corrections belong to the preparer, the reviewer approves and reopens
        row.locator(".val").dblclick()
        expect(row.locator(".val")).not_to_be_editable()
        expect(page.locator("#msg")).not_to_contain_text("Enter saves it")
        assert row.locator("button.correct").count() == 0
        page.click("#approve")
        page.wait_for_selector(".pill.approved")

        # on the approved form a double-click opens nothing and says how to change it; the change stays named
        row.locator(".val").dblclick()
        expect(row.locator(".val")).not_to_be_editable()
        expect(page.locator("#msg")).to_have_text("This form is approved. Press Reopen for changes to correct a value.")
        expect(row.locator(".changed strong")).to_have_text("pat")
        browser.close()
    f = v.one("SELECT value_read, value_alt, value_final FROM fields WHERE path='box2_federal_withheld'")
    assert (f["value_read"], f["value_alt"], f["value_final"]) == (read, "9.99", "1,234.56")
    assert v.one("SELECT count(*) n FROM audit WHERE action='correct_field'")["n"] == 1
