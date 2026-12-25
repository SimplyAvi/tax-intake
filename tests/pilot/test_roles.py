"""Intent: the tax-roles plan the captain approved (standing direction: administrators and users get their own roles and responsibilities, with limits on
what each can see). Each role walks its own journey against the real app and encrypted database:
- preparer: works only on clients assigned to them; another office client is indistinguishable from a client that does not exist;
- reviewer: the same, and the only role that approves or reopens a document;
- office administrator: runs accounts, roles, client assignment and settings and can read no client content;
- auditor: reads the audit log, sees no client content and no typed values;
- every read of fields, page images and hand-off sheets and every export is in the audit log; a refused request is too;
- the office keeps one active administrator; accounts made before roles existed keep working.
Fixtures: synthetic W-2s from the bench generator read by a scripted model standing in for Ollama; fake people only."""
import re

import pytest

from conftest import PASSPHRASE, add_account, assign, csrf_of, load_document, local, names_in, session_as, setup_firm, sign_in
from model_stub import ScriptedModel
from taipilot import review
from taipilot.vault import Vault

CORRECTED = "7,654.32"


@pytest.fixture
def office(app, settings, synthetic):
    """An office with its administrator, two clients (Pat Example, Sam Other) and one read W-2 each."""
    admin = local(app)
    sign_in(admin, setup_firm(admin))
    v = app.state.vault
    ids = {}
    for n, name in enumerate(("Pat Example", "Sam Other")):
        w2 = synthetic("w2", n)
        model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
        ids[name] = load_document(v, settings, model, w2, client=name, name=f"w2-{n}.png")
        model.close()
    cid = {r["name"]: r["id"] for r in v.q("SELECT id, name FROM clients")}
    page = {r["client_id"]: r["pid"] for r in v.q("SELECT f.client_id, p.id pid FROM pages p JOIN files f ON f.id=p.file_id")}
    return {"app": app, "v": v, "admin": admin, "doc": ids, "client": cid, "page": page, "png": synthetic("w2")["path"].read_bytes()}


def audit(v, action):
    return [dict(r) for r in v.q("SELECT * FROM audit WHERE action=? ORDER BY id", (action,))]


def other_client_routes(o):
    """Every route that reaches the content of Sam Other, with the method that reaches it."""
    cid, did, pid = o["client"]["Sam Other"], o["doc"]["Sam Other"], o["page"][o["client"]["Sam Other"]]
    return [("get", f"/client/{cid}"), ("get", f"/doc/{did}"), ("get", f"/page/{pid}.img"), ("get", f"/page/{pid}.thumb"), ("get", f"/doc/{did}/crop?path=employer_name"), ("get", f"/client/{cid}/handoff"),
            ("get", f"/client/{cid}/handoff.csv"), ("get", f"/client/{cid}/handoff.pdf"), ("post", f"/client/{cid}/expected"),
            ("post", f"/doc/{did}/type"), ("post", f"/file/{o['v'].one('SELECT id FROM files WHERE client_id=?', (cid,))['id']}/retry")]


def call(c, method, url, **data):
    if method == "get":
        return c.get(url)
    return c.post(url, data={"csrf": csrf_of(c), **data}, headers={"x-csrf": csrf_of(c)})


def test_a_preparer_works_on_assigned_clients_and_cannot_tell_other_clients_from_missing_ones(office):
    o, v = office, office["v"]
    pat = session_as(o["app"], "pat", "preparer", o["client"]["Pat Example"])
    home = pat.get("/")
    assert home.status_code == 200 and names_in(home.text) == ["Example, Pat"]
    mine = o["client"]["Pat Example"]
    for url in (f"/client/{mine}", f"/doc/{o['doc']['Pat Example']}", f"/page/{o['page'][mine]}.img", f"/client/{mine}/handoff", f"/client/{mine}/handoff.csv"):
        assert pat.get(url).status_code == 200, url
    field = pat.post(f"/doc/{o['doc']['Pat Example']}/field", json={"action": "correct", "path": "employer_name", "value": "Pat's Employer LLC"}, headers={"x-csrf": csrf_of(pat)})
    assert field.status_code == 200
    missing = pat.get("/client/9999")
    for method, url in other_client_routes(o):
        r = call(pat, method, url)
        assert r.status_code == 404 and r.text == missing.text, (method, url, r.status_code)
    assert len(audit(v, "access_denied")) == 1 + len(other_client_routes(o))
    assert {r["preparer"] for r in audit(v, "access_denied")} == {"pat"}
    assert v.one("SELECT value_final FROM fields WHERE doc_id=? AND path='employer_name'", (o["doc"]["Sam Other"],))["value_final"] is None


