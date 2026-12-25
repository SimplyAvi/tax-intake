"""Intent: the captain's goal "Let the intake app run on a Linux server that staff reach only over the firm's Headscale VPN, keeping the Mac edition
as built" (TAI-54's server-mode part). Its seven numbered asks are each walked here as a request the way Caddy would send it: the proxy's own
127.0.0.1 peer with an X-Forwarded-For (1), the configured Host names (2), the Secure cookie and HSTS (3), the admin port with a VPN client's
whois answer (4), the staff notice while locked (5), the disk check refusing setup and unlock and the lsblk reading (6), and the systemd unit (7).
Fixtures: a real encrypted database, the app's own pages, a whois answer in the shape `tailscale whois --json` prints (names from TAI-54's VPN
lab: alice and bob on 100.64.0.2 and 100.64.0.3), and `lsblk -s -J` output in the shape the tool prints. Real tailscale and a real dm-crypt disk are
not available on this Mac; the AWS disk check against LocalStack is in test_disk_check_localstack.py."""
import configparser
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pyotp
import pytest
from fastapi.testclient import TestClient

from conftest import PASSPHRASE, PASSWORD, add_account
from taipilot import __main__ as cli, config, disk
from taipilot.web import create_app, tailscale_login

ROOT = Path(__file__).resolve().parents[2]
NAME = "intake.firm.example"
ALICE, BOB, OUTSIDER = "100.64.0.2", "100.64.0.3", "8.8.8.8"
LOGINS = {ALICE: "alice", "fd7a:115c:a1e0::2": "alice", BOB: "bob"}
STAFF, ADMIN = 8444, 8445


@pytest.fixture
def server_settings(tmp_path):
    s = config.Settings(home=tmp_path / "home", network_mode="server", server_names=[NAME], admin_logins=["alice"], staff_port=STAFF, admin_port=ADMIN,
                        disk_check="luks")
    s.watch_dir = tmp_path / "inbox"
    return s.validate()


def make_app(settings, disk_ok=lambda: True, restart=lambda: None, disk_result_for=lambda s: disk.DiskResult(True)):
    return create_app(settings, filevault_check=disk_ok, start_worker=False, restart=restart, whois=lambda addr: LOGINS.get(addr), disk_result_for=disk_result_for)


@pytest.fixture
def srv(server_settings):
    a = make_app(server_settings)
    yield a
    a.state.vault.lock()


def call(app, port, forwarded=None, peer="127.0.0.1", host=NAME, path="/health", method="GET", **kw):
    """One request as the proxy would send it: Caddy's own address as the peer and the caller's address in X-Forwarded-For."""
    c = TestClient(app, base_url=f"https://{host}:{port}", client=(peer, 50000), follow_redirects=False)
    headers = {"x-forwarded-for": forwarded} if forwarded else {}
    return c.request(method, path, headers=headers, **kw)


def admin_client(app, who=ALICE):
    return TestClient(app, base_url=f"https://{NAME}:{ADMIN}", client=("127.0.0.1", 50000), follow_redirects=False, headers={"x-forwarded-for": who})


def staff_client(app, who=BOB):
    return TestClient(app, base_url=f"https://{NAME}:{STAFF}", client=("127.0.0.1", 50000), follow_redirects=False, headers={"x-forwarded-for": who})


def set_up(app, username="avery", lock=True):
    """Setup on the admin port as an administrator, then the app restarts (the database locks); returns the new account's one-time-code secret."""
    a = admin_client(app)
    r = a.post("/setup", data={"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": username, "password": PASSWORD})
    assert r.status_code == 200, r.text
    secret = app.state.vault.one("SELECT totp_secret FROM preparers WHERE username=?", (username,))["totp_secret"]
    if lock:
        app.state.vault.lock()
    return secret


