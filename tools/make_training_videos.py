"""Record the numbered training videos from a simulated run of the intake app: real server, real encrypted database, real headless Chrome,
fake people only (four of the 25 made-up households of taxsim, whose SSNs are in the range SSA reserves for advertising).

    python -m taxsim.packet --only 01 02 03 17                         # the four households' documents, once
    python tools/make_training_videos.py --out DIR --tts-python PATH   # PATH: a Python that runs tools/narrate_kokoro.py

The model is the real local model (Ollama), read once through a recording proxy and replayed from disk, so a lesson never waits minutes for a
page; two documents carry a deliberately altered reading, and one page is forced to the class "other" (a 1099-INT photo the app cannot place), so the lessons can teach flagged fields, corrections and manual entry.
The made-up office has one account per role, and each lesson is done by the role allowed to do it: the office administrator sets the app up,
adds people and chooses their clients but never opens a client's documents; the preparer adds and corrects documents; only the reviewer approves.
Each lesson is narrated in the Kokoro voice, captioned on screen with the same words, and written as DIR/NN-name.mp4 with a .vtt captions file.
Pass --work with a neutral folder such as /tmp/pilot-demo: the Clients page shows the watched folder's full path.
Nothing leaves this Mac."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pyotp

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "pilot"))

from taipilot import auth, config, pipeline, review  # noqa: E402
from taipilot.web import create_app  # noqa: E402

PERSONAS = ROOT / "data" / "personas"
PASSPHRASE = "pilot demo passphrase 2027"
# The made-up office: one account per role the lessons show, each with its own password.
ACCOUNTS = {"morgan": ("admin", "demo administrator password"), "avery": ("preparer", "demo preparer password"), "riley": ("reviewer", "demo reviewer password")}
FAKE_SSN = re.compile(r"\b987-65-43(2\d)\b")
ANY_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
# At 1,600 pixels the review screen's status line, shortcuts and Approve button fit on one row; at 1,280 the status line wraps into a narrow column.
VIEW = {"width": 1600, "height": 900}
CAPTION = 110  # pixels at the bottom of the window kept for the caption bar: three lines of caption text

OVERLAY = """
(() => {
  // The app's content security policy forbids style elements and attributes; styles set through the CSSOM are allowed.
  const font = '-apple-system,Helvetica,Arial,sans-serif', reserve = %d;
  const make = (id, css) => { const d = document.createElement('div'); d.id = id; Object.assign(d.style, css); return d; };
  const boot = () => {
    if (document.getElementById('tai-cap')) return;
    // The sidebar and the review screen are as tall as the window; shortened, their bottom rows (Lock, Approve) stay above the caption bar.
    // A page that scrolls gets room under its end instead. The review screen must not scroll as a whole: pointing at its bottom row would
    // then lift the screen and show an empty band.
    const fit = `calc(100vh - ${reserve}px)`, side = document.querySelector('.side'), shell = document.querySelector('.shell');
    if (side) side.style.height = fit;
    if (document.body.classList.contains('review')) { const m = document.querySelector('main'); if (m) m.style.height = fit; if (shell) shell.style.minHeight = fit; }
    else document.body.style.paddingBottom = reserve + 'px';
    const cap = make('tai-cap', {position: 'fixed', left: '0', right: '0', bottom: '0', zIndex: '99999', minHeight: reserve + 'px', boxSizing: 'border-box', alignItems: 'center', justifyContent: 'center',
      background: '#141821', color: '#fff', font: '600 22px/1.35 ' + font, padding: '10px 40px', textAlign: 'center', pointerEvents: 'none'});
    cap.setAttribute('aria-hidden', 'true'); cap.textContent = sessionStorage.getItem('tai-cap') || ''; cap.style.display = cap.textContent ? 'flex' : 'none'; document.body.appendChild(cap);
    const dot = make('tai-dot', {position: 'fixed', zIndex: '100001', width: '22px', height: '22px', margin: '-4px 0 0 -4px', borderRadius: '50%%', border: '3px solid #e0412d', background: 'rgba(224,65,45,.25)', pointerEvents: 'none', left: '-50px', top: '-50px'});
    document.body.appendChild(dot);
    const pos = JSON.parse(sessionStorage.getItem('tai-pos') || '[-50,-50]'); dot.style.left = pos[0] + 'px'; dot.style.top = pos[1] + 'px';
    document.addEventListener('mousemove', e => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; sessionStorage.setItem('tai-pos', JSON.stringify([e.clientX, e.clientY])); }, true);
    const t = sessionStorage.getItem('tai-title');
    if (t) showTitle(JSON.parse(t));
  };
  window.__cap = text => { sessionStorage.setItem('tai-cap', text); const c = document.getElementById('tai-cap'); if (c) { c.textContent = text; c.style.display = text ? 'flex' : 'none'; } };
  window.showTitle = ([a, b]) => {
    const d = make('tai-title', {position: 'fixed', inset: '0', zIndex: '100000', background: '#1d2b4a', color: '#fff', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: '60px', font: '700 44px/1.3 ' + font});
    d.setAttribute('aria-hidden', 'true');
    const h = document.createElement('div'); h.textContent = a; const s = document.createElement('div'); s.textContent = b; Object.assign(s.style, {font: '500 24px/1.4 ' + font, opacity: '.8', marginTop: '18px'});
    d.append(h, s); document.body.appendChild(d);
  };
  window.__hideTitle = () => { sessionStorage.removeItem('tai-title'); const d = document.getElementById('tai-title'); if (d) d.remove(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
""" % CAPTION


class ReplayModel:
    """Stands in for the model server the app talks to. Every request goes to the real local model once; the answer is kept on disk and replayed
    on later runs (the model is deterministic: temperature 0 and a fixed seed), so a recording never waits minutes for a page.

    Three things are changed on purpose, so the lessons can teach flagged fields: a document may carry `misread` (fields both readings get wrong,
    the way a real model can) and `differ` (fields the second reading gets differently), and a document may be forced to the class "other".
    Documents are queued in upload order and each file holds one page, the same rule the app's own scripted stand-in uses."""

    def __init__(self, cache: Path, real_host: str = "http://127.0.0.1:11434"):
        import threading
        import urllib.request
        from http.server import BaseHTTPRequestHandler, HTTPServer

        self.docs, self.i, self.reads, self.cache, self.real = [], -1, 0, cache, real_host
        cache.mkdir(parents=True, exist_ok=True)
        outer = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                raw = self.rfile.read(int(self.headers["Content-Length"]))
                key = hashlib.sha256(raw).hexdigest()
                f = outer.cache / f"{key}.json"
                if not f.exists():
                    req = urllib.request.Request(f"{outer.real}{self.path}", raw, {"Content-Type": "application/json"})
                    with urllib.request.urlopen(req, timeout=1800) as r:
                        f.write_bytes(r.read())
                data = json.loads(f.read_bytes())
                content = json.loads(data["message"]["content"])
                body = json.loads(raw)
                props = body["format"].get("properties", {})
                if list(props) == ["form"]:
                    outer.i += 1
                    outer.reads = 0
                    doc = outer.docs[outer.i]
                    if doc.get("force_form"):
                        content = {"form": doc["force_form"]}
                else:
                    outer.reads += 1
                    doc = outer.docs[outer.i]
                    content.update(doc.get("misread", {}))
                    if outer.reads == 2:
                        content.update(doc.get("differ", {}))
                data["message"]["content"] = json.dumps(content)
                payload = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *a):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()


class Env:
    """The running app and everything the lessons share."""

    def __init__(self, work: Path, model):
        self.work = work
        self.settings = config.Settings(home=work / "home")
        self.settings.watch_dir = work / "inbox"
        self.settings.validate()
        self.model = model
        self.settings.ollama_host = self.model.url
        self.app = create_app(self.settings, filevault_check=lambda: True, start_worker=False)
        self.app.state.worker.poll = 0.2
        self.app.state.worker.start()
        import threading

        import uvicorn
        cfg = uvicorn.Config(self.app, host="127.0.0.1", port=0, log_level="error")
        self.server = uvicorn.Server(cfg)
        threading.Thread(target=self.server.run, daemon=True).start()
        while not self.server.started:
            time.sleep(0.05)
        self.url = f"http://127.0.0.1:{self.server.servers[0].sockets[0].getsockname()[1]}"
        self.secrets: dict[str, str] = {}
        self.steps: dict[str, int] = {}
        self.chowdhury_w2s: list[int] = []

    def state(self, username: str) -> Path:
        """Where a lesson keeps this person's signed-in browser, so a later lesson starts signed in as them."""
        return self.work / f"signed-in-{username}.json"

    def code(self, username: str) -> str:
        """A one-time code the app takes for this person now. A code works once per account and the app also takes the next 30-second step's,
        so a second sign-in uses that one, and waits only if it too was used."""
        totp = pyotp.TOTP(self.secrets[username])
        step = max(int(time.time() // 30), self.steps.get(username, 0) + 1)
        while step > int(time.time() // 30) + 1:
            time.sleep(1)
        self.steps[username] = step
        return totp.at(step * 30)

    @property
    def vault(self):
        return self.app.state.vault

    def client_id(self, name: str) -> int:
        return self.vault.one("SELECT id FROM clients WHERE name=?", (name,))["id"]

    def doc_id(self, client: str, form_type: str) -> int:
        return self.vault.one("SELECT id FROM docs WHERE client_id=? AND form_type=? ORDER BY id", (self.client_id(client), form_type))["id"]

    def close(self):
        self.server.should_exit = True
        self.app.state.worker.stop()
        self.vault.lock()
        self.model.close()

    # ---- seeding: the documents of the other three households, read by the real pipeline
    def doc(self, persona: str, doc_id: str, quality: str = "clean", misread: dict | None = None, differ: dict | None = None, force_form: str | None = None):
        return {"path": next((PERSONAS / persona / doc_id).glob(f"{quality}-p1.*")), "misread": misread or {}, "differ": differ or {}, "force_form": force_form}

    def ingest(self, client: str, d: dict) -> int:
        """Queue one document the way the scanner's watched folder does and wait until it is read; returns its document id."""
        self.model.docs.append(d)
        cid = pipeline.client_id_for(self.vault, client)
        fid, _ = pipeline.ingest(self.vault, cid, d["path"].name, d["path"].read_bytes(), "watched folder", "watched folder")
        deadline = time.time() + 3600
        while time.time() < deadline:
            r = self.vault.one("SELECT status FROM files WHERE id=?", (fid,))
            if r["status"] in ("done", "error"):
                break
            time.sleep(0.2)
        row = self.vault.one("SELECT id FROM docs WHERE file_id=? ORDER BY id", (fid,))
        if row is None:
            raise RuntimeError(f"{d['path']} produced no document: {self.app.state.worker.last_error}")
        return row["id"]


class Lesson:
    """A numbered lesson: a list of (narration, action) steps. In a dry run only the narration is collected.

    `user` is the person whose signed-in browser the lesson starts with (None: signed out), `start` the page it opens on, and `before` work done
    off camera before the recording starts."""

    def __init__(self, env: Env, number: int, slug: str, title: str, subtitle: str, dry: bool):
        self.env, self.number, self.slug, self.title, self.subtitle, self.dry = env, number, slug, title, subtitle, dry
        self.texts: list[str] = [f"Lesson {number}. {title}."]
        self.steps: list[tuple[str, object]] = []
        self.page = None
        self.user: str | None = None
        self.start = "/"
        self.before = None

    def say(self, text: str, action=None):
        self.texts.append(text)
        self.steps.append((text, action))

    # --- visible actions, written to be watched: the pointer moves, typing is slow
    def point(self, loc):
        # Centered, never at the window's edge: the caption bar covers the bottom of the window.
        loc.evaluate("e => e.scrollIntoView({block: 'center'})")
        box = loc.bounding_box()
        if box:
            self.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=18)

    def click(self, loc):
        self.point(loc)
        time.sleep(0.25)
        loc.click()

    def scroll_to_end(self):
        self.page.evaluate("window.scrollTo({top: document.documentElement.scrollHeight, behavior: 'smooth'})")
        time.sleep(2.5)

    def select(self, loc):
        """Move the pointer to a review row and make it the current field; a click can land on its read-only input, which does not select the row."""
        self.point(loc)
        time.sleep(0.25)
        loc.focus()

    def type(self, loc, text, delay=70):
        self.click(loc)
        loc.press_sequentially(text, delay=delay)

    def key(self, k, pause=0.6):
        self.page.keyboard.press(k)
        time.sleep(pause)

    def sign_in(self, username: str, then: str):
        """Type the person's user name, password and current one-time code, press Sign in, wait for the selector `then`, and keep the signed-in
        browser for later lessons."""
        self.type(self.page.locator("[name=username]"), username)
        self.type(self.page.locator("[name=password]"), ACCOUNTS[username][1], 45)
        self.type(self.page.locator("[name=code]"), self.env.code(username), 120)
        self.click(self.page.get_by_role("button", name="Sign in"))
        self.page.wait_for_selector(then)
        self.page.context.storage_state(path=str(self.env.state(username)))


def seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout)


def vtt_time(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}"


# =================================================================== the lessons
LESSONS = []


def lesson(number, slug, title, audience):
    def deco(fn):
        LESSONS.append((number, slug, title, audience, fn))
        return fn
    return deco


def maria_doc(env):
    """Maria's W-2 as a clean scan. Both readings add a stray full stop to the employer name (a mistake nothing flags), and the second reading
    gets box 2 differently (a flagged field)."""
    return env.doc("01-maria-alvarez", "w2-agency", "clean", misread={"employer_name": "Bronx Riverside Home Care Agency Inc.."}, differ={"box2_federal_withheld": "310.00"})


def seed_households(env):
    """The other three households, scanned into the watched folder during the week and read by the real pipeline. A client made this way is
    assigned to nobody until the administrator chooses who may open it, which lesson 2 shows."""
    e = env
    e.ingest("James Brennan", e.doc("02-james-brennan", "w2-kestrel"))
    e.ingest("James Brennan", e.doc("02-james-brennan", "1099int-lantern", "phone", force_form="other"))
    e.rosa_w2 = e.ingest("Rosa Delgado", e.doc("17-rosa-delgado", "w2-calderone", misread={"box4_ss_tax": "2,582.00"}))
    e.ingest("Rosa Delgado", e.doc("17-rosa-delgado", "1099nec-bayside"))
    e.chowdhury_w2s = [e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "w2-eastview")),
                       e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "w2-flushing"))]
    e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "1098-northbridge"))