def test_a_preparer_cannot_approve_or_reopen_and_the_document_stays_as_it_was(office):
    o, v = office, office["v"]
    did = o["doc"]["Pat Example"]
    pat = session_as(o["app"], "pat", "preparer", o["client"]["Pat Example"])
    assert pat.post(f"/doc/{did}/approve", headers={"x-csrf": csrf_of(pat)}).status_code == 403
    assert v.one("SELECT status FROM docs WHERE id=?", (did,))["status"] == "review"
    review.approve_doc(v, "riley", did)
    assert pat.post(f"/doc/{did}/reopen", data={"csrf": csrf_of(pat)}).status_code == 403
    assert v.one("SELECT status FROM docs WHERE id=?", (did,))["status"] == "approved"


def test_a_preparer_uploads_only_into_their_own_clients_and_a_new_client_becomes_theirs(office):
    o, v = office, office["v"]
    pat = session_as(o["app"], "pat", "preparer", o["client"]["Pat Example"])
    def upload(**form):
        return pat.post("/upload", files=[("files", ("scan.png", o["png"], "image/png"))], data=form, headers={"x-csrf": csrf_of(pat)})
    assert upload(client_id=str(o["client"]["Sam Other"])).status_code == 404
    denied = len(audit(v, "access_denied"))
    taken = upload(new_client="Sam Other")  # the name belongs to a client that is not theirs: refused and audited, not split into a near-duplicate
    assert taken.status_code == 409 and "Ask the office administrator" in taken.json()["error"]
    assert len(audit(v, "access_denied")) == denied + 1
    assert upload().status_code == 400
    ok = upload(new_client="Lee New")
    assert ok.status_code == 200
    lee = ok.json()["client_id"]
    assert "New, Lee" in names_in(pat.get("/").text) and pat.get(f"/client/{lee}").status_code == 200
    assert v.one("SELECT count(*) n FROM files WHERE client_id=?", (o["client"]["Sam Other"],))["n"] == 1
    assert [r["client_id"] for r in audit(v, "create_client")] == [lee]
    assert upload(client_id=str(o["client"]["Pat Example"])).status_code == 200


def test_a_reviewer_cannot_correct_a_value_but_still_keeps_a_flag_and_a_preparer_can(office):
    """Standing intent: values are corrected while preparing, by the preparer; the reviewer approves and reopens."""
    o, v = office, office["v"]
    mine, did = o["client"]["Pat Example"], o["doc"]["Pat Example"]
    riley = session_as(o["app"], "riley", "reviewer", mine)
    before = v.one("SELECT value_final, corrected FROM fields WHERE doc_id=? AND path='employer_name'", (did,))
    for action in ("correct", "other", "printed"):
        r = riley.post(f"/doc/{did}/field", json={"action": action, "path": "employer_name", "value": CORRECTED}, headers={"x-csrf": csrf_of(riley)})
        assert r.status_code == 403
    assert tuple(v.one("SELECT value_final, corrected FROM fields WHERE doc_id=? AND path='employer_name'", (did,))) == tuple(before)
    assert audit(v, "correct_field") == []
    assert 'class="correct' not in riley.get(f"/doc/{did}").text
    assert riley.post(f"/doc/{did}/field", json={"action": "confirm", "path": "employer_name"}, headers={"x-csrf": csrf_of(riley)}).status_code == 200
    pat = session_as(o["app"], "pat", "preparer", mine)
    assert pat.post(f"/doc/{did}/field", json={"action": "correct", "path": "employer_name", "value": CORRECTED}, headers={"x-csrf": csrf_of(pat)}).status_code == 200
    assert [a["preparer"] for a in audit(v, "correct_field")] == ["pat"]
    assert 'class="correct' in pat.get(f"/doc/{did}").text