# ----------------------------------------------------------------------------------------------- 1. who the caller is
@pytest.mark.parametrize("forwarded, status", [
    (ALICE, 200),                       # a VPN client's IPv4 address
    ("fd7a:115c:a1e0::2", 200),         # and its IPv6 address
    ("100.127.255.254", 200),           # the last address of 100.64.0.0/10
    ("100.128.0.1", 403),               # the first one past it
    (OUTSIDER, 403),
    ("192.168.1.20", 403),              # the firm's office network is not the VPN
    (f"{ALICE}, {OUTSIDER}", 403),      # the proxy appended the address it saw last; a forged first entry changes nothing
    (f"{OUTSIDER}, {ALICE}", 200),
    ("not-an-address", 403),
    (None, 403),                        # no header behind the proxy: nobody the VPN can name
])
def test_a_caller_is_served_only_when_the_proxy_saw_a_vpn_address(srv, forwarded, status):
    r = call(srv, STAFF, forwarded, path="/login")
    assert r.status_code == (503 if status == 200 else 403), "an allowed caller reaches the app, which has no database yet and says so"


@pytest.mark.parametrize("peer, forwarded, status", [
    ("203.0.113.9", ALICE, 403),   # a forged header from a stranger who reached the port directly is ignored; the stranger's own address is judged
    (ALICE, OUTSIDER, 200),        # and a VPN peer's own address stands even when the header names an outsider
    ("192.168.1.9", ALICE, 403),
])
def test_x_forwarded_for_is_trusted_only_from_the_proxy_on_127_0_0_1(srv, peer, forwarded, status):
    assert call(srv, STAFF, forwarded, peer=peer, path="/login").status_code == (503 if status == 200 else 403)


def test_a_staff_peer_cannot_borrow_an_administrators_address_with_a_header(srv):
    r = call(srv, ADMIN, ALICE, peer=BOB, path="/setup")
    assert r.status_code == 403, "whois must be asked about the peer's own address, bob's, not the one in the header"


# ----------------------------------------------------------------------------------------------- 2 and 3. names, cookie, HSTS
@pytest.mark.parametrize("host, status", [(NAME, 200), (NAME.upper(), 200), ("evil.example", 403), ("127.0.0.1", 403), ("localhost", 403), ("intake.firm.example.evil.example", 403)])
def test_only_the_configured_names_are_served(srv, host, status):
    assert call(srv, STAFF, ALICE, host=host, path="/login").status_code == (503 if status == 200 else 403)


def test_the_session_cookie_is_secure_and_pages_send_hsts(srv):
    secret = set_up(srv)
    admin_client(srv).post("/unlock", data={"passphrase": PASSPHRASE})
    c = staff_client(srv)
    r = c.get("/login")
    assert r.headers["strict-transport-security"] == "max-age=31536000"
    r = c.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()})
    assert r.status_code == 303
    cookie = r.headers["set-cookie"].lower()
    assert "sid=" in cookie and "secure" in cookie and "httponly" in cookie


def test_the_mac_edition_sends_no_hsts_and_no_secure_cookie(signed_in):
    r = signed_in.get("/")
    assert "strict-transport-security" not in r.headers
    out = signed_in.post("/logout")
    assert "secure" not in "".join(v for k, v in out.headers.items() if k == "set-cookie").lower()


# ----------------------------------------------------------------------------------------------- 4. the admin port
ADMIN_PAGES = ("/setup", "/unlock", "/admin/settings")


@pytest.mark.parametrize("path", ADMIN_PAGES)
def test_the_admin_pages_answer_only_on_the_admin_port_to_a_configured_administrator(srv, path):
    assert call(srv, ADMIN, ALICE, path=path).status_code != 403, "an administrator on the admin port"
    assert call(srv, ADMIN, "fd7a:115c:a1e0::2", path=path).status_code != 403, "the same administrator over IPv6"
    assert call(srv, ADMIN, BOB, path=path).status_code == 403, "a staff login on the admin port"
    assert call(srv, ADMIN, "100.64.0.99", path=path).status_code == 403, "a VPN address the VPN client cannot name"
    assert call(srv, STAFF, ALICE, path=path).status_code == 403, "an administrator on the staff port"
    assert call(srv, STAFF, BOB, path=path).status_code == 403
    assert call(srv, 9999, ALICE, path=path).status_code == 403, "a port the app does not serve"


