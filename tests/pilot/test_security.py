"""Intent: the security paragraph of the captain's brief: FileVault required, password plus TOTP per preparer, database key from a passphrase
held only in memory, page served to localhost and at most one allowlisted office address, no inbound internet port, no telemetry, auto-lock.
Fixtures: the real app on real SQLCipher files; the clock and the FileVault answer are the only stand-ins."""
import sqlite3
import time

import pyotp
import pytest

from conftest import PASSPHRASE, PASSWORD, csrf_of, local, setup_firm, sign_in
from taipilot import config, ocr
from taipilot.__main__ import listen_addresses
from taipilot.vault import Vault, WrongPassphrase
from taipilot.web import create_app


def test_the_database_file_holds_no_readable_client_data_and_no_plain_sqlite_can_open_it(signed_in, settings):
    v = signed_in.app.state.vault
    cid = v.x("INSERT INTO clients(name, created) VALUES('Pat Example 987-65-4321', 1)")
    v.lock()
    raw = settings.db_path.read_bytes()
    assert b"Pat Example" not in raw and b"987-65-4321" not in raw and not raw.startswith(b"SQLite format 3")
    with pytest.raises(sqlite3.DatabaseError):
        sqlite3.connect(settings.db_path).execute("SELECT * FROM clients").fetchall()
    with pytest.raises(WrongPassphrase):
        v.unlock("not the passphrase")
    v.unlock(PASSPHRASE)
    assert v.one("SELECT name FROM clients WHERE id=?", (cid,))["name"].startswith("Pat Example")


def test_nothing_on_disk_holds_the_passphrase_or_the_key(signed_in, settings):
    from taipilot.vault import derive_key
    salt = bytes.fromhex(__import__("json").loads(settings.kdf_path.read_text())["salt"])
    key = derive_key(PASSPHRASE, salt)
    for p in settings.home.rglob("*"):
        if p.is_file():
            data = p.read_bytes()
            assert PASSPHRASE.encode() not in data and key not in data and key.hex().encode() not in data, p


def test_before_setup_and_while_locked_every_page_leads_to_setup_or_unlock(client):
    assert client.get("/").headers["location"] == "/setup"
    setup_firm(client)
    client.app.state.lock_all()
    assert client.get("/").headers["location"] == "/unlock"
    assert client.post("/unlock", data={"passphrase": "wrong wrong wrong"}).status_code == 400
    assert client.post("/unlock", data={"passphrase": PASSPHRASE}).headers["location"] == "/login"


def test_sign_in_needs_the_password_and_a_fresh_one_time_code_and_does_not_say_which_was_wrong(client):
    secret = setup_firm(client)
    wrong_pw = client.post("/login", data={"username": "avery", "password": "wrong password!", "code": pyotp.TOTP(secret).now()})
    wrong_code = client.post("/login", data={"username": "avery", "password": PASSWORD, "code": "000000"})
    unknown = client.post("/login", data={"username": "nobody", "password": PASSWORD, "code": pyotp.TOTP(secret).now()})
    assert {wrong_pw.status_code, wrong_code.status_code, unknown.status_code} == {401}
    assert wrong_pw.text == wrong_code.text and "sign-in failed" in wrong_pw.text
    assert client.get("/").headers["location"] == "/login"
    token = sign_in(client, secret)
    assert client.get("/admin").status_code == 200 and token  # the first account is the office administrator; its home page is /admin
    other = local(client.app)  # the same code is refused a second time
    r = other.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()})
    assert r.status_code == 401


def test_five_failed_sign_ins_lock_the_account_even_for_the_right_password_and_code(client):
    secret = setup_firm(client)
    for _ in range(5):
        client.post("/login", data={"username": "avery", "password": "wrong password!", "code": "000000"})
    time.sleep(1)
    r = client.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).at(time.time() + 30)})
    assert r.status_code == 401 and "locked" in r.text
    assert client.app.state.vault.one("SELECT count(*) n FROM audit WHERE action='sign_in_failed'")["n"] == 5