def approve_chowdhury_w2s(env):
    """The reviewer approved the Chowdhurys' two W-2s earlier in the week; the 1098 stays open so the hand-off lesson can show a form left out."""
    for did in env.chowdhury_w2s:
        for r in env.vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,)):
            if review.needs_confirm(r):
                review.confirm_field(env.vault, "riley", did, r["path"])
        review.approve_doc(env.vault, "riley", did)


@lesson(1, "set-up-the-app", "Set up the app", "the office administrator")
def lesson_1(l, env):
    l.start = "/setup"
    l.say("Welcome to Tax Intake. It reads your clients' W-2s and 1099s on this Mac, checks them, and lets your staff confirm every value before it goes into your tax software. "
          "Nothing about a client leaves this computer. Everyone in these videos is made up.", lambda: l.point(l.page.locator("h1")))
    l.say("The first time, you create the encrypted client database. Choose a database passphrase. It is typed each time the app starts and never saved, "
          "so write it down and keep it in the firm's safe.",
          lambda: (l.type(l.page.locator("[name=passphrase]"), PASSPHRASE, 35), l.type(l.page.locator("[name=passphrase2]"), PASSPHRASE, 35)))
    l.say("Next, the office administrator's account. The administrator adds the staff and chooses which clients each person may open, but cannot open client documents. "
          "Choose a user name and a long password.",
          lambda: (l.type(l.page.locator("[name=username]"), "morgan"), l.type(l.page.locator("[name=password]"), ACCOUNTS["morgan"][1], 45)))

    def create():
        l.click(l.page.get_by_role("button", name="Create database"))
        l.page.wait_for_selector("code")
        env.secrets["morgan"] = l.page.locator("code").inner_text().strip()
        l.point(l.page.locator(".qr"))
    l.say("Press Create database. The app shows a QR code to scan with an authenticator app on the administrator's phone. It is shown once.", create)

    def to_login():
        l.page.wait_for_timeout(800)
        l.click(l.page.get_by_role("link", name="Continue"))
        l.page.wait_for_url("**/login")
    l.say("Once it is scanned, press Continue.", to_login)
    l.say("To sign in, type the user name, the password, and the six-digit code from the phone. The code changes every thirty seconds and works once.",
          lambda: (l.type(l.page.locator("[name=username]"), "morgan"), l.type(l.page.locator("[name=password]"), ACCOUNTS["morgan"][1], 45),
                   l.type(l.page.locator("[name=code]"), env.code("morgan"), 120)))

    def sign_in():
        l.click(l.page.get_by_role("button", name="Sign in"))
        l.page.wait_for_selector("h1:text-is('People')")
        l.page.context.storage_state(path=str(env.state("morgan")))
        l.point(l.page.locator(".side nav"))
    l.say("Press Sign in. The administrator starts on the People page. The bar on the left lists the pages your role can open, and the steps under it show where this page fits.", sign_in)
    l.say("Each person has one role. A preparer works on the clients given to them. A reviewer does the same, and is the only one who approves a form. An auditor reads the audit log.",
          lambda: l.click(l.page.locator("summary", has_text="What each role can do")))
    l.say("As administrator you never see a client's documents. The audit log records every account and every client you give someone, and the auditor checks it. "
          "Next lesson: adding your staff.", lambda: l.point(l.page.locator(".intro strong").first))