def test_a_reviewer_approves_and_reopens_assigned_clients_only(office):
    o, v = office, office["v"]
    mine, did = o["client"]["Pat Example"], o["doc"]["Pat Example"]
    riley = session_as(o["app"], "riley", "reviewer", mine)
    assert riley.post(f"/doc/{did}/approve", headers={"x-csrf": csrf_of(riley)}).status_code == 200
    row = v.one("SELECT status, approved_by FROM docs WHERE id=?", (did,))
    assert (row["status"], row["approved_by"]) == ("approved", "riley")
    assert riley.get(f"/client/{mine}/handoff.csv").status_code == 200
    assert riley.post(f"/doc/{did}/reopen", data={"csrf": csrf_of(riley)}).status_code == 303
    assert v.one("SELECT status FROM docs WHERE id=?", (did,))["status"] == "review"
    other = o["doc"]["Sam Other"]
    assert riley.post(f"/doc/{other}/approve", headers={"x-csrf": csrf_of(riley)}).status_code == 404
    assert v.one("SELECT status FROM docs WHERE id=?", (other,))["status"] == "review"


def test_the_office_administrator_manages_people_and_assignments_and_can_open_no_client_content(office):
    o, v, admin = office, office["v"], office["admin"]
    assert admin.get("/").headers["location"] == "/admin"
    page = admin.get("/admin")
    assert page.status_code == 200 and "Pat Example" not in page.text and "Sam Other" not in page.text
    r = admin.post("/admin/preparers", data={"username": "pat", "password": "a long preparer password", "role": "preparer", "csrf": csrf_of(admin)})
    assert r.status_code == 200
    assert admin.post("/admin/preparers", data={"username": "x", "password": "a long preparer password", "role": "owner", "csrf": csrf_of(admin)}).status_code == 400
    pid = v.one("SELECT id FROM preparers WHERE username='pat'")["id"]
    assert v.one("SELECT role FROM preparers WHERE id=?", (pid,))["role"] == "preparer"

    # assignment is the only page that names clients, and it names no documents or values
    form = admin.get(f"/admin/preparers/{pid}/clients")
    assert form.status_code == 200 and "Example, Pat" in names_in(form.text) and "box1_wages" not in form.text
    mine = o["client"]["Pat Example"]
    assert admin.post(f"/admin/preparers/{pid}/clients", data={"client": [str(mine)], "csrf": csrf_of(admin)}).status_code == 200
    pat = local(o["app"])
    sign_in(pat, v.one("SELECT totp_secret FROM preparers WHERE id=?", (pid,))["totp_secret"], "pat")
    assert names_in(pat.get("/").text) == ["Example, Pat"]
    admin.post(f"/admin/preparers/{pid}/clients", data={"csrf": csrf_of(admin)})
    assert names_in(pat.get("/").text) == [] and pat.get(f"/client/{mine}").status_code == 404
    assert [(r["action"], r["client_id"]) for r in v.q("SELECT action, client_id FROM audit WHERE action LIKE '%assign_client' ORDER BY id")] == \
        [("assign_client", mine), ("unassign_client", mine)]

    for method, url in other_client_routes(o) + [("get", f"/client/{mine}"), ("get", f"/doc/{o['doc']['Pat Example']}"), ("get", f"/page/{o['page'][mine]}.img"),
                                                   ("get", f"/client/{mine}/handoff.csv")]:
        assert call(admin, method, url).status_code == 403, (method, url)
    up = admin.post("/upload", files=[("files", ("scan.png", o["png"], "image/png"))], data={"new_client": "Admin Made"}, headers={"x-csrf": csrf_of(admin)})
    assert up.status_code == 403 and not v.q("SELECT 1 FROM clients WHERE name='Admin Made'")
    assert admin.get(f"/admin/preparers/{o['v'].one('SELECT id FROM preparers WHERE username=?', ('avery',))['id']}/clients").status_code == 404  # an administrator holds no clients
    assert admin.get("/report/weekly").status_code == 200