def test_a_post_to_the_admin_port_from_another_site_is_refused_even_for_an_administrator(srv):
    a = admin_client(srv)
    r = a.post("/unlock", data={"passphrase": PASSPHRASE}, headers={"origin": "https://evil.example", "sec-fetch-site": "cross-site"})
    assert r.status_code == 403


WHOIS_ALICE = json.dumps({
    "Node": {"ID": 2, "Name": "alice-laptop.vpn.firm.test.", "Addresses": ["100.64.0.2/32", "fd7a:115c:a1e0::2/128"], "User": 1},
    "UserProfile": {"ID": 1, "LoginName": "Alice", "DisplayName": "alice"}, "CapMap": None})
WHOIS_TAGGED = json.dumps({"Node": {"ID": 9, "Name": "gateway.vpn.firm.test.", "Tags": ["tag:server"]}, "UserProfile": {"ID": 1, "LoginName": "tagged-devices"}})


def fake_run(stdout, code=0, raises=None):
    def run(cmd, **kw):
        assert cmd == ["tailscale", "whois", "--json", ALICE]
        if raises:
            raise raises
        return SimpleNamespace(stdout=stdout, returncode=code)
    return run


def test_whois_names_the_login_in_lower_case():
    assert tailscale_login(ALICE, run=fake_run(WHOIS_ALICE)) == "alice"


@pytest.mark.parametrize("run", [
    fake_run("", code=1),                                           # the VPN client does not know the address
    fake_run("not json"),
    fake_run(json.dumps({"Node": {"ID": 9}})),                      # a machine with no person behind it
    fake_run(WHOIS_TAGGED),                                         # a tagged machine, which tailscale gives the shared login tagged-devices
    fake_run("", raises=FileNotFoundError()),                       # no tailscale on the server
    fake_run("", raises=subprocess.TimeoutExpired("tailscale", 5)),
])
def test_whois_that_cannot_name_a_person_names_no_one(run):
    assert tailscale_login(ALICE, run=run) is None


def test_the_settings_page_in_server_mode_shows_the_server_fields_and_saves_them(server_settings):
    saved = []
    app = make_app(server_settings, restart=lambda: saved.append("restart"))
    secret = set_up(app)
    admin_client(app).post("/unlock", data={"passphrase": PASSPHRASE})
    a = admin_client(app)
    a.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()})
    page = a.get("/admin/settings")
    assert page.status_code == 200 and "Names staff type in the browser" in page.text and "Office computer address" not in page.text
    csrf = app.state.sessions._s[a.cookies.get("sid")].csrf
    form = {"csrf": csrf, "server_names": f"{NAME}\nsecond.firm.example", "admin_logins": "alice\nbob", "staff_port": str(STAFF), "admin_port": str(ADMIN), "disk_check": "luks",
            "kms_key_arn": "", "watch_dir": str(server_settings.watch_dir), "model": "qwen3.8:27b"}
    assert 'name="text_reader"' in page.text  # TAI-54 text-reader: the other Linux reader is selectable on the server's settings page
    unknown = a.post("/admin/settings", data={**form, "text_reader": "paddle"})
    assert unknown.status_code == 400 and "auto, vision, rapidocr or tesseract" in unknown.text and not saved  # validate's own words, not unusable's
    r = a.post("/admin/settings", data=form)
    assert r.status_code == 200 and "Saved" in r.text and saved == ["restart"]
    new = config.load(server_settings.home)
    assert (new.server_names, new.admin_logins, new.staff_port, new.admin_port) == ([NAME, "second.firm.example"], ["alice", "bob"], STAFF, ADMIN)
    left_out = a.post("/admin/settings", data={**form, "admin_logins": "bob"})
    assert left_out.status_code == 400 and "keep your own VPN login" in left_out.text and saved == ["restart"]
    moved = a.post("/admin/settings", data={**form, "staff_port": "8450"})
    assert moved.status_code == 400 and "ports cannot be changed on this page" in moved.text and "Caddyfile" in moved.text and "STAFF_PORT" in moved.text and "install.sh" in moved.text
    assert saved == ["restart"] and config.load(server_settings.home).staff_port == STAFF
    renamed = a.post("/admin/settings", data={**form, "server_names": "second.firm.example"})
    assert renamed.status_code == 400 and "keep the name you are using now" in renamed.text and saved == ["restart"]