@lesson(2, "add-staff-and-clients", "Add your staff and choose their clients", "the office administrator")
def lesson_2(l, env):
    l.user, l.start, l.before = "morgan", "/admin", lambda: seed_households(env)
    add = "form[action='/admin/preparers']"

    def add_person(username, role, then):
        l.type(l.page.locator(f"{add} [name=username]"), username)
        l.type(l.page.locator(f"{add} [name=password]"), ACCOUNTS[username][1], 40)
        l.point(l.page.locator(f"{add} [name=role]"))
        l.page.locator(f"{add} [name=role]").select_option(role)
        l.page.wait_for_timeout(500)
        if then:
            then()

    def press_add(username):
        l.click(l.page.get_by_role("button", name="Add person"))
        l.page.wait_for_selector("code")
        env.secrets[username] = l.page.locator("code").inner_text().strip()
        l.point(l.page.locator(".qr"))

    def to_people():
        l.click(l.page.get_by_role("link", name="Continue"))
        l.page.wait_for_selector("h1:text-is('People')")

    l.say("Under Add a person, type a user name and a long password, and pick the role. Avery is a preparer.", lambda: add_person("avery", "preparer", None))
    l.say("Press Add person. The app shows Avery's QR code once. Avery scans it with an authenticator app on their own phone.", lambda: press_add("avery"))
    l.say("Press Continue, and add Riley the same way, as a reviewer. Riley will approve the forms.",
          lambda: (to_people(), add_person("riley", "reviewer", lambda: press_add("riley")), to_people()))
    l.say("Both are now in the table. A new person sees no clients until you choose them. Press the clients link in Avery's row.",
          lambda: (l.click(l.page.locator("tr", has_text="avery").get_by_role("link", name="0 clients, change")), l.page.wait_for_selector("#find")))
    l.say("This page lists the office's clients by last name. Three arrived this week through the scanner's watched folder. They wait here until you assign them.",
          lambda: l.point(l.page.locator("label.client").first))

    def tick_avery():
        l.type(l.page.locator("#find"), "Brennan", 90)
        l.page.wait_for_timeout(600)
        l.click(l.page.locator("label.client[data-last=Brennan] input"))
        l.page.locator("#find").fill("")
        l.page.locator("#find").dispatch_event("input")
        for last in ("Chowdhury", "Delgado"):
            l.click(l.page.locator(f"label.client[data-last={last}] input"))
        l.click(l.page.get_by_role("button", name="Save clients"))
        l.page.wait_for_selector("p.ok")
    l.say("In a long list, type part of a name in the search box. Tick each client Avery may open, then press Save clients.", tick_avery)

    def riley_clients():
        l.click(l.page.get_by_role("link", name="Back to people"))
        l.click(l.page.locator("tr", has_text="riley").get_by_role("link", name="0 clients, change"))
        l.page.wait_for_selector("#find")
        for last in ("Brennan", "Chowdhury", "Delgado"):
            l.click(l.page.locator(f"label.client[data-last={last}] input"))
        l.click(l.page.get_by_role("button", name="Save clients"))
        l.page.wait_for_selector("p.ok")
    l.say("Clients not ticked are invisible to Avery: they are in none of Avery's lists, and their pages answer Not found. Give Riley the same three clients.", riley_clients)
    l.say("A client Avery adds later is Avery's automatically. When someone leaves, Turn off signs them out at once, and New one-time-code key replaces a lost phone. "
          "Next lesson: a preparer adds documents.",
          lambda: (l.click(l.page.get_by_role("link", name="Back to people")), l.point(l.page.locator("tr", has_text="avery").get_by_role("button", name="Turn off"))))