def test_a_session_ends_after_the_idle_limit(signed_in):
    sessions = signed_in.app.state.sessions
    clock = {"t": 1000.0}
    sessions.clock = lambda: clock["t"]
    token = signed_in.cookies.get("sid")
    sessions._s[token].last_seen = clock["t"]
    clock["t"] += sessions.idle - 1
    assert signed_in.get("/admin").status_code == 200
    clock["t"] += sessions.idle + 1
    assert signed_in.get("/admin").headers["location"] == "/login"


def test_the_database_key_is_dropped_after_the_key_idle_limit(settings):
    settings.key_idle_minutes = 0.0005
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    c = local(app)
    setup_firm(c)
    assert not app.state.watchdog_step() and app.state.vault.unlocked
    time.sleep(0.1)
    assert app.state.watchdog_step()
    assert not app.state.vault.unlocked and c.get("/").headers["location"] == "/unlock"


def test_only_this_computer_and_one_office_address_are_served(settings, tmp_path):
    settings.office_address = "192.168.1.50"
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    for ip, expect in [("127.0.0.1", 200), ("::1", 200), ("192.168.1.50", 200), ("192.168.1.51", 403), ("8.8.8.8", 403), ("10.0.0.7", 403)]:
        c = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(app, base_url="http://127.0.0.1", client=(ip, 5000))
        assert c.get("/health").status_code == expect, ip
    app.state.vault.lock()


def test_the_server_listens_on_this_computer_and_only_the_one_interface_facing_the_office_address(settings, capsys):
    assert listen_addresses(settings) == ["127.0.0.1"]
    settings.office_address = "192.168.1.50"
    assert listen_addresses(settings, resolve=lambda office: "192.168.1.20") == ["127.0.0.1", "192.168.1.20"]
    assert listen_addresses(settings, resolve=lambda office: None) == ["127.0.0.1"]
    assert "no network route" in capsys.readouterr().err


@pytest.mark.parametrize("addr", ["8.8.8.8", "192.168.1.0/24", "192.168.1.1, 192.168.1.2", "127.0.0.1", "0.0.0.0", "office.example.com"])
def test_the_office_address_must_be_one_private_address(addr, tmp_path):
    with pytest.raises(config.ConfigError):
        config.Settings(home=tmp_path, office_address=addr).validate()
    assert config.Settings(home=tmp_path, office_address="172.20.3.4").validate().office_address == "172.20.3.4"


def test_a_page_asked_for_by_another_site_name_is_refused(client):
    assert client.get("/health", headers={"host": "evil.example.com"}).status_code == 403
    assert client.get("/health", headers={"host": "localhost:8765"}).status_code == 200


def test_setup_and_unlock_are_only_for_the_office_computer_itself(settings):
    settings.office_address = "192.168.1.50"
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    from fastapi.testclient import TestClient
    remote = TestClient(app, base_url="http://127.0.0.1", client=("192.168.1.50", 5000), follow_redirects=False)
    assert remote.get("/setup").status_code == 403
    setup_firm(local(app))
    app.state.lock_all()
    assert remote.get("/unlock").status_code == 403 and remote.post("/unlock", data={"passphrase": PASSPHRASE}).status_code == 403
    assert not app.state.vault.unlocked
    app.state.vault.lock()


def test_without_filevault_setup_and_unlock_are_refused(settings):
    app = create_app(settings, filevault_check=lambda: False, start_worker=False)
    c = local(app)
    r = c.post("/setup", data={"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": "avery", "password": PASSWORD})
    assert r.status_code == 400 and "FileVault" in r.text and not settings.db_path.exists()
    Vault(settings).create(PASSPHRASE)
    assert "FileVault" in c.post("/unlock", data={"passphrase": PASSPHRASE}).text and not app.state.vault.unlocked


def test_changes_need_the_per_session_token_and_pages_forbid_framing_and_outside_scripts(signed_in):
    assert signed_in.post("/doc/1/approve").status_code == 403
    assert signed_in.post("/upload", files=[("files", ("a.png", b"x", "image/png"))]).status_code == 403
    r = signed_in.get("/admin")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"] and "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store" and csrf_of(signed_in) in r.text