def test_a_settings_save_that_this_server_cannot_pass_is_refused_before_it_locks_everyone_out(server_settings):
    saved, asked = [], []

    def disk_for(new):
        asked.append((new.disk_check, new.kms_key_arn))
        return disk.DiskResult(False, "Volume vol-0abc is not encrypted under the firm's key.") if new.kms_key_arn == "arn:aws:kms:us-east-1:1:key/typo" else disk.DiskResult(True)
    app = make_app(server_settings, restart=lambda: saved.append("restart"), disk_result_for=disk_for)
    secret = set_up(app)
    admin_client(app).post("/unlock", data={"passphrase": PASSPHRASE})
    a = admin_client(app)
    a.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()})
    form = {"csrf": app.state.sessions._s[a.cookies.get("sid")].csrf, "server_names": NAME, "admin_logins": "alice", "staff_port": str(STAFF), "admin_port": str(ADMIN),
            "disk_check": "aws-ebs", "kms_key_arn": "arn:aws:kms:us-east-1:1:key/typo", "watch_dir": str(server_settings.watch_dir), "model": "qwen3.8:27b"}
    r = a.post("/admin/settings", data=form)
    assert r.status_code == 400 and "fails that disk check" in r.text and "vol-0abc" in r.text and saved == []
    assert not server_settings.config_path.exists(), "a refused save writes nothing"
    ok = a.post("/admin/settings", data={**form, "kms_key_arn": "arn:aws:kms:us-east-1:1:key/good"})
    assert ok.status_code == 200 and saved == ["restart"] and asked[-1] == ("aws-ebs", "arn:aws:kms:us-east-1:1:key/good")


# ----------------------------------------------------------------------------------------------- 5. the staff notice
def test_staff_see_a_notice_naming_who_unlocks_it_while_the_database_is_locked(srv):
    set_up(srv)
    for path in ("/", "/login", "/handoff", "/client/1"):
        r = staff_client(srv).get(path)
        assert r.status_code == 503, path
        assert "The client database is locked" in r.text and "alice" in r.text and 'http-equiv="refresh"' in r.text, path
        assert "/unlock" not in r.text.replace("administrators", "")
    assert staff_client(srv).get("/health").json()["locked"] is True


def test_staff_see_a_different_notice_before_the_database_exists(srv):
    r = staff_client(srv).get("/")
    assert r.status_code == 503 and "not set up yet" in r.text and "alice" in r.text


def test_locking_from_the_staff_port_lands_on_the_notice_not_a_refusal(srv):
    secret = set_up(srv)
    admin_client(srv).post("/unlock", data={"passphrase": PASSPHRASE})
    c = staff_client(srv)
    assert c.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()}).status_code == 303
    r = c.post("/lock", data={"csrf": srv.state.sessions._s[c.cookies.get("sid")].csrf})
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert "The client database is locked" in c.get("/").text


def test_only_an_office_administrator_can_lock_the_firm_in_server_mode(srv):
    secret = set_up(srv)
    admin_client(srv).post("/unlock", data={"passphrase": PASSPHRASE})
    pat = add_account(srv, "pat", "preparer")
    c = staff_client(srv)
    assert c.post("/login", data={"username": "pat", "password": PASSWORD, "code": pyotp.TOTP(pat).now()}).status_code == 303
    assert 'action="/lock"' not in c.get("/").text
    csrf = srv.state.sessions._s[c.cookies.get("sid")].csrf
    assert c.post("/lock", data={"csrf": csrf}).status_code == 403 and srv.state.vault.unlocked
    a = admin_client(srv)
    assert a.post("/login", data={"username": "avery", "password": PASSWORD, "code": pyotp.TOTP(secret).now()}).status_code == 303
    assert 'action="/lock"' in a.get("/admin").text
    assert a.post("/lock", data={"csrf": srv.state.sessions._s[a.cookies.get("sid")].csrf}).status_code == 303 and not srv.state.vault.unlocked