@lesson(3, "sign-in-and-add-documents", "Sign in and add a client's documents", "preparers and reviewers")
def lesson_3(l, env):
    l.start = "/login"
    maria = None if l.dry else maria_doc(env)
    l.say("Preparers and reviewers sign in the same way. Avery, a preparer, types their own user name and password, and the six-digit code from their phone.",
          lambda: l.sign_in("avery", "#drop"))
    l.say("This is Your clients. You see only the clients assigned to you. The strip at the top says the local model is ready, and that nothing is uploaded.",
          lambda: l.point(l.page.locator(".modelstrip")))
    l.say("A client brings documents. Type their name in the New client name box. We will add Maria Alvarez, a made-up home health aide.",
          lambda: l.type(l.page.locator("#newclient"), "Maria Alvarez"))

    def choose():
        env.model.docs.append(maria)
        l.point(l.page.locator("#drop"))
        l.page.set_input_files("#pick", str(maria["path"]))
        l.page.wait_for_selector("#notes li", timeout=20000)
    l.say("Drop the files on the box, or press choose files. PDF, JPG, PNG and HEIC all work, including a phone photo. This one is a scan of her W-2.", choose)

    def wait_read():
        deadline = time.time() + 120
        while time.time() < deadline:
            r = env.vault.one("SELECT f.status FROM files f JOIN clients c ON c.id=f.client_id WHERE c.name='Maria Alvarez'")
            if r and r["status"] in ("done", "error"):
                break
            time.sleep(0.3)
        l.page.wait_for_timeout(1000)
        l.page.goto("/")
        l.page.wait_for_selector("#drop")
    l.say("The page confirms the file is stored. The local model reads it twice, at two image sizes, and the Mac's own text reader finds each value on the page. "
          "This takes a few minutes a page, and you can keep working.", wait_read)
    l.say("Maria is now in your list, with a document to review. In a long list, use the search box, the status chips or the letters A to Z. Open Maria.",
          lambda: (l.point(l.page.locator(".chips")), l.page.wait_for_timeout(600), l.click(l.page.get_by_role("link", name="Alvarez, Maria"))))
    l.say("Her page shows each document and its status, the checks across her documents, and the forms you expect from her. Next lesson: the review screen.",
          lambda: l.point(l.page.locator("article.doc").first))