def test_the_audit_log_withholds_typed_values_from_the_administrator_and_the_auditor(office):
    o, v = office, office["v"]
    mine, did = o["client"]["Pat Example"], o["doc"]["Pat Example"]
    riley = session_as(o["app"], "riley", "reviewer", mine)
    review.correct_field(v, "riley", did, "employer_name", CORRECTED)
    morgan = session_as(o["app"], "morgan", "auditor")
    for who in (o["admin"], morgan):
        log = who.get("/audit")
        assert log.status_code == 200 and "correct_field" in log.text and "employer_name" in log.text and "withheld" in log.text
        assert CORRECTED not in log.text and "intact" in log.text
    assert "BROKEN" not in morgan.get("/audit").text
    assert riley.get("/audit").status_code == 403
    assert [r["preparer"] for r in audit(v, "read_audit_log")] == ["avery", "morgan", "morgan"]


def test_an_auditor_reads_the_log_and_nothing_else(office):
    o, v = office, office["v"]
    morgan = session_as(o["app"], "morgan", "auditor")
    assert morgan.get("/").headers["location"] == "/audit"
    assert morgan.get("/audit?action=sign_in").status_code == 200
    assert morgan.get("/report/weekly").status_code == 200
    before = v.one("SELECT count(*) n FROM preparers")["n"]
    forbidden = [("get", "/admin"), ("get", "/admin/settings"), ("post", "/admin/preparers"), ("post", "/admin/settings")] + [
        (m, u) for m, u in other_client_routes(o)] + [("get", f"/doc/{o['doc']['Pat Example']}"), ("post", f"/doc/{o['doc']['Pat Example']}/approve")]
    for method, url in forbidden:
        r = call(morgan, method, url, username="eve", password="a long preparer password", role="admin")
        assert r.status_code == 403, (method, url, r.status_code)
    assert morgan.post(f"/doc/{o['doc']['Pat Example']}/field", json={"action": "confirm", "path": "employer_name"}, headers={"x-csrf": csrf_of(morgan)}).status_code == 403
    assert v.one("SELECT count(*) n FROM preparers")["n"] == before
    assert v.one("SELECT status FROM docs WHERE id=?", (o["doc"]["Pat Example"],))["status"] == "review"
    assert len(audit(v, "access_denied")) == len(forbidden) + 1


def test_every_read_of_fields_images_and_hand_off_sheets_and_every_export_is_in_the_audit_log(office):
    o, v = office, office["v"]
    mine, did, pid = o["client"]["Pat Example"], o["doc"]["Pat Example"], o["page"][o["client"]["Pat Example"]]
    riley = session_as(o["app"], "riley", "reviewer", mine)
    before = v.one("SELECT max(id) n FROM audit")["n"]
    riley.get(f"/doc/{did}")
    riley.get(f"/page/{pid}.img")
    riley.get(f"/client/{mine}/handoff?software=lacerte")
    riley.get(f"/client/{mine}/handoff.csv?software=lacerte")
    riley.get(f"/client/{mine}/handoff.pdf")
    riley.get(f"/client/{mine}")  # the client's page lists documents and statuses, not field values: no read entry
    new = [(r["preparer"], r["action"], r["client_id"], r["doc_id"], r["path"], r["new"]) for r in v.q("SELECT * FROM audit WHERE id>? ORDER BY id", (before,))]
    assert new == [("riley", "read_fields", mine, did, None, None), ("riley", "read_image", mine, did, f"page {pid}", None),
                   ("riley", "read_handoff", mine, None, None, "lacerte"), ("riley", "export", mine, None, None, "csv lacerte"),
                   ("riley", "export", mine, None, None, "pdf generic")]
    assert v.audit_intact()


