"""Record the numbered training videos from a simulated run of the intake app: real server, real encrypted database, real headless Chrome,
fake people only (four of the 25 made-up households of taxsim, whose SSNs are in the range SSA reserves for advertising).

    python -m taxsim.packet --only 01 02 03 17                         # the four households' documents, once
    python tools/make_training_videos.py --out DIR --tts-python PATH   # PATH: a Python that runs tools/narrate_kokoro.py

The model is the real local model (Ollama), read once through a recording proxy and replayed from disk, so a lesson never waits minutes for a
page; two documents carry a deliberately altered reading, and one page is forced to the class "other" (a 1099-INT photo the app cannot place), so the lessons can teach flagged fields, corrections and manual entry.
Each lesson is narrated in the Kokoro voice, captioned on screen with the same words, and written as DIR/NN-name.mp4 with a .vtt captions file.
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
PASSWORD = "demo preparer password"
FAKE_SSN = re.compile(r"\b987-65-43(2\d)\b")
ANY_SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
VIEW = {"width": 1280, "height": 720}

OVERLAY = """
(() => {
  // The app's content security policy forbids style elements and attributes; styles set through the CSSOM are allowed.
  const font = '-apple-system,Helvetica,Arial,sans-serif';
  const make = (id, css) => { const d = document.createElement('div'); d.id = id; Object.assign(d.style, css); return d; };
  const boot = () => {
    if (document.getElementById('tai-cap')) return;
    const cap = make('tai-cap', {position: 'fixed', left: '0', right: '0', bottom: '0', zIndex: '99999', background: 'rgba(20,24,33,.92)', color: '#fff', font: '600 20px/1.35 ' + font, padding: '12px 28px', textAlign: 'center', pointerEvents: 'none'});
    document.body.style.paddingBottom = '84px'; cap.setAttribute('aria-hidden', 'true'); cap.textContent = sessionStorage.getItem('tai-cap') || ''; cap.style.display = cap.textContent ? 'block' : 'none'; document.body.appendChild(cap);
    const dot = make('tai-dot', {position: 'fixed', zIndex: '100001', width: '22px', height: '22px', margin: '-4px 0 0 -4px', borderRadius: '50%', border: '3px solid #e0412d', background: 'rgba(224,65,45,.25)', pointerEvents: 'none', left: '-50px', top: '-50px'});
    document.body.appendChild(dot);
    const pos = JSON.parse(sessionStorage.getItem('tai-pos') || '[-50,-50]'); dot.style.left = pos[0] + 'px'; dot.style.top = pos[1] + 'px';
    document.addEventListener('mousemove', e => { dot.style.left = e.clientX + 'px'; dot.style.top = e.clientY + 'px'; sessionStorage.setItem('tai-pos', JSON.stringify([e.clientX, e.clientY])); }, true);
    const t = sessionStorage.getItem('tai-title');
    if (t) showTitle(JSON.parse(t));
  };
  window.__cap = text => { sessionStorage.setItem('tai-cap', text); const c = document.getElementById('tai-cap'); if (c) { c.textContent = text; c.style.display = text ? 'block' : 'none'; } };
  window.showTitle = ([a, b]) => {
    const d = make('tai-title', {position: 'fixed', inset: '0', zIndex: '100000', background: '#1d2b4a', color: '#fff', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center', padding: '60px', font: '700 44px/1.3 ' + font});
    d.setAttribute('aria-hidden', 'true');
    const h = document.createElement('div'); h.textContent = a; const s = document.createElement('div'); s.textContent = b; Object.assign(s.style, {font: '500 24px/1.4 ' + font, opacity: '.8', marginTop: '18px'});
    d.append(h, s); document.body.appendChild(d);
  };
  window.__hideTitle = () => { sessionStorage.removeItem('tai-title'); const d = document.getElementById('tai-title'); if (d) d.remove(); };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot); else boot();
})();
"""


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
                elif "f0" not in props:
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
        self.secret = None
        self.state_file = work / "state.json"

    def next_code(self) -> str:
        """A one-time code the app has not seen yet: each code works once, so wait for the next 30-second step."""
        time.sleep(max(0, 31 - time.time() % 30))
        return pyotp.TOTP(self.secret).now()

    @property
    def vault(self):
        return self.app.state.vault

    def close(self):
        self.server.should_exit = True
        self.app.state.worker.stop()
        self.vault.lock()
        self.model.close()

    # ---- seeding: the documents of the other three households, read by the real pipeline
    def doc(self, persona: str, doc_id: str, quality: str = "clean", misread: dict | None = None, differ: dict | None = None, force_form: str | None = None):
        return {"path": next((PERSONAS / persona / doc_id).glob(f"{quality}-p1.*")), "misread": misread or {}, "differ": differ or {}, "force_form": force_form}

    def ingest(self, client: str, d: dict, preparer: str = "avery") -> int:
        """Queue one document the way an upload does and wait until it is read; returns its document id."""
        self.model.docs.append(d)
        cid = pipeline.client_id_for(self.vault, client)
        fid, _ = pipeline.ingest(self.vault, cid, d["path"].name, d["path"].read_bytes(), "upload", preparer)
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
    """A numbered lesson: a list of (narration, action) steps. In a dry run only the narration is collected."""

    def __init__(self, env: Env, number: int, slug: str, title: str, subtitle: str, dry: bool):
        self.env, self.number, self.slug, self.title, self.subtitle, self.dry = env, number, slug, title, subtitle, dry
        self.texts: list[str] = [f"Lesson {number}. {title}."]
        self.steps: list[tuple[str, object]] = []
        self.page = None

    def say(self, text: str, action=None):
        self.texts.append(text)
        self.steps.append((text, action))

    # --- visible actions, written to be watched: the pointer moves, typing is slow
    def point(self, loc):
        # Centered, never at the window's edge: the caption bar covers the bottom 84 pixels, where the form's status line and Approve button sit.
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


def seconds(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout)


def vtt_time(t: float) -> str:
    return f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}"


# =================================================================== the lessons
LESSONS = []


def lesson(number, slug, title):
    def deco(fn):
        LESSONS.append((number, slug, title, fn))
        return fn
    return deco


def maria_doc(env):
    """Maria's W-2 as a clean scan (the app's outline is only a guide and can sit on the wrong box on any page, worst on a phone photo; the lessons say so). Both readings add a stray full stop to the employer name (a mistake nothing flags), and the second reading
    gets box 2 differently (a flagged field)."""
    return env.doc("01-maria-alvarez", "w2-agency", "clean", misread={"employer_name": "Bronx Riverside Home Care Agency Inc.."}, differ={"box2_federal_withheld": "310.00"})


@lesson(1, "start-and-sign-in", "Start the app and sign in")
def lesson_1(l, env):
    l.say("Welcome to Tax Intake. This app reads your clients' W-2s and 1099s on this Mac, checks them, and lets you review every field before you type anything into your tax software. Nothing about a client ever leaves this computer. Every person in these videos is made up.",
          lambda: l.page.goto("/setup"))
    l.say("The first time, you create the encrypted client database. The database passphrase protects everything. It is typed every time the app starts, and it is never saved anywhere. If it is lost, the data cannot be opened, so write it down and keep it in the firm's safe.",
          lambda: (l.type(l.page.locator("[name=passphrase]"), PASSPHRASE, 35), l.type(l.page.locator("[name=passphrase2]"), PASSPHRASE, 35)))
    l.say("Next, create the first preparer. This person is the administrator. Choose a user name and a long password.",
          lambda: (l.type(l.page.locator("[name=username]"), "avery"), l.type(l.page.locator("[name=password]"), PASSWORD, 45)))

    def create():
        l.click(l.page.get_by_role("button", name="Create database"))
        l.page.wait_for_selector("code")
        env.secret = l.page.locator("code").inner_text().strip()
    l.say("Press Create database. The app now shows a code to scan with an authenticator app on the preparer's phone. It is shown once. Signing in needs the password and the six-digit code that changes every thirty seconds.", create)

    def to_login():
        l.page.wait_for_timeout(1500)
        l.click(l.page.get_by_role("link", name="Continue"))
        l.page.wait_for_url("**/login")
    l.say("After you have scanned it, press Continue.", to_login)
    l.say("To sign in, type the user name and password, then the six-digit code from the phone.",
          lambda: (l.type(l.page.locator("[name=username]"), "avery"), l.type(l.page.locator("[name=password]"), PASSWORD, 45)))

    def sign_in():
        l.type(l.page.locator("[name=code]"), pyotp.TOTP(env.secret).now(), 120)
        l.click(l.page.locator("button.primary"))
        l.page.wait_for_selector("#drop")
        l.page.context.storage_state(path=str(env.state_file))
    l.say("Press Sign in. This is the Clients page, where you will spend most of your day.", sign_in)
    l.say("After a restart of the Mac, the app asks for the database passphrase first, and then for your sign-in. You are signed out after ten idle minutes, and the Lock button at the top locks everything at once. Next lesson: adding a client's documents.",
          lambda: l.page.wait_for_timeout(800))


@lesson(2, "add-documents", "Add a client's documents")
def lesson_2(l, env):
    maria = None if l.dry else maria_doc(env)
    l.say("A client brings documents. On the Clients page, type the client's name in the New client name box. We will add Maria Alvarez, a fictional home health aide.",
          lambda: l.type(l.page.locator("#newclient"), "Maria Alvarez"))

    def choose():
        env.model.docs.append(maria)
        l.point(l.page.locator("#drop"))
        l.page.set_input_files("#pick", str(maria["path"]))
        l.page.wait_for_selector("#notes li", timeout=20000)
    l.say("Now drop the files on the box, or press choose files. PDF, JPG, PNG and HEIC all work, including a photo taken with a phone. This one is a scan of her W-2.", choose)

    def wait_read():
        deadline = time.time() + 60
        while time.time() < deadline and not env.vault.q("SELECT 1 FROM docs WHERE status='review'"):
            time.sleep(0.3)
        l.page.wait_for_timeout(1500)
        l.page.goto("/")
    l.say("The page confirms the file is stored. The app now reads the page in the background. It works out which form it is, reads it twice at two image sizes, and checks the numbers with plain rules. With the real model this takes a few minutes a page, and you can keep working in the meantime.", wait_read)
    l.say("Maria now appears in the list, with one document to review. Click her name.", lambda: l.click(l.page.get_by_role("link", name="Maria Alvarez")))
    l.say("Here are her documents and their status. Reading means the app is still working on it. To review means it is ready for you. Needs manual entry means the app could not recognise the page. The Flagged column counts fields that need a closer look.",
          lambda: l.point(l.page.locator("table.list").first))
    l.say("There is a second way to add documents. Your scanner can save files into the watched folder, shown on the Clients page. A folder inside it named for a client files its documents to that client. Files leave the folder once they are stored. Next lesson: the review screen.",
          lambda: (l.page.go_back(), l.page.wait_for_selector("#drop")))


def seed_others(env):
    """The other three households, read ahead of time by the real pipeline, as a busy week would have left them."""
    e = env
    e.ingest("James Brennan", e.doc("02-james-brennan", "w2-kestrel"))
    e.ingest("James Brennan", e.doc("02-james-brennan", "1099int-lantern", "phone", force_form="other"))
    e.ingest("Rosa Delgado", e.doc("17-rosa-delgado", "w2-calderone", misread={"box4_ss_tax": "2,582.00"}))
    e.ingest("Rosa Delgado", e.doc("17-rosa-delgado", "1099nec-bayside"))
    w2s = [e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "w2-eastview")),
           e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "w2-flushing"))]
    e.ingest("Priya and Arjun Chowdhury", e.doc("03-priya-and-arjun-chowdhury", "1098-northbridge"))
    for did in w2s:  # approved ahead of time, as a preparer would have; the 1098 stays open so the hand-off lesson can show a form left out
        for r in e.vault.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,)):
            if review.needs_confirm(r):
                review.confirm_field(e.vault, "avery", did, r["path"])
        review.approve_doc(e.vault, "avery", did)


@lesson(3, "the-review-screen", "The review screen")
def lesson_3(l, env):
    def open_doc():
        seed_others(env)
        l.page.goto("/client/1")
        l.click(l.page.get_by_role("link", name="Review").first)
        l.page.wait_for_selector("tr.field.current")
    l.say("This is where the work happens. On the left is the picture of the page. On the right are the fields the app read. You compare them, field by field, and the form is yours only when you approve it.", open_doc)
    l.say("First, check the name at the top. It says which form the app believes this is, and it must match the picture. The field list follows the printed form. Use Tab, or the arrow keys, to move down it. As you move, the app outlines the box on the picture where it thinks that value was read. Treat the outline as a guide only. It can be off, so always read the printed form itself.",
          lambda: [l.key("ArrowDown", 1.1) for _ in range(5)])
    l.say("The app does not decide that a form is right. It only points at what looks wrong. A field is flagged in two cases. The two readings of the page disagreed, or one of the built-in checks failed, for example a Social Security number that cannot exist, or tax that does not fit the wages.",
          lambda: l.page.wait_for_timeout(500))
    l.say("Press N to jump to the next flagged field. Here, federal tax withheld was read two different ways, and the app shows why on the right.",
          lambda: (l.page.locator("tr.field").first.focus(), l.key("n", 1.5)))
    l.say("One reading says four hundred ten dollars and the other says three hundred ten. Look at the picture and decide which is right. The keys are listed at the top of every review screen. In the next lesson we confirm this field and fix a second problem.", lambda: l.page.wait_for_timeout(500))


@lesson(4, "confirm-and-correct", "Confirm flagged fields and fix mistakes")
def lesson_4(l, env):
    def to_doc():
        l.page.goto("/doc/1")
        l.page.wait_for_selector("tr.field.current")
        l.key("n", 1.2)
    l.say("We are back on Maria's W-2, at the flagged field. First, compare the value on the right with the picture. The form says four hundred ten dollars, which is what the app shows.", to_doc)
    l.say("Press Enter to confirm it. Confirming means you looked and agree. It is written to the audit log with your name and the time.", lambda: l.key("Enter", 1.4))
    l.say("The app also tells you when no flagged fields are left. But a form with no flags is not necessarily right. If both readings make the same mistake, nothing is flagged, so you still look at every field before approving.", lambda: l.page.wait_for_timeout(500))
    l.say("Here is such a mistake. Move to the employer name. The picture shows the name ending in I N C, with no full stop. The app added two full stops. Nothing was flagged because both readings agreed.",
          lambda: (l.select(l.page.locator("tr.field[data-path=employer_name]")), l.page.wait_for_timeout(600)))
    l.say("To fix it, press F. The value opens for typing with its text selected. Type the correct name, and press Enter to save.",
          lambda: (l.key("f", 0.8), l.page.keyboard.type("Bronx Riverside Home Care Agency Inc", delay=55), l.page.wait_for_timeout(500), l.key("Enter", 1.5)))
    l.say("The correction is saved, and the original reading is kept in the audit log beside your fix. If you start typing and change your mind, press Escape and the stored value comes back. Next lesson: approving the form.", lambda: l.page.wait_for_timeout(500))


@lesson(5, "approve-a-form", "Approve a form")
def lesson_5(l, env):
    def open_rosa():
        l.page.goto("/")
        l.click(l.page.get_by_role("link", name="Rosa Delgado"))
        l.click(l.page.get_by_role("link", name="Review").first)
        l.page.wait_for_selector("tr.field.current")
    l.say("Rosa Delgado's W-2 shows what happens when a built-in check fails. Open her client page, then the W-2.", open_rosa)
    l.say("Press N. Social Security tax is flagged. The check works out six point two percent of the Social Security wages, and the printed amount does not fit. The app cannot say which number is wrong, only that they cannot both be right.",
          lambda: (l.page.locator("tr.field").first.focus(), l.key("n", 1.8)))

    def try_approve():
        l.click(l.page.locator("#approve"))
        l.page.wait_for_selector("#msg:not(:empty)")
        l.point(l.page.locator("#msg"))
        l.page.wait_for_timeout(1200)
    l.say("Try to approve while a flagged field is still open, and the app refuses. It tells you how many are left. This is on purpose: a flagged field always gets a human decision first.", try_approve)
    l.say("Compare with the picture. The printed amount is the right one, and the reading was wrong. Press F, type the correct amount, and press Enter.",
          lambda: (l.select(l.page.locator("tr.field[data-path=box4_ss_tax]")), l.key("f", 0.8), l.page.keyboard.type("2,852.00", delay=70), l.key("Enter", 1.6)))
    l.say("One more field is flagged. The two readings of box 14b disagreed: one said one oh two, and the other was blank. The picture shows one oh two, the code for a restaurant server. Press N to jump to it, and Enter to confirm.",
          lambda: (l.key("n", 1.6), l.key("Enter", 1.6)))
    l.say("The flag is gone, because the numbers now fit. Check the rest of the form against the picture, then press the Approve button. The form is approved, and every field is recorded as approved by you.",
          lambda: (l.click(l.page.locator("#approve")), l.page.wait_for_selector(".pill.approved")))
    l.say("An approved form can be opened again. Press Reopen for changes, and the form returns to review, which is logged too. Only approved fields ever reach the entry sheet. Next lesson: a page the app could not read.", lambda: l.page.wait_for_timeout(800))


@lesson(6, "manual-entry", "A page the app cannot read")
def lesson_6(l, env):
    l.say("Not every page is a form the app reads. Open James Brennan. His second document says Needs manual entry.",
          lambda: (l.page.goto("/"), l.click(l.page.get_by_role("link", name="James Brennan")), l.page.wait_for_selector("table.list")))
    l.say("The app could not tell what this page is. A crumpled page or a poor photo can do that. It never invents values for a page it does not understand. Open it.", lambda: l.click(l.page.get_by_role("link", name="Review").nth(1)))
    l.say("The page is shown with a list of forms. You can see this one is a 1099-INT, a form the app can read, so you pick its type and the app builds an empty set of boxes for you. If it is something else, such as a cover letter, leave it and enter that data in your tax software as you always have.",
          lambda: l.page.wait_for_timeout(500))
    l.say("Pick Form 1099-INT, and press Enter by hand.",
          lambda: (l.page.select_option("select[name=form_type]", "1099int"), l.click(l.page.get_by_role("button", name="Enter by hand")), l.page.wait_for_selector("tr.field.current")))
    l.say("The boxes are empty. Press F on a box, type what you read on the picture, and press Enter. Everything you type here is checked by the same rules, and approved the same way. Next lesson: checks across a client's whole set of documents.", lambda: l.page.wait_for_timeout(500))


@lesson(7, "checks-across-documents", "Checks across a client's documents")
def lesson_7(l, env):
    def to_rosa():
        l.page.goto("/")
        l.click(l.page.get_by_role("link", name="Rosa Delgado"))
        l.page.wait_for_selector("table.list")
    l.say("Beyond each form, the app looks at a client's whole set. Open Rosa Delgado again.", to_rosa)

    def expected():
        l.type(l.page.locator("input[name=exp_w2]"), "2", 150)
        l.type(l.page.locator("input[name=exp_1099nec]"), "1", 150)
        l.click(l.page.get_by_role("button", name="Save", exact=True))
        l.page.wait_for_selector("ul.finds")
    l.say("In the Forms expected from this client box, say what the client told you to expect. Rosa mentioned two W-2s and one 1099-NEC. Type the counts and press Save.", expected)
    l.say("A message appears under Checks across documents. The app compares what you expected with what actually arrived, and tells you a form is missing. It is a prompt to ask the client, not a decision.", lambda: l.point(l.page.locator("ul.finds")))
    l.say("The same section also warns about other mismatches. Read it before you hand a client off. Next lesson: the hand-off.", lambda: l.page.wait_for_timeout(500))


@lesson(8, "hand-off-to-tax-software", "Hand off to your tax software")
def lesson_8(l, env):
    def open_chowdhury():
        l.page.goto("/")
        l.click(l.page.get_by_role("link", name="Priya and Arjun Chowdhury"))
        l.page.wait_for_selector("select[name=software]")
    l.say("This app does not file anything. Your tax software still calculates and files the return. The app's last job is to hand you the approved values in the order your software asks for them. Open a client whose W-2s are approved: Priya and Arjun Chowdhury.", open_chowdhury)
    l.say("Under Hand off to the tax software, choose the software your firm uses, and press Open entry sheet. The screen orders for the common programs are built in.",
          lambda: (l.page.select_option("select[name=software]", "lacerte"), l.click(l.page.get_by_role("button", name="Open entry sheet")), l.page.wait_for_selector("table.sheet")))
    l.say("The entry sheet lists each approved field in the order of the screen in your tax software. Only approved fields with a value appear.", lambda: l.point(l.page.locator("table.sheet").first))
    l.say("Press Copy beside a field, switch to your tax software, and paste. Then come back for the next. If a box is empty on the form, there is no row for it.", lambda: l.click(l.page.locator("button.copy").first))
    l.say("You can also download the sheet as a PDF or a spreadsheet. The sheet holds the full Social Security numbers, so delete the downloaded copy once you have entered the data. The app records every download in the audit log.", lambda: l.point(l.page.get_by_role("link", name="Download PDF")))
    l.say("Scroll down. This couple's mortgage interest statement is still waiting for review, so it is listed at the bottom as not included, and nothing is left behind unnoticed. You, the preparer, review the return and sign it. Next lesson: the weekly counts.", lambda: l.scroll_to_end())


@lesson(9, "weekly-counts-and-locking", "Weekly counts, lock and sign out")
def lesson_9(l, env):
    l.say("During the pilot, one small report leaves your firm each week. Open Weekly counts in the header.",
          lambda: (l.page.goto("/"), l.click(l.page.get_by_role("link", name="Weekly counts"))))
    l.say("It contains only counts: how many files and pages, how many documents of each form, how many fields were read, flagged, corrected and approved, and how many minutes each client took, without names. There are no names, no identification numbers and no dollar amounts in it, by design.",
          lambda: l.point(l.page.locator("pre.report")))

    def save_report():
        l.click(l.page.get_by_role("button", name="Save this week's report"))
        l.page.wait_for_selector("text=Saved to")
    l.say("Press Save this week's report. It is written to the reports folder on this Mac. The app sends nothing anywhere. You read it, and you send the file yourself.", save_report)

    def lock():
        l.click(l.page.get_by_role("button", name="Lock"))
        l.page.wait_for_selector("text=Unlock the client database")
    l.say("When you leave the desk, press Lock. It signs everyone out and removes the database key from memory. The data stays encrypted, and the passphrase is needed to open it again. Lock at the end of every day.", lock)
    l.say("That is the whole daily routine: add documents, review, approve, hand off, and send the weekly counts. One more lesson, for the administrator.", lambda: l.page.wait_for_timeout(500))


@lesson(10, "administrator", "Preparers, the audit log and settings")
def lesson_10(l, env):
    l.say("This lesson is for the administrator. After a restart, open the page, type the database passphrase to unlock, and sign in.",
          lambda: (l.type(l.page.locator("[name=passphrase]"), PASSPHRASE, 35), l.click(l.page.get_by_role("button", name="Unlock"))))

    def signin():
        l.page.wait_for_url("**/login")
        l.type(l.page.locator("[name=username]"), "avery")
        l.type(l.page.locator("[name=password]"), PASSWORD, 45)
        l.type(l.page.locator("[name=code]"), env.next_code(), 100)
        l.click(l.page.locator("button.primary"))
        l.page.wait_for_selector("#drop")
    l.say("Then sign in with your password and the six-digit code.", signin)
    l.say("Open Preparers and log. Each preparer has their own sign-in, so the log shows who did what.", lambda: l.click(l.page.get_by_role("link", name="Preparers and log")))

    def add():
        l.type(l.page.locator("input[name=username]").first, "jordan")
        l.type(l.page.locator("input[name=password]").first, "second preparer pw", 45)
        l.click(l.page.get_by_role("button", name="Add preparer"))
        l.page.wait_for_selector("code")
    l.say("To add a preparer, type a user name and a password and press Add preparer. The new preparer gets a code to scan on their own phone, shown once.", add)
    l.say("Press Continue, then open Preparers and log again to see the new preparer in the list.", lambda: (l.click(l.page.get_by_role("link", name="Continue")), l.click(l.page.get_by_role("link", name="Preparers and log")), l.page.wait_for_selector("table.list")))
    l.say("Turn off removes a preparer who has left, and signs them out at once. New one-time-code key is for a lost phone: the old code stops working and a new one is shown.",
          lambda: l.point(l.page.get_by_role("button", name="New one-time-code key").first))
    l.say("Further down is the audit log: every sign-in, confirmation, correction, approval and download, with the preparer and the time. Each line is chained to the one before, so an edit or a missing line is detected, and the page says whether the chain is intact.",
          lambda: l.scroll_to_end())
    l.say("Settings, a link on this page, is opened from the Mac itself. It sets the office computer's address, the watched folder, the model and the port. Saving restarts the app. That is the end of the training. Keep the install-day checklist and the weekly routine beside the desk.", lambda: l.page.wait_for_timeout(500))


def build_lessons(env: Env, dry: bool) -> list[Lesson]:
    out = []
    for number, slug, title, fn in LESSONS:
        l = Lesson(env, number, slug, title, f"Tax Intake training, lesson {number} of {len(LESSONS)}", dry)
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


def start_path(lesson: Lesson) -> str:
    return "/setup" if lesson.number == 1 else "/unlock" if lesson.number == 10 else "/"


def walk(env: Env) -> list[int]:
    """Run every lesson's actions against the app in Chrome the way record() does, with no narration, captions or video and no waiting for
    speech. The tests use it to learn that a screen change broke a lesson. Returns the lesson numbers that ran."""
    from playwright.sync_api import sync_playwright

    ran = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        for lesson in build_lessons(env, dry=False):
            kw = {"viewport": VIEW, "base_url": env.url}
            if lesson.number > 1 and env.state_file.exists():
                kw["storage_state"] = str(env.state_file)
            ctx = browser.new_context(**kw)
            ctx.set_default_timeout(20000)
            lesson.page = ctx.new_page()
            lesson.page.goto(start_path(lesson))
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
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        kw = {"viewport": VIEW, "record_video_dir": str(vdir), "record_video_size": VIEW, "base_url": env.url}
        if lesson.number > 1 and env.state_file.exists():
            kw["storage_state"] = str(env.state_file)
        ctx = browser.new_context(**kw)
        ctx.add_init_script(OVERLAY)
        origin = time.time()
        page = ctx.new_page()
        lesson.page = page
        page.goto(start_path(lesson))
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
            auth.add_preparer(env.vault, "avery", PASSWORD, is_admin=True)
            env.ingest("Maria Alvarez", maria_doc(env))
            seed_others(env)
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