def test_the_app_has_no_outbound_call_other_than_the_model_server():
    """Server mode's aws-ebs disk check is the one added exception (the captain's server-mode goal): disk.py reads the server's own metadata service
    through one helper and asks EC2 through boto3, which no other file imports."""
    import re
    from pathlib import Path
    files = {p.name: p.read_text() for p in Path(config.__file__).parent.glob("*.py")}
    src = "\n".join(t for n, t in files.items() if n != "disk.py")
    assert not re.search(r"\brequests\b|\bhttpx\b|smtplib|socket\.create_connection|sentry|posthog|telemetry\(|analytics|boto3", src)
    assert len(re.findall(r"urllib\.request\.urlopen", src)) == 2  # the model chat call and the model-server health check, both loopback-only
    assert len(re.findall(r"urllib\.request\.urlopen", files["disk.py"])) == 1 and 'IMDS = "http://169.254.169.254"' in files["disk.py"]


def test_a_file_the_lock_interrupted_mid_read_is_queued_again_when_the_database_is_unlocked(signed_in):
    v = signed_in.app.state.vault
    cid = v.x("INSERT INTO clients(name, created) VALUES('Pat', 1)")
    v.x("INSERT INTO files(client_id,name,kind,sha256,status,source,created) VALUES(?,?,?,?,?,?,?)", (cid, "w2.png", "png", "x", "working", "upload", 1))
    signed_in.app.state.lock_all()
    signed_in.post("/unlock", data={"passphrase": PASSPHRASE})
    assert v.one("SELECT status FROM files")["status"] == "queued"


def _preparer(admin, username):
    csrf = csrf_of(admin)
    r = admin.post("/admin/preparers", data={"username": username, "password": PASSWORD, "csrf": csrf})
    assert r.status_code == 200, r.text
    return admin.app.state.vault.one("SELECT id, totp_secret FROM preparers WHERE username=?", (username,))


def test_a_post_from_another_web_page_is_refused_before_setup_unlock_and_sign_in(client):
    """A post whose Origin or Sec-Fetch-Site is not the app's own is refused, so no other web page can set up, unlock or sign in."""
    evil = {"origin": "http://evil.example"}
    form = {"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": "mallory", "password": PASSWORD}
    assert client.post("/setup", data=form, headers=evil).status_code == 403
    assert client.post("/setup", data=form, headers={"origin": "null"}).status_code == 403
    assert client.post("/setup", data=form, headers={"sec-fetch-site": "cross-site"}).status_code == 403
    assert client.post("/setup", data=form, headers={"sec-fetch-site": "same-site"}).status_code == 403
    assert not client.app.state.vault.exists
    own = {"origin": "http://127.0.0.1", "sec-fetch-site": "same-origin"}
    assert client.post("/setup", data=form, headers=own).status_code == 200
    client.app.state.vault.lock()
    assert client.post("/unlock", data={"passphrase": PASSPHRASE}, headers=evil).status_code == 403
    assert not client.app.state.vault.unlocked
    assert client.post("/unlock", data={"passphrase": PASSPHRASE}, headers=own).status_code == 303