def test_the_office_keeps_one_active_administrator(office):
    o, v, avery = office, office["v"], office["admin"]
    me = v.one("SELECT id FROM preparers WHERE username='avery'")["id"]
    role = lambda c, pid, r: c.post(f"/admin/preparers/{pid}/role", data={"role": r, "csrf": csrf_of(c)})
    active = lambda c, pid, on: c.post(f"/admin/preparers/{pid}/active", data={"active": on, "csrf": csrf_of(c)})
    assert role(avery, me, "preparer").status_code == 400
    assert v.one("SELECT role FROM preparers WHERE id=?", (me,))["role"] == "admin"

    blake_secret = add_account(o["app"], "blake", "admin")
    bid = v.one("SELECT id FROM preparers WHERE username='blake'")["id"]
    assert active(avery, bid, "0").status_code == 303  # turning off the other administrator is fine: avery stays
    assert role(avery, me, "reviewer").status_code == 400  # the other one is off, so avery is the last active administrator
    assert active(avery, bid, "1").status_code == 303
    blake = local(o["app"])  # turning an account off ended its sessions
    sign_in(blake, blake_secret, "blake")
    assert role(blake, me, "reviewer").status_code == 303 and blake.get("/admin").status_code == 200
    assert role(blake, bid, "preparer").status_code == 400
    assert avery.get("/admin").headers["location"] == "/login"  # the demoted administrator is signed out and signs in again with the new role
    assert [r["new"] for r in audit(v, "change_role")] == ["avery: admin to reviewer"]


def test_an_account_made_before_roles_existed_keeps_working_after_the_upgrade(settings):
    v = Vault(settings)
    v.create(PASSPHRASE)
    for sql in ("ALTER TABLE preparers DROP COLUMN role", "ALTER TABLE preparers ADD COLUMN is_admin INTEGER NOT NULL DEFAULT 0", "DROP TABLE assignments"):
        v.x(sql)
    for name, admin in (("avery", 1), ("blake", 0)):
        v.x("INSERT INTO preparers(username,pw_hash,totp_secret,is_admin,created) VALUES(?,?,?,?,0)", (name, "x", "x", admin))
    v.lock()
    v.unlock(PASSPHRASE)
    assert {r["username"]: r["role"] for r in v.q("SELECT username, role FROM preparers")} == {"avery": "admin", "blake": "preparer"}
    assert v.q("SELECT * FROM assignments") == []
    v.lock()


SURNAMES = ["Alvarez", "Brennan", "Chen", "Delgado", "Eriksen", "Fontaine", "Goldberg", "Haddad"]


def test_long_lists_of_clients_people_and_log_entries_can_be_searched_and_filtered(office):
    """The captain's direction: every long list gets a search box and filters so no one scrolls to find the few they need."""
    o, v, admin = office, office["v"], office["admin"]
    ids = [v.x("INSERT INTO clients(name,created) VALUES(?,0)", (f"{first} {last}",)) for first, last in zip("Zoe Yan Xia Wes Val Uma Tia Sam".split(), SURNAMES)]
    pat = session_as(o["app"], "pat", "preparer", *ids)
    everyone = names_in(pat.get("/").text)
    assert everyone == ["Alvarez, Zoe", "Brennan, Yan", "Chen, Xia", "Delgado, Wes", "Eriksen, Val", "Fontaine, Uma", "Goldberg, Tia", "Haddad, Sam"]
    assert 'name="q"' in pat.get("/").text
    assert names_in(pat.get("/?q=chen").text) == ["Chen, Xia"]
    assert names_in(pat.get("/?q=a+eriksen").text) == ["Eriksen, Val"]  # every word must match, in any order of fields
    assert names_in(pat.get("/?q=Brennan,+Yan").text) == ["Brennan, Yan"] and names_in(pat.get("/?q=Yan,+Brennan").text) == []  # "Last, First"
    assert names_in(pat.get(f"/?q=C-{ids[2]:04d}").text) == ["Chen, Xia"] and names_in(pat.get(f"/?q={ids[3]}").text) == ["Delgado, Wes"]  # client number
    assert names_in(pat.get("/?letter=E").text) == ["Eriksen, Val"]
    assert "No client matches" in pat.get("/?q=zzz").text

    for n in range(3):
        session_as(o["app"], f"auditor{n}", "auditor")
    page = admin.get("/admin?role=auditor").text
    assert [u for u in re.findall(r"<td>(\w+)</td>\s*<td><form", page)] == ["auditor0", "auditor1", "auditor2"]
    assert re.findall(r"<td>(\w+)</td>\s*<td><form", admin.get("/admin?q=pat").text) == ["pat"]

    assign_page = admin.get(f"/admin/preparers/{v.one('SELECT id FROM preparers WHERE username=?', ('pat',))['id']}/clients").text
    assert 'id="find"' in assign_page and 'id="which"' in assign_page

    mine = o["client"]["Pat Example"]
    session_as(o["app"], "riley", "reviewer", mine).get(f"/doc/{o['doc']['Pat Example']}")
    rows = re.findall(r"<tr><td class=\"ts\"[^>]*>\d+</td><td>(\w+)</td><td>(\w+)</td><td>([^<]*)</td>", admin.get(f"/audit?client=C-{mine:04d}").text)
    assert rows and {client for *_, client in rows} == {f"C-{mine:04d}"}  # the log names a client as every other page does, and accepts that name in its filter
    assert ("riley", "read_fields", f"C-{mine:04d}") in rows