def test_the_admin_port_still_asks_for_the_passphrase_and_staff_then_sign_in(srv):
    set_up(srv)
    a = admin_client(srv)
    r = a.get("/")
    assert r.status_code == 303 and r.headers["location"] == "/unlock"
    page = a.get("/unlock")
    assert "You are connected as alice" in page.text and "The data folder is on an encrypted disk" in page.text
    assert a.post("/unlock", data={"passphrase": PASSPHRASE}).status_code == 303
    assert staff_client(srv).get("/").headers["location"] == "/login"
    assert "Sign in to the firm's private server" in staff_client(srv).get("/login").text


# ----------------------------------------------------------------------------------------------- 6. the disk check
def refuse_disk():
    return disk.DiskResult(False, "Volume vol-0abc is not encrypted under the firm's key. Client data stays closed until every volume is.")


def test_setup_and_unlock_refuse_when_the_disk_check_fails_and_say_which_volume(server_settings):
    app = make_app(server_settings, disk_ok=lambda: True)
    set_up(app)
    app.state.vault.lock()
    failing = make_app(server_settings, disk_ok=refuse_disk)
    r = admin_client(failing).post("/unlock", data={"passphrase": PASSPHRASE})
    assert r.status_code == 400 and "vol-0abc" in r.text and not failing.state.vault.unlocked
    assert "vol-0abc" in admin_client(failing).get("/unlock").text


def test_setup_refuses_when_the_disk_check_fails_and_creates_nothing(server_settings):
    failing = make_app(server_settings, disk_ok=refuse_disk)
    r = admin_client(failing).post("/setup", data={"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": "avery", "password": PASSWORD})
    assert r.status_code == 400 and "vol-0abc" in r.text and not server_settings.db_path.exists()
    assert "vol-0abc" in admin_client(failing).get("/setup").text


LSBLK_ON_CRYPT = json.dumps({"blockdevices": [{"name": "data", "type": "crypt", "children": [{"name": "nvme1n1p1", "type": "part", "children": [{"name": "nvme1n1", "type": "disk"}]}]}]})
LSBLK_PLAIN = json.dumps({"blockdevices": [{"name": "nvme1n1p1", "type": "part", "children": [{"name": "nvme1n1", "type": "disk"}]}]})


def lsblk_run(tree):
    def run(cmd, **kw):
        if cmd[0] == "findmnt":
            return SimpleNamespace(stdout="/dev/mapper/data\n")
        assert cmd[:3] == ["lsblk", "-s", "-J"] and cmd[-1] == "/dev/mapper/data"
        return SimpleNamespace(stdout=tree)
    return run


def test_luks_passes_only_when_the_data_folder_sits_on_a_dm_crypt_layer(server_settings):
    assert disk.luks_result(server_settings, run=lsblk_run(LSBLK_ON_CRYPT)).ok
    plain = disk.luks_result(server_settings, run=lsblk_run(LSBLK_PLAIN))
    assert not plain.ok and "not on an encrypted" in plain.reason
    assert not disk.luks_result(server_settings, run=lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError())).ok


def test_the_key_may_be_configured_as_an_arn_or_a_key_id():
    arn = "arn:aws:kms:us-east-1:111122223333:key/1234abcd-12ab-34cd-56ef-1234567890ab"
    assert disk.same_key(arn, arn) and disk.same_key(arn, "1234abcd-12ab-34cd-56ef-1234567890ab")
    assert not disk.same_key(arn.replace("1234abcd", "ffffffff"), arn) and not disk.same_key(None, arn)


# ----------------------------------------------------------------------------------------------- settings and listening
def test_serve_leaves_the_forwarded_address_to_the_guard_in_server_mode_only(server_settings, monkeypatch):
    seen = []

    class Server:
        def __init__(self, cfg):
            seen.append(cfg.proxy_headers)

        def run(self, sockets):
            for s in sockets:
                s.close()
    monkeypatch.setattr("uvicorn.Server", Server)
    monkeypatch.setattr(cli.ollama, "alive", lambda host: True)
    server_settings.staff_port, server_settings.admin_port = free_ports()
    cli.serve(server_settings)
    office = config.Settings(home=server_settings.home, port=free_ports()[0], require_filevault=False)
    office.watch_dir = server_settings.watch_dir
    cli.serve(office)
    assert seen == [False, True], "uvicorn rewrites the caller from X-Forwarded-For unless told not to; in server mode the guard's own rule must decide"