@lesson(4, "the-review-screen", "The review screen", "preparers and reviewers")
def lesson_4(l, env):
    l.user = "avery"

    def open_doc():
        l.page.goto(f"/client/{env.client_id('Maria Alvarez')}")
        l.click(l.page.get_by_role("link", name="Review"))
        l.page.wait_for_selector(".field.current")
    l.say("Press Review. On the left is the page as it arrived. On the right are the values the local model read, in the order of the printed form.", open_doc)
    l.say("The outline on the page shows where the selected value is printed. Move down the list with the arrow keys, and the outline follows.",
          lambda: (l.page.locator(".field").first.focus(), [l.key("ArrowDown", 1.1) for _ in range(4)]))
    l.say("Press Source beside a value to zoom the page to it. Under each value, the app says whether it matches the printed page. Fit shows the whole page again.",
          lambda: (l.click(l.page.locator(".field.current button.source")), l.page.wait_for_timeout(4500), l.click(l.page.locator("#fit"))))
    l.say("The line above the list counts the values that match the page, and those that need you. A value is flagged when the two readings disagree, "
          "or when a built-in check fails, such as tax that does not fit the wages.", lambda: l.point(l.page.locator("#counts")))
    l.say("Press N to jump to the next flagged value. Here, federal tax withheld was read two different ways, and the flag says so.",
          lambda: (l.page.locator(".field").first.focus(), l.key("n", 1.5)))
    l.say("One reading says four hundred ten dollars and the other three hundred ten. The page decides. The keys are listed at the bottom of the screen. "
          "Next lesson: deciding flagged values.", lambda: l.point(l.page.locator(".keys")))


@lesson(5, "decide-and-correct", "Decide flagged values and fix mistakes", "preparers and reviewers")
def lesson_5(l, env):
    l.user = "avery"

    def to_doc():
        l.page.goto(f"/doc/{env.doc_id('Maria Alvarez', 'w2')}")
        l.page.wait_for_selector(".field.current")
        l.select(l.page.locator(".field[data-path=box2_federal_withheld]"))
        l.page.wait_for_timeout(800)
    l.say("Back on Maria's W-2, at the flagged value. The printed page says four hundred ten dollars, which is the value shown.", to_doc)
    l.say("Press Keep, or the Enter key. Keeping means you looked and agree. It goes into the audit log with your name and the time.",
          lambda: (l.click(l.page.locator(".field[data-path=box2_federal_withheld] .keep")), l.page.wait_for_timeout(1200)))
    l.say("A form with no flags is not necessarily right. When both readings make the same mistake, nothing is flagged, so you still read every value against the page.",
          lambda: l.page.wait_for_timeout(500))
    # The employer name is longer than its cell, so the stray full stops show only at the end of the open value. The caret is put there
    # directly: on a Mac the End key scrolls the review list to its last row instead, which takes the value off screen.
    def show_end():
        l.select(l.page.locator(".field[data-path=employer_name]"))
        l.page.wait_for_timeout(600)
        l.key("f", 0.8)
        l.page.locator(".field[data-path=employer_name] .val").evaluate("e => { e.setSelectionRange(e.value.length, e.value.length); e.scrollLeft = e.scrollWidth; }")
        l.page.wait_for_timeout(3000)
    l.say("Here is such a mistake. The employer name is too long to show in full. Press Correct, or the F key, and the value opens for typing. "
          "It ends in two full stops, but the page shows I N C with no full stop.", show_end)
    l.say("Type the right name over it, and press Enter to save.",
          lambda: (l.key("ControlOrMeta+a", 0.3), l.page.keyboard.type("Bronx Riverside Home Care Agency Inc", delay=55), l.page.wait_for_timeout(500), l.key("Enter", 1.5)))
    l.say("The correction is saved, and the original reading stays in the audit log beside it. Press Escape while typing to leave the value as it was.",
          lambda: l.page.wait_for_timeout(500))
    l.say("A preparer does not approve. Once every flagged value is decided, the form waits for a reviewer, as the line at the bottom says. Next lesson: a page the app cannot read.",
          lambda: l.point(l.page.locator(".actions span.muted").last))