def test_the_log_page_hides_an_uploaded_file_name_and_a_preparer_is_not_offered_a_reopen_they_cannot_use(office):
    o, v = office, office["v"]
    mine, did = o["client"]["Pat Example"], o["doc"]["Pat Example"]
    review.approve_doc(v, "riley", did)
    assert "w2-0.png" in v.one("SELECT new FROM audit WHERE action='upload' AND client_id=?", (mine,))["new"]
    log = o["admin"].get("/audit").text
    assert "w2-0.png" not in log and "(1 pages, upload)" in log
    pat = session_as(o["app"], "pat", "preparer", mine)
    assert "Reopen for changes" not in pat.get(f"/doc/{did}").text and "A reviewer can reopen this form" in pat.get(f"/doc/{did}").text
    riley = session_as(o["app"], "riley2", "reviewer", mine)
    assert "Reopen for changes" in riley.get(f"/doc/{did}").text


def test_the_client_page_names_each_checks_document_marks_a_kept_value_settled_and_links_every_copy_of_a_duplicate(office, settings, synthetic):
    """Intent: the captain's ask for a quick link from each check to the numbers it used; a check names its document, settles with its value, and
    a duplicate-upload check links both copies."""
    o, v = office, office["v"]
    mine, did = o["client"]["Pat Example"], o["doc"]["Pat Example"]
    riley = session_as(o["app"], "riley", "reviewer", mine)
    review.correct_field(v, "riley", did, "box3_ss_wages", "100,000.00")
    review.correct_field(v, "riley", did, "box4_ss_tax", "1.00")
    review.correct_field(v, "riley", did, "box3_ss_wages", "50,000.00")  # the typed tax no longer fits its wages: flagged again, not yet decided
    page = riley.get(f"/client/{mine}").text
    li = re.search(r"<li class=\"error\"><span><strong>W-2, w2-0.png:</strong>[^<]*</span>", page)
    assert li and "(settled)" not in page
    review.confirm_field(v, "riley", did, "box4_ss_tax")
    assert "(settled)" in riley.get(f"/client/{mine}").text

    w2 = synthetic("w2", 0)
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    second = load_document(v, settings, model, w2, client="Pat Example", name="copy.png", quality="phone")  # the same form photographed, so a different file
    model.close()
    links = re.findall(r'<a class="button showboxes" href="/doc/(\d+)\?show=([^"]+)"', riley.get(f"/client/{mine}").text)
    dup = [(d, s) for d, s in links if "employer_ein" in s]
    assert sorted(int(d) for d, _ in dup) == sorted([did, second]) and all(s == dup[0][1] for _, s in dup)