def test_an_administrator_turns_a_preparer_off_and_on_and_issues_a_new_one_time_code_key(signed_in):
    admin = signed_in
    app, v = admin.app, admin.app.state.vault
    row = _preparer(admin, "blake")
    blake = local(app)
    sign_in(blake, row["totp_secret"], "blake")
    assert blake.get("/").status_code == 200
    assert blake.get("/admin").status_code == 403

    admin.post(f"/admin/preparers/{row['id']}/active", data={"active": "0", "csrf": csrf_of(admin)})
    assert blake.get("/").headers["location"] == "/login"
    assert local(app).post("/login", data={"username": "blake", "password": PASSWORD, "code": pyotp.TOTP(row["totp_secret"]).now()}).status_code == 401
    own = v.one("SELECT id FROM preparers WHERE username='avery'")["id"]
    assert admin.post(f"/admin/preparers/{own}/active", data={"active": "0", "csrf": csrf_of(admin)}).status_code == 400

    admin.post(f"/admin/preparers/{row['id']}/active", data={"active": "1", "csrf": csrf_of(admin)})
    r = admin.post(f"/admin/preparers/{row['id']}/newkey", data={"csrf": csrf_of(admin)})
    new_secret = v.one("SELECT totp_secret FROM preparers WHERE id=?", (row["id"],))["totp_secret"]
    assert r.status_code == 200 and new_secret != row["totp_secret"] and new_secret in r.text
    stale = local(app).post("/login", data={"username": "blake", "password": PASSWORD, "code": pyotp.TOTP(row["totp_secret"]).now()})
    assert stale.status_code == 401
    sign_in(local(app), new_secret, "blake")
    assert [a["action"] for a in v.q("SELECT action FROM audit WHERE action IN ('preparer_off','preparer_on','new_one_time_code_key') ORDER BY id")] == \
        ["preparer_off", "preparer_on", "new_one_time_code_key"]
    assert admin.post(f"/admin/preparers/{row['id']}/active", data={"active": "0"}).status_code == 403  # no token


def test_settings_are_changed_on_a_page_served_to_this_mac_only_and_restart_the_app(settings):
    calls = []
    settings.office_address = "192.168.1.50"
    app = create_app(settings, filevault_check=lambda: True, start_worker=False, restart=lambda: calls.append(1))
    admin = local(app)
    sign_in(admin, setup_firm(admin))
    form = {"csrf": csrf_of(admin), "office_address": "192.168.1.60", "watch_dir": str(settings.home.parent / "drop"), "model": "qwen3.8:27b", "port": "8800"}
    assert "Save and restart" in admin.get("/admin/settings").text
    bad = admin.post("/admin/settings", data={**form, "office_address": "8.8.8.8"})
    assert bad.status_code == 400 and "private office address" in bad.text and not calls and not settings.config_path.exists()
    assert admin.post("/admin/settings", data={**form, "port": "80"}).status_code == 400
    assert admin.post("/admin/settings", data={**form, "watch_dir": "relative/inbox"}).status_code == 400
    ok = admin.post("/admin/settings", data=form)
    assert ok.status_code == 200 and calls == [1]
    saved = config.load(settings.home)
    assert (saved.office_address, saved.port, saved.watch_dir) == ("192.168.1.60", 8800, (settings.home.parent / "drop").resolve())
    office = __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(app, base_url="http://192.168.1.20", client=("192.168.1.50", 5000))
    assert office.get("/admin/settings").status_code == 403
    app.state.vault.lock()


def test_a_slow_unlock_does_not_stall_other_pages(app, client):
    """While one request spends a second refusing a wrong passphrase, other pages still answer at once."""
    import threading

    import httpx
    from conftest import LiveServer
    setup_firm(client)
    app.state.vault.lock()
    server = LiveServer(app)
    try:
        slow = threading.Thread(target=lambda: httpx.post(server.url + "/unlock", data={"passphrase": "wrong passphrase here"}, timeout=10))
        slow.start()
        time.sleep(0.2)  # the wrong passphrase now spends a second refusing
        started = time.monotonic()
        assert httpx.get(server.url + "/health", timeout=10).status_code == 200
        assert time.monotonic() - started < 0.5
        slow.join()
    finally:
        server.close()