@lesson(6, "manual-entry", "A page the app cannot read", "preparers and reviewers")
def lesson_6(l, env):
    l.user = "avery"
    l.say("Not every page is a form the app recognises. Open James Brennan. His second document says needs manual entry.",
          lambda: (l.page.goto("/"), l.click(l.page.get_by_role("link", name="Brennan, James")), l.page.wait_for_selector("article.doc"),
                   l.point(l.page.locator("article.doc", has_text="needs manual entry"))))
    l.say("The app could not tell what this page is. A crumpled page or a poor photo can do that, and the app never invents values for a page it does not understand. Open it.",
          lambda: (l.click(l.page.locator("article.doc", has_text="needs manual entry").get_by_role("link", name="Review")), l.page.wait_for_selector("#typefilter")))
    l.say("The page is on the left. On the right, the app asks which form this is. Type part of the form's name to shorten the list.",
          lambda: l.type(l.page.locator("#typefilter"), "1099", 120))
    l.say("This one is a 1099-INT. Pick it, and two buttons light up. Read it as that form sends the page to the local model again. Type the boxes by hand opens an empty form beside the page.",
          lambda: (l.click(l.page.locator("#typelist label", has_text="1099-INT")), l.page.wait_for_timeout(600), l.point(l.page.locator("#handbtn"))))
    l.say("Press Type the boxes by hand.", lambda: (l.click(l.page.locator("#handbtn")), l.page.wait_for_selector(".field.current")))
    l.say("Select a box, press Correct, type what the page shows, and press Enter. The interest income here is one thousand two hundred forty dollars.",
          lambda: (l.select(l.page.locator(".field[data-path=box1_interest_income]")), l.key("f", 0.8), l.page.keyboard.type("1,240.00", delay=90), l.key("Enter", 1.4)))
    l.say("What you type is checked by the same rules and approved the same way. A page that is not a form, such as a cover letter, you enter in your tax software as always. "
          "Next lesson: checks across a client's documents.", lambda: l.page.wait_for_timeout(500))


@lesson(7, "checks-across-documents", "Checks across a client's documents", "preparers and reviewers")
def lesson_7(l, env):
    l.user = "avery"
    l.say("Beyond each form, the app looks at a client's whole set of documents. Open Rosa Delgado.",
          lambda: (l.page.goto("/"), l.click(l.page.get_by_role("link", name="Delgado, Rosa")), l.page.wait_for_selector("input[name=exp_w2]")))

    def expected():
        l.type(l.page.locator("input[name=exp_w2]"), "2", 150)
        l.type(l.page.locator("input[name=exp_1099nec]"), "1", 150)
        l.click(l.page.locator("form[action$='/expected']").get_by_role("button", name="Save"))
        l.page.locator("ul.finds li", has_text="expected").wait_for()
    l.say("Under Forms expected from this client, type what the client told you to expect. Rosa mentioned two W-2s and one 1099-NEC. Press Save.", expected)
    l.say("Checks across documents now says a W-2 is missing. The app compares what you expected with what arrived. It is a prompt to ask the client, not a decision.",
          lambda: l.point(l.page.locator("ul.finds li", has_text="expected")))
    l.say("A check on one form names it. On Rosa's W-2, box 4, Social Security tax, should be six point two percent of boxes 3 and 7, and it is not. "
          "Show the boxes opens the page with those boxes outlined.",
          lambda: (l.point(l.page.locator("ul.finds li", has_text="box 4")), l.page.wait_for_timeout(800),
                   l.click(l.page.locator("ul.finds li", has_text="box 4").locator("a.showboxes")), l.page.wait_for_selector(".outline")))
    l.say("The link at the top goes back to the client. Read Checks across documents before you hand a client off. Next lesson: a reviewer approves a form.",
          lambda: (l.click(l.page.locator(".bar a").first), l.page.wait_for_selector("ul.finds"), l.point(l.page.locator("ul.finds"))))


@lesson(8, "approve-a-form", "Approve a form", "reviewers")
def lesson_8(l, env):
    l.start, l.before = "/login", lambda: review.correct_field(env.vault, "avery", env.rosa_w2, "box4_ss_tax", "2,852.00")  # a reviewer cannot correct a value; the preparer did, before the form came to review
    l.say("This lesson is for reviewers, the only role that approves a form. Riley signs in the same way, with Riley's own password and code.",
          lambda: l.sign_in("riley", "#drop"))
    l.say("Open Rosa Delgado's W-2.",
          lambda: (l.click(l.page.get_by_role("link", name="Delgado, Rosa")), l.click(l.page.locator("article.doc", has_text="W-2").get_by_role("link", name="Review")),
                   l.page.wait_for_selector(".field.current")))
    l.say("Approve this form stays grey while a flagged value is open, and the line beside it says how many are left. A flagged value always gets a person's decision.",
          lambda: l.point(l.page.locator("#approve")))
    l.say("Social Security tax was misread as two thousand five hundred eighty-two dollars. Avery, the preparer, corrected it to two thousand eight hundred fifty-two, "
          "and the row says who changed it and what the model read. Reviewers do not change values; check each one against the page.",
          lambda: (l.page.locator(".field").first.focus(), l.select(l.page.locator(".field[data-path=box4_ss_tax]")), l.point(l.page.locator(".field[data-path=box4_ss_tax] .changed"))))
    l.say("One more value is flagged. The two readings of box 14b disagreed: one said one oh two, and the other was blank. The page shows one oh two, the code for a restaurant server. Press Keep.",
          lambda: (l.select(l.page.locator(".field[data-path=box14b_tipped_occupation_codes]")), l.page.wait_for_timeout(700),
                   l.click(l.page.locator(".field[data-path=box14b_tipped_occupation_codes] .keep")), l.page.wait_for_timeout(1000)))
    l.say("No flag is left, so Approve this form turns blue. Check the rest of the form against the page, then press it. Every value is recorded as approved by you.",
          lambda: (l.click(l.page.locator("#approve")), l.page.wait_for_selector(".pill.approved")))
    l.say("A reviewer can press Reopen for changes to send a form back to review, which is logged too. Only approved values reach the entry sheet. Next lesson: the hand-off.",
          lambda: l.point(l.page.get_by_role("button", name="Reopen for changes")))