def free_ports():
    import socket
    socks = [socket.socket() for _ in range(2)]
    for s in socks:
        s.bind(("127.0.0.1", 0))
    ports = [s.getsockname()[1] for s in socks]
    for s in socks:
        s.close()
    return ports


def test_the_office_edition_pages_keep_their_filevault_wording_when_filevault_is_off(settings):
    app = create_app(settings, filevault_check=lambda: False, start_worker=False)
    c = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 5), follow_redirects=False)
    assert c.get("/setup").text.count("FileVault is off") == 1
    refused = c.post("/setup", data={"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": "avery", "password": PASSWORD})
    assert refused.status_code == 400 and "FileVault is off" not in refused.text and "Turn on FileVault first" in refused.text
    app.state.vault.create(PASSPHRASE)
    app.state.vault.lock()
    page = c.get("/unlock")
    assert 'role="alert"' not in page.text
    assert "FileVault is off. Turn it on before opening client data." in c.post("/unlock", data={"passphrase": PASSPHRASE}).text


def test_server_mode_listens_on_127_0_0_1_only_one_port_per_audience(server_settings):
    assert cli.listen_sockets_for(server_settings) == [("127.0.0.1", STAFF), ("127.0.0.1", ADMIN)]


def test_the_office_edition_listens_as_before(tmp_path):
    s = config.Settings(home=tmp_path, port=8765)
    assert cli.listen_sockets_for(s) == [("127.0.0.1", 8765)]


@pytest.mark.parametrize("change, message", [
    ({"server_names": []}, "at least one server name"),
    ({"server_names": ["bad name!"]}, "not a server name"),
    ({"admin_logins": []}, "at least one administrator"),
    ({"admin_port": STAFF}, "must differ"),
    ({"staff_port": 80}, "1024 to 65535"),
    ({"disk_check": "aws-ebs"}, "needs the firm's KMS key"),
    ({"office_address": "192.168.1.50"}, "no office address"),
    ({"disk_check": "bitlocker"}, "disk check is one of"),
])
def test_a_server_mode_setting_that_could_expose_the_app_or_lock_everyone_out_is_refused(server_settings, change, message):
    for k, v in change.items():
        setattr(server_settings, k, v)
    with pytest.raises(config.ConfigError, match=message):
        server_settings.validate()


def test_the_settings_command_writes_server_mode_and_refuses_a_half_made_one(tmp_path, capsys):
    cli.main(["--home", str(tmp_path), "settings", "--network-mode", "server", "--server-name", NAME, "--admin-login", "Alice@Firm.Example", "--disk-check", "luks"])
    s = config.load(tmp_path)
    assert (s.network_mode, s.server_names, s.admin_logins, s.disk_check) == ("server", [NAME], ["alice@firm.example"], "luks")
    with pytest.raises(SystemExit, match="at least one administrator"):
        cli.main(["--home", str(tmp_path), "settings", "--admin-login", ""])


# ----------------------------------------------------------------------------------------------- 7. the unit
def test_the_systemd_unit_runs_as_its_own_user_locked_down_and_comes_back_after_a_clean_exit():
    unit = configparser.ConfigParser(strict=False, interpolation=None)
    unit.optionxform = str
    unit.read(ROOT / "deploy" / "server" / "files" / "taxintake.service")
    svc = unit["Service"]
    assert svc["User"] == "taxintake" and svc["User"] != "root"
    assert (svc["ProtectSystem"], svc["PrivateTmp"], svc["NoNewPrivileges"]) == ("strict", "true", "true")
    assert svc["Restart"] == "always", "a settings save ends the app with a clean exit, which on-failure would not restart"
    assert svc["ExecStart"].endswith("-m taipilot serve")