def test_the_watched_folder_is_one_the_app_may_empty_and_a_setting_that_would_stop_the_app_is_refused(settings, tmp_path):
    """The worker deletes what it stores, so the data folder, its parents and a folder of existing files are refused until confirmed; a port in
    use or a folder that cannot be created is refused before the app restarts, and a port change moves the Open shortcut."""
    import socket
    calls = []
    app = create_app(settings, filevault_check=lambda: True, start_worker=False, restart=lambda: calls.append(1))
    admin = local(app)
    sign_in(admin, setup_firm(admin))
    shortcut = settings.home / "Open Tax Intake.command"
    shortcut.write_text("#!/bin/bash\nopen http://127.0.0.1:8765/\n")
    old_scans = tmp_path / "old scans"
    old_scans.mkdir()
    (old_scans / "2019 return.pdf").write_bytes(b"%PDF")
    (old_scans / "notes.txt").write_text("keep me")
    blocker = tmp_path / "a file"
    blocker.write_text("not a folder")

    def post(**kw):
        form = {"csrf": csrf_of(admin), "office_address": "", "watch_dir": str(settings.watch_dir), "model": "qwen3.8:27b", "port": "8765"}
        return admin.post("/admin/settings", data={**form, **kw})

    for bad in (settings.home, settings.home.parent, settings.home / "app", settings.home / "reports"):
        r = post(watch_dir=str(bad))
        assert r.status_code == 400 and "data folder" in r.text, bad
    r = post(watch_dir=str(old_scans))
    assert r.status_code == 400 and "already holds 2 file(s)" in r.text and 'name="confirm_files"' in r.text and str(old_scans) in r.text
    assert (old_scans / "2019 return.pdf").exists() and not calls and not settings.config_path.exists()
    assert post(watch_dir=str(blocker / "inbox")).status_code == 400
    with socket.socket() as held:
        held.bind(("127.0.0.1", 0))
        r = post(port=str(held.getsockname()[1]))
        assert r.status_code == 400 and "already in use" in r.text and not calls and not settings.config_path.exists()
    r = post(watch_dir=str(old_scans), confirm_files="1", port="8801")
    assert r.status_code == 200 and calls == [1] and "http://127.0.0.1:8801/" in r.text
    assert "8801" in shortcut.read_text() and config.load(settings.home).watch_dir == old_scans.resolve()
    app.state.vault.lock()


def test_the_settings_command_applies_the_same_watched_folder_rules(settings, tmp_path, capsys):
    from taipilot.__main__ import main
    full = tmp_path / "full"
    full.mkdir()
    (full / "a.png").write_bytes(b"x")
    for bad in (settings.home, tmp_path):
        with pytest.raises(SystemExit):
            main(["--home", str(settings.home), "settings", "--watch-dir", str(bad)])
    with pytest.raises(SystemExit) as e:
        main(["--home", str(settings.home), "settings", "--watch-dir", str(full)])
    assert "already holds 1 file(s)" in str(e.value)
    main(["--home", str(settings.home), "settings", "--watch-dir", str(full), "--confirm-existing-files"])
    assert config.load(settings.home).watch_dir == full.resolve()


def test_the_text_reader_is_picked_on_the_settings_page_from_the_three_readers_and_an_unknown_or_uninstalled_one_is_refused(settings, monkeypatch):
    """Intent: TAI-54 text-reader: the reader that finds more values is the Linux default and the other stays selectable in settings."""
    app = create_app(settings, filevault_check=lambda: True, start_worker=False, restart=lambda: None)
    admin = local(app)
    sign_in(admin, setup_firm(admin))
    form = {"csrf": csrf_of(admin), "watch_dir": str(settings.home.parent / "drop"), "model": "qwen3.8:27b", "port": "8800"}
    page = admin.get("/admin/settings").text
    assert all(f'value="{v}"' in page for v in ("auto", "vision", "rapidocr", "tesseract"))
    assert admin.post("/admin/settings", data={**form, "text_reader": "paddle"}).status_code == 400 and not settings.config_path.exists()
    monkeypatch.setattr(ocr, "unusable", lambda name: "Tesseract is not installed (apt install tesseract-ocr)" if name == "tesseract" else None)
    refused = admin.post("/admin/settings", data={**form, "text_reader": "tesseract"})
    assert refused.status_code == 400 and "apt install tesseract-ocr" in refused.text and not settings.config_path.exists()
    assert admin.post("/admin/settings", data={**form, "text_reader": "rapidocr"}).status_code == 200
    assert config.load(settings.home).text_reader == "rapidocr"
    app.state.vault.lock()
