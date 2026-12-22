"""Intent: the security paragraph of the captain's brief: FileVault required, password plus TOTP per preparer, database key from a passphrase
held only in memory, page served to localhost and at most one allowlisted office address, no inbound internet port, no telemetry, auto-lock.
Fixtures: the real app on real SQLCipher files; the clock and the FileVault answer are the only stand-ins."""
import sqlite3
import time

import pyotp
import pytest

from conftest import PASSPHRASE, PASSWORD, csrf_of, local, setup_firm, sign_in
from taipilot import config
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
    assert client.get("/").status_code == 200 and token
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
    assert signed_in.get("/").status_code == 200
    clock["t"] += sessions.idle + 1
    assert signed_in.get("/").headers["location"] == "/login"


def test_the_database_key_is_dropped_after_the_key_idle_limit(settings):
    settings.key_idle_minutes = 0.0005
    app = create_app(settings, filevault_check=lambda: True, start_worker=False)
    c = local(app)
    setup_firm(c)
    assert not app.state.watchdog_check()
    time.sleep(0.1)
    assert app.state.watchdog_check()
    app.state.lock_all()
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
    r = signed_in.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"] and "script-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store" and csrf_of(signed_in) in r.text


def test_the_app_has_no_outbound_call_other_than_the_model_server():
    import re
    from pathlib import Path
    src = "\n".join(p.read_text() for p in Path(config.__file__).parent.glob("*.py"))
    assert not re.search(r"\brequests\b|\bhttpx\b|smtplib|socket\.create_connection|sentry|posthog|telemetry\(|analytics", src)
    assert len(re.findall(r"urllib\.request\.urlopen", src)) == 2  # the model chat call and the model-server health check, both loopback-only


def test_a_file_the_lock_interrupted_mid_read_is_queued_again_when_the_database_is_unlocked(signed_in):
    v = signed_in.app.state.vault
    cid = v.x("INSERT INTO clients(name, created) VALUES('Pat', 1)")
    v.x("INSERT INTO files(client_id,name,kind,sha256,status,source,created) VALUES(?,?,?,?,?,?,?)", (cid, "w2.png", "png", "x", "working", "upload", 1))
    signed_in.app.state.lock_all()
    signed_in.post("/unlock", data={"passphrase": PASSPHRASE})
    assert v.one("SELECT status FROM files")["status"] == "queued"
