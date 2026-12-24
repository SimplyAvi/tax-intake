"""Intent: the captain's goal names this journey for server mode: "admin unlocks on the admin port, staff see the notice, then work". Walked in real
headless Chrome against the real app on its two 127.0.0.1 ports behind a stand-in for Caddy that, like Caddy, replaces X-Forwarded-For with the address
it saw. Each stand-in port plays one VPN client: alice (an administrator) and bob (staff) on the 100.64.0.0/10 addresses TAI-54's VPN lab gave them.
The administrator opens setup and unlock on the admin port, staff in a second browser see the notice naming alice while the database is locked and then
sign in and drop a W-2 for review, and bob is refused on the admin port. Fixtures: the bench's synthetic W-2 and a scripted model standing in for
Ollama, as in test_browser.py. The VPN client's whois is a stand-in keyed by address; real tailscale is not run here."""
import http.client
import http.server
import os
import socket
import threading
from pathlib import Path

import pyotp
import pytest
import uvicorn

from conftest import PASSPHRASE, PASSWORD, add_account
from model_stub import ScriptedModel
from taipilot import config
from taipilot.web import create_app

playwright = pytest.importorskip("playwright.sync_api")
expect = playwright.expect
CHROME = Path("/Applications/Google Chrome.app")
NAME = "intake.localhost"  # Chrome resolves *.localhost to this computer and treats it as secure, so a Secure cookie works without a certificate
ALICE, BOB = "100.64.0.2", "100.64.0.3"
SHOTS = os.environ.get("TAI_SHOTS")
HOP = {"connection", "keep-alive", "transfer-encoding", "content-length", "x-forwarded-for"}


def shot(page, name):
    if SHOTS:
        Path(SHOTS).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(Path(SHOTS) / f"{name}.png"))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def proxy(target_port, vpn_address):
    """A one-address stand-in for Caddy: forwards every request to 127.0.0.1:target_port with X-Forwarded-For set to the VPN address it 'saw'."""
    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, *a):
            pass

        def forward(self):
            body = self.rfile.read(int(self.headers.get("content-length") or 0))
            headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            headers["X-Forwarded-For"] = vpn_address
            conn = http.client.HTTPConnection("127.0.0.1", target_port, timeout=30)
            conn.request(self.command, self.path, body=body or None, headers=headers)
            r = conn.getresponse()
            data = r.read()
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in HOP:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = forward

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


@pytest.fixture
def firm(settings, synthetic):
    """The firm's server: the app on its staff and admin ports, three stand-in Caddy ports (staff bob, admin alice, admin bob)."""
    w2 = synthetic("w2")
    model = ScriptedModel([{"form": "w2", "truth": w2["truth"]}])
    settings.ollama_host = model.url
    settings.network_mode, settings.server_names, settings.admin_logins = "server", [NAME], ["alice"]
    settings.staff_port, settings.admin_port, settings.disk_check = free_port(), free_port(), "luks"
    settings.validate()
    app = create_app(settings, filevault_check=lambda: True, start_worker=False, whois=lambda addr: {ALICE: "alice", BOB: "bob"}.get(addr))
    app.state.worker.poll = 0.2
    app.state.worker.start()
    socks = []
    for addr, port in [("127.0.0.1", settings.staff_port), ("127.0.0.1", settings.admin_port)]:
        sk = socket.socket()
        sk.bind((addr, port))
        socks.append(sk)
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", proxy_headers=False))
    thread = threading.Thread(target=lambda: server.run(sockets=socks), daemon=True)
    thread.start()
    while not server.started:
        pass
    proxies = {"staff": proxy(settings.staff_port, BOB), "admin": proxy(settings.admin_port, ALICE), "admin_as_staff": proxy(settings.admin_port, BOB)}
    urls = {k: f"http://{NAME}:{p.server_port}" for k, p in proxies.items()}
    yield app, urls, w2
    for p in proxies.values():
        p.shutdown()
    server.should_exit = True
    thread.join(5)
    app.state.worker.stop()
    app.state.vault.lock()
    model.close()