@lesson(9, "hand-off-and-lock", "Hand off to your tax software", "preparers and reviewers")
def lesson_9(l, env):
    l.user, l.before = "avery", lambda: approve_chowdhury_w2s(env)
    l.say("This app files nothing. Your tax software still calculates and files the return. The app hands you the approved values in the order your software asks for them. "
          "Open Hand off.", lambda: (l.click(l.page.locator(".side nav a", has_text="Hand off")), l.page.wait_for_selector("table.clients")))
    l.say("Riley approved the Chowdhurys' two W-2s this week. Their mortgage statement is not approved yet. Press Open entry sheet in their row.",
          lambda: (l.point(l.page.locator("tr", has_text="Chowdhury")), l.page.wait_for_timeout(600),
                   l.click(l.page.locator("tr", has_text="Chowdhury").get_by_role("link", name="Open entry sheet")), l.page.wait_for_selector("table.sheet")))
    l.say("Pick your tax software under Screen order, and press Show. The approved values are listed in the order of that program's entry screens.",
          lambda: (l.point(l.page.locator("#sw")), l.page.locator("#sw").select_option("lacerte"), l.click(l.page.get_by_role("button", name="Show")),
                   l.page.wait_for_selector("table.sheet")))
    l.say("Press Copy beside a value, switch to your tax software, and paste. Then come back for the next one.", lambda: l.click(l.page.locator("button.copy").first))

    def source():
        b = l.page.locator("table.sheet button.source").first
        l.click(b)
        l.page.wait_for_selector("tr.croprow:not([hidden]) img")
        l.point(l.page.locator("tr.croprow:not([hidden]) img"))
    l.say("Press Source to see the place on the original page where that number is printed, so you can confirm it before you type it in.", source)
    l.say("You can also download the sheet as a PDF or a spreadsheet. It holds full Social Security numbers, so delete the download once the data is entered. Every download is logged.",
          lambda: l.point(l.page.get_by_role("link", name="Download PDF")))
    l.say("At the bottom, the 1098, their mortgage interest statement, is listed as not included, because it is not approved yet. Nothing is left behind unnoticed.", lambda: l.scroll_to_end())

    def lock():
        # The pointer rests just right of the button while the narration names it: hovered, the button's background turns as light as its
        # label, and the word Lock disappears.
        box = l.page.locator("button.lockbtn").bounding_box()
        l.page.mouse.move(box["x"] + box["width"] + 12, box["y"] + box["height"] / 2, steps=18)
        l.page.wait_for_timeout(4000)
        l.click(l.page.locator("button.lockbtn"))
        l.page.wait_for_selector("text=Unlock the client database")
    l.say("When you leave the desk, press Lock, at the bottom left. Everyone is signed out and the database key leaves memory. Lock at the end of every day. "
          "Next lesson, for the administrator: counts and the audit log.", lock)


@lesson(10, "counts-and-audit-log", "Weekly counts and the audit log", "the office administrator")
def lesson_10(l, env):
    l.start = "/unlock"
    l.say("This lesson is for the administrator. After a lock or a restart, the app asks for the database passphrase first.",
          lambda: (l.type(l.page.locator("[name=passphrase]"), PASSPHRASE, 35), l.click(l.page.get_by_role("button", name="Unlock")), l.page.wait_for_url("**/login")))
    l.say("Then sign in with your own password and code.", lambda: l.sign_in("morgan", "h1:text-is('People')"))
    l.say("Open Weekly counts. During the pilot, one small report leaves the firm each week. It holds counts only. There are no names, no identification numbers and no amounts.",
          lambda: (l.click(l.page.locator(".side nav a", has_text="Weekly counts")), l.page.wait_for_selector(".tiles")))

    def save_report():
        l.scroll_to_end()
        l.click(l.page.get_by_role("button", name="Save this week's report"))
        l.point(l.page.locator("p.ok", has_text="Saved to"))
    l.say("Press Save this week's report. It is written to the reports folder on this Mac. The app sends nothing; you read the file and send it yourself.", save_report)
    l.say("Open Audit log. Every sign-in, every opened document, correction, approval and download is here, with the person and the time. Typed values are withheld.",
          lambda: (l.click(l.page.locator(".side nav a", has_text="Audit log")), l.page.wait_for_selector("table.audit")))

    def accounts():
        l.point(l.page.locator("select[name=action]"))
        l.page.locator("select[name=action]").select_option("add_account")
        l.click(l.page.get_by_role("button", name="Show"))
        l.page.wait_for_selector("table.audit td:text-is('add_account')")
    l.say("Each entry is chained to the one before, and the page says whether the chain is intact. Filter by person or action. Here are the accounts you added.", accounts)
    l.say("An auditor sees this page and nothing else, and reviews these account and assignment entries. That is the check on the administrator.",
          lambda: l.point(l.page.locator(".tile", has_text="Chain check")))
    l.say("Settings, linked from the People page, opens on this Mac only: the office address, the watched folder, the model and the port. That is the end of the training. "
          "Keep the install-day checklist beside the desk.",
          lambda: (l.click(l.page.locator(".side nav a", has_text="People")), l.point(l.page.get_by_role("link", name="Settings: office address, watched folder, model, text reader, port"))))


def build_lessons(env: Env, dry: bool) -> list[Lesson]:
    out = []
    for number, slug, title, audience, fn in LESSONS:
        l = Lesson(env, number, slug, title, f"Tax Intake training, lesson {number} of {len(LESSONS)}, for {audience}", dry)
        fn(l, env)
        out.append(l)
    return out


# =================================================================== recording
def narrate(env: Env, lessons, tts_python: str, voice: str, cache: Path) -> dict[str, Path]:
    cache.mkdir(parents=True, exist_ok=True)
    jobs, paths = [], {}
    for l in lessons:
        for t in l.texts:
            h = hashlib.sha1(f"{voice}|{t}".encode()).hexdigest()[:16]
            p = cache / f"{h}.wav"
            paths[t] = p
            if not p.exists():
                jobs.append({"text": t, "out": str(p)})
    if jobs:
        jf = cache / "jobs.json"
        jf.write_text(json.dumps(jobs))
        subprocess.run([tts_python, str(ROOT / "tools" / "narrate_kokoro.py"), str(jf), "--voice", voice], check=True)
    return paths


