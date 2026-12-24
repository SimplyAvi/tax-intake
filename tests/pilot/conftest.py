import json
import re
import threading
import time

import pyotp
import pytest
import uvicorn
from fastapi.testclient import TestClient

from taibench import generate
from taipilot import config, forms
from taipilot.web import create_app

LOCAL = ("127.0.0.1", 50000)
PASSPHRASE = "correct horse battery staple"
PASSWORD = "a long preparer password"


@pytest.fixture(scope="session")
def synthetic(tmp_path_factory):
    """A small synthetic document set built by the bench generator from the real blank IRS PDFs; fake people only."""
    out = tmp_path_factory.mktemp("synthetic")
    generate.main(["--out", str(out), "--count", "40", "--jobs", "1", "--only", "w2_2026,irs_1099int,irs_1099r,irs_1099div,irs_1098,nec_dec2026"])
    rows = [json.loads(line) for line in open(out / "manifest.jsonl")]

    def get(form_type, n=0):
        r = [x for x in rows if x["form_type"] == form_type][n]
        truth = json.loads((out / r["truth"]).read_text())["fields"]
        return {"form": form_type, "truth": truth, "path": out / r["images"]["clean"][0], "phone": out / r["images"]["phone"][0]}

    return get


@pytest.fixture
def settings(tmp_path):
    s = config.Settings(home=tmp_path / "home")
    s.watch_dir = tmp_path / "inbox"
    return s.validate()


@pytest.fixture
def app(settings):
    a = create_app(settings, filevault_check=lambda: True, start_worker=False)
    yield a
    a.state.vault.lock()


def local(app):
    return TestClient(app, base_url="http://127.0.0.1", client=LOCAL, follow_redirects=False)


@pytest.fixture
def client(app):
    return local(app)


def setup_firm(client, username="avery", password=PASSWORD):
    r = client.post("/setup", data={"passphrase": PASSPHRASE, "passphrase2": PASSPHRASE, "username": username, "password": password})
    assert r.status_code == 200, r.text
    return client.app.state.vault.one("SELECT totp_secret FROM preparers WHERE username=?", (username,))["totp_secret"]


_last_code = {}


def sign_in(client, secret, username="avery", password=PASSWORD):
    """Sign in with a fresh one-time code (a code works once, so wait for the next 30-second step if this secret used the current one)."""
    t = pyotp.TOTP(secret)
    while _last_code.get(secret) == t.now():
        time.sleep(1)
    code = t.now()
    _last_code[secret] = code
    r = client.post("/login", data={"username": username, "password": password, "code": code})
    assert r.status_code == 303, r.text
    return client.cookies.get("sid")


def add_account(app, username, role, password=PASSWORD):
    """An account made the way the administrator's page makes it; returns its one-time-code secret."""
    from taipilot import auth
    return auth.add_preparer(app.state.vault, username, password, role)


def assign(app, username, *client_ids):
    v = app.state.vault
    pid = v.one("SELECT id FROM preparers WHERE username=?", (username,))["id"]
    for cid in client_ids:
        v.x("INSERT OR IGNORE INTO assignments(preparer_id, client_id) VALUES(?,?)", (pid, cid))


def session_as(app, username, role, *client_ids, password=PASSWORD):
    """A signed-in browser stand-in for a new account with the role, assigned the given clients."""
    secret = add_account(app, username, role, password)
    assign(app, username, *client_ids)
    c = local(app)
    sign_in(c, secret, username, password)
    return c


@pytest.fixture
def signed_in(client):
    secret = setup_firm(client)
    sign_in(client, secret)
    return client


@pytest.fixture
def reviewer_in(app):
    """A reviewer with no clients yet, beside the office administrator the setup page made."""
    setup_firm(local(app))
    return session_as(app, "riley", "reviewer")


def names_in(html):
    """The client names a list or the assignment page shows, as "Last, First" in the order shown."""
    return [f"{last}, {first}" if first else last for last, first in re.findall(r"<strong>([^<]+)</strong>(?:, ([^<]*?))?(?=</a>|<code>)", html)]


def csrf_of(client):
    s = client.app.state.sessions._s[client.cookies.get("sid")]
    return s.csrf


class LiveServer:
    """The app on a real localhost socket, for the browser tests."""

    def __init__(self, app):
        cfg = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error")
        self.server = uvicorn.Server(cfg)
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        while not self.server.started:
            time.sleep(0.05)
        self.port = self.server.servers[0].sockets[0].getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def close(self):
        self.server.should_exit = True
        self.thread.join(5)


@pytest.fixture
def vault(settings):
    from taipilot.vault import Vault
    v = Vault(settings)
    v.create(PASSPHRASE)
    yield v
    v.lock()


def load_document(vault, settings, model, synthetic_doc, client="Test Client", name="doc.png", quality="path"):
    """Upload one synthetic image, let the app read it against the scripted model, return its document id."""
    from taipilot import pipeline
    settings.ollama_host = model.url
    cid = pipeline.client_id_for(vault, client)
    fid, _ = pipeline.ingest(vault, cid, name, synthetic_doc[quality].read_bytes(), "upload", "avery")
    pipeline.process_file(vault, settings, fid)
    return vault.one("SELECT id FROM docs WHERE file_id=? ORDER BY id", (fid,))["id"]


def misread_as_1099int(truth_1099r):
    """The real model's answer when a clean 1099-R page was classified as a 1099-INT and read against its boxes (qwen3.8:27b, the pilot training run,
    persona 22): payer, recipient and account copied, the gross distribution put in box 1 interest income, every other box blank."""
    boxes = forms.schema_for("1099int")["properties"]
    out = {k: (truth_1099r.get(k) if k.startswith(("payer_", "recipient_", "account_")) else None) for k in boxes}
    out["box1_interest_income"] = truth_1099r["box1_gross_distribution"]
    return out