@pytest.mark.skipif(not CHROME.exists(), reason="needs Google Chrome")
def test_the_administrator_unlocks_on_the_admin_port_staff_see_the_notice_then_sign_in_and_work(firm):
    app, urls, w2 = firm
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        admin = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        staff = browser.new_context(viewport={"width": 1280, "height": 900}).new_page()
        impostor = browser.new_context().new_page()

        # first-time setup on the admin port, as the VPN names alice
        admin.goto(urls["admin"] + "/setup")
        expect(admin.locator(".whoami")).to_contain_text("You are connected as alice")
        for field, value in (("passphrase", PASSPHRASE), ("passphrase2", PASSPHRASE), ("username", "avery"), ("password", PASSWORD)):
            admin.fill(f"[name={field}]", value)
        shot(admin, "setup")
        admin.click("text=Create database")
        avery_secret = admin.locator("code").inner_text().strip()
        pat_secret = add_account(app, "pat", "preparer")
        app.state.vault.lock()  # the app restarts after setup and asks for the passphrase

        # staff meet a notice naming who unlocks it, not a refusal; the page offers no passphrase field
        staff.goto(urls["staff"] + "/")
        expect(staff.locator(".notice h1")).to_have_text("The client database is locked")
        expect(staff.locator(".admins")).to_contain_text("alice")
        assert staff.locator("input[type=password]").count() == 0
        shot(staff, "staff-notice")
        staff.goto(urls["staff"] + "/unlock")
        expect(staff.locator("body")).to_contain_text("administrators")  # the staff address refuses the unlock page itself

        # a staff identity on the admin port is refused
        response = impostor.goto(urls["admin_as_staff"] + "/unlock")
        assert response.status == 403

        # the administrator unlocks on the admin port
        admin.goto(urls["admin"] + "/unlock")
        expect(admin.locator(".checkrow")).to_contain_text("encrypted disk")
        admin.fill("[name=passphrase]", PASSPHRASE)
        shot(admin, "unlock")
        admin.click("button.primary")
        admin.wait_for_url("**/login")

        # staff press Check now (the page would also reload itself) and sign in on the firm's private server page, then work
        staff.goto(urls["staff"] + "/")
        staff.wait_for_url("**/login")
        expect(staff.locator("h1")).to_have_text("Sign in to the firm's private server")
        shot(staff, "sign-in")
        staff.fill("[name=username]", "pat")
        staff.fill("[name=password]", PASSWORD)
        staff.fill("[name=code]", pyotp.TOTP(pat_secret).now())
        staff.click("button.primary")
        staff.wait_for_selector("#drop")
        cookie = [c for c in staff.context.cookies() if c["name"] == "sid"][0]
        assert cookie["secure"] and cookie["httpOnly"]
        staff.fill("#newclient", "Pat Example")
        staff.set_input_files("#pick", str(w2["path"]))
        expect(staff.locator("#notes li")).to_have_count(1)
        expect(staff.locator("#notes li")).to_have_count(0)
        for _ in range(300):
            if app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"):
                break
            staff.wait_for_timeout(200)
        assert app.state.vault.q("SELECT 1 FROM docs WHERE status='review'"), app.state.worker.last_error
        staff.goto(urls["staff"] + "/")
        expect(staff.locator("body")).to_contain_text("Example, Pat")

        # the settings page is the administrators' alone: the office administrator signs in on the admin port and finds the server fields
        admin.fill("[name=username]", "avery")
        admin.fill("[name=password]", PASSWORD)
        admin.fill("[name=code]", pyotp.TOTP(avery_secret).now())
        admin.click("button.primary")
        admin.goto(urls["admin"] + "/admin/settings")
        expect(admin.locator("textarea[name=admin_logins]")).to_have_value("alice")
        shot(admin, "settings")
        assert staff.goto(urls["staff"] + "/admin/settings").status == 403
        browser.close()