def context_options(env: Env, lesson: Lesson) -> dict:
    kw = {"viewport": VIEW, "base_url": env.url}
    if lesson.user:
        kw["storage_state"] = str(env.state(lesson.user))
    return kw


def walk(env: Env) -> list[int]:
    """Run every lesson's actions against the app in Chrome the way record() does, with no narration, captions or video and no waiting for
    speech. The tests use it to learn that a screen change broke a lesson. Returns the lesson numbers that ran."""
    from playwright.sync_api import sync_playwright

    ran = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for lesson in build_lessons(env, dry=False):
            if lesson.before:
                lesson.before()
            ctx = browser.new_context(**context_options(env, lesson))
            ctx.set_default_timeout(20000)
            lesson.page = ctx.new_page()
            lesson.page.goto(lesson.start)
            for _, action in lesson.steps:
                if action:
                    action()
            ctx.close()
            ran.append(lesson.number)
        browser.close()
    return ran


def record(env: Env, lesson: Lesson, audio: dict[str, Path], out: Path, tmp: Path):
    from playwright.sync_api import sync_playwright

    vdir = tmp / f"video-{lesson.number:02d}"
    shutil.rmtree(vdir, ignore_errors=True)
    if lesson.before:
        lesson.before()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        ctx = browser.new_context(**context_options(env, lesson), record_video_dir=str(vdir), record_video_size=VIEW)
        ctx.set_default_timeout(20000)
        ctx.add_init_script(OVERLAY)
        origin = time.time()
        page = ctx.new_page()
        lesson.page = page
        page.goto(lesson.start)
        title_text = lesson.texts[0]
        page.evaluate("t => { sessionStorage.setItem('tai-title', JSON.stringify(t)); showTitle(t); }", [f"Lesson {lesson.number}: {lesson.title}", lesson.subtitle])
        cues = []
        t = time.time() - origin
        cues.append((t, title_text, audio[title_text]))
        page.evaluate("t => __cap(t)", title_text)
        time.sleep(seconds(audio[title_text]) + 0.8)
        page.evaluate("__hideTitle()")
        for text, action in lesson.steps:
            page.evaluate("t => __cap(t)", text)
            start = time.time()
            cues.append((start - origin, text, audio[text]))
            if action:
                action()
            rest = seconds(audio[text]) + 0.7 - (time.time() - start)
            if rest > 0:
                time.sleep(rest)
        time.sleep(1.2)
        end = time.time() - origin
        page.close()
        ctx.close()
        browser.close()
    webm = next(vdir.glob("*.webm"))
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(webm)]
    for _, _, a in cues:
        cmd += ["-i", str(a)]
    chains = [f"[{i + 1}:a]adelay={int(max(0, c[0]) * 1000 + 250)}:all=1[a{i}]" for i, c in enumerate(cues)]
    mix = "".join(f"[a{i}]" for i in range(len(cues))) + f"amix=inputs={len(cues)}:normalize=0:dropout_transition=0[aout]"
    cmd += ["-filter_complex", ";".join(chains + [mix]), "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "24", "-crf", "26",
            "-preset", "medium", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", "-shortest", str(out)]
    subprocess.run(cmd, check=True)
    lines = ["WEBVTT", ""]
    for i, (c, text, a) in enumerate(cues):
        s = c + 0.25
        lines += [str(i + 1), f"{vtt_time(s)} --> {vtt_time(s + seconds(a))}", text, ""]
    out.with_suffix(".vtt").write_text("\n".join(lines))
    return end


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--tts-python", required=True, help="a Python that can run tools/narrate_kokoro.py")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--cache", type=Path, help="where the model's answers are kept (default: inside the working folder)")
    ap.add_argument("--warm", action="store_true", help="only read every household document through the real model to fill the cache")
    ap.add_argument("--work", type=Path, help="working folder (default: a new temporary one)")
    a = ap.parse_args(argv)
    if not (PERSONAS / "01-maria-alvarez").exists():
        sys.exit("Build the household documents first: python -m taxsim.packet --only 01 02 03 17")
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.work or Path(tempfile.mkdtemp(prefix="tai-videos-"))
    work.mkdir(parents=True, exist_ok=True)
    env = Env(work, ReplayModel(a.cache or work / "model-cache"))
    try:
        if a.warm:
            env.vault.create(PASSPHRASE)
            auth.add_preparer(env.vault, "morgan", ACCOUNTS["morgan"][1], role="admin")
            seed_households(env)
            env.ingest("Maria Alvarez", maria_doc(env))
            print("model answers kept:", len(list(env.model.cache.glob("*.json"))))
            return 0
        audio = narrate(env, build_lessons(env, dry=True), a.tts_python, a.voice, work / "audio")
        lessons = build_lessons(env, dry=False)
        for l in lessons:
            out = a.out / f"{l.number:02d}-{l.slug}.mp4"
            end = record(env, l, audio, out, work)
            print(f"{out.name}: {end:.0f} s", flush=True)
        bad = [s for s in {m for r in env.vault.q("SELECT value_read v FROM fields WHERE value_read IS NOT NULL") for m in ANY_SSN.findall(r["v"])} if not FAKE_SSN.fullmatch(s)]
        if bad:
            print("NOT RESERVED-RANGE SSNs IN THE RUN:", bad)
            return 1
        print("every SSN in the run is in 987-65-4320 to 987-65-4329")
    finally:
        env.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
