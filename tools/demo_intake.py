"""A local demo of the intake app with 124 made-up clients, to click through in a browser.

    python tools/demo_intake.py --home DIR [--port 8790]       # builds DIR the first time, then serves it

Everything is simulated: the people, employers and numbers come from the bench generator (fake people only, SSNs from the range SSA reserves
for advertising), a scripted stand-in answers where the local model would, and Apple Vision's on-device text reader places the boxes the way
the app does for real. Nothing is uploaded. The demo accounts and their one-time-code keys are written to DIR/demo-accounts.json."""
from __future__ import annotations

import argparse
import json
import random
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "pilot"))

from model_stub import ScriptedModel  # noqa: E402
from taipilot import auth, config, pipeline, review  # noqa: E402
from taipilot.vault import Vault  # noqa: E402

PASSPHRASE = "demo passphrase for made-up clients"
PASSWORD = "demo account password"
ACCOUNTS = [("morgan", "admin"), ("quinn", "auditor"), ("jordan", "preparer"), ("sam", "preparer"), ("riley", "reviewer")]
NO_DOCUMENTS = ["Ada Lindqvist", "Bruno Okafor", "Chiara Haddad", "Dev Mensah", "Elif Brennan", "Farah Nakamura", "Gus Delgado", "Hana Petrovic", "Ivan Rasmussen"]
FORMS = "w2_2026,irs_1099int,irs_1099r,irs_1099div,irs_1098,nec_dec2026"


def person(form: str, t: dict) -> str | None:
    if form == "w2":
        return f"{t['employee_first_name']} {t['employee_last_name']}"
    return t.get("recipient_name") or t.get("borrower_name")


def build(home: Path, clients: int) -> None:
    data = home / "demo-data"
    subprocess.run([sys.executable, "-m", "taibench.generate", "--out", str(data), "--count", "700", "--jobs", "4", "--seed", "11", "--only", FORMS], cwd=ROOT, check=True, capture_output=True)
    rows = [json.loads(line) for line in open(data / "manifest.jsonl")]
    rng = random.Random(23)
    seen, docs = set(), []
    for r in rows:
        t = json.loads((data / r["truth"]).read_text())["fields"]
        name = person(r["form_type"], t)
        if name and name not in seen and len(name.split()) == 2:
            seen.add(name)
            docs.append((name, r, t))
    docs = docs[: clients - len(NO_DOCUMENTS)]
    assert len(docs) == clients - len(NO_DOCUMENTS), f"only {len(docs)} distinct people were generated"

    s = config.Settings(home=home)
    s.watch_dir = home / "inbox"
    s.key_idle_minutes = 600
    s.session_idle_minutes = 240
    s.require_filevault = False
    s.save()
    v = Vault(s)
    v.create(PASSPHRASE)
    secrets_ = {u: auth.add_preparer(v, u, PASSWORD, role) for u, role in ACCOUNTS}
    (home / "demo-accounts.json").write_text(json.dumps({"password": PASSWORD, "passphrase": PASSPHRASE, "accounts": {u: {"role": role, "key": secrets_[u]} for u, role in ACCOUNTS}}, indent=1))
    pid = {r["username"]: r["id"] for r in v.q("SELECT id, username FROM preparers")}
    model = ScriptedModel([])
    s.ollama_host = model.url

    def read(cid: int, row: dict, truth: dict, quality="clean", classify_as=None, b_changes=None, tweak=None):
        path = data / row["images"][quality][0]
        t = {**truth, **(tweak or {})}
        model.docs, model.i, model.reads = [{"form": classify_as or row["form_type"], "truth": t, "b_changes": b_changes or {}}], -1, 0
        fid, _ = pipeline.ingest(v, cid, path.name, path.read_bytes(), "upload", "demo")
        if fid:
            pipeline.process_file(v, s, fid)
        return fid

    started = time.time()
    for n, (name, row, truth) in enumerate(docs):
        cid = pipeline.client_id_for(v, name)
        preparer = "jordan" if n % 3 else "sam"
        for who in (preparer, "riley"):
            v.x("INSERT OR IGNORE INTO assignments(preparer_id, client_id) VALUES(?,?)", (pid[who], cid))
        quality = ("clean", "phone", "fax")[n % 3]
        b = {}
        tweak = {}
        if n % 4 == 0 and row["form_type"] == "w2":
            b = {"employer_name": truth["employer_name"].rstrip(".") + " Inc."}  # the two readings differ
        if n % 7 == 0 and row["form_type"] == "w2":
            tweak = {"box4_ss_tax": "9.99"}  # fails the social security tax check, which uses boxes 3 and 7
        classify_as = "other" if n % 17 == 5 and row["form_type"] == "1099int" else None
        read(cid, row, truth, quality, classify_as, b, tweak)
        if n % 19 == 3:  # the same form received twice, as a scan and as a phone photo: the duplicate check
            read(cid, row, truth, "phone" if quality != "phone" else "clean", None, b, tweak)
        if n % 11 == 4 and row["form_type"] == "w2":
            v.x("UPDATE clients SET expected=? WHERE id=?", (json.dumps({"w2": 2}), cid))
            pipeline.refresh_client(v, cid)
    for name in NO_DOCUMENTS:
        cid = pipeline.client_id_for(v, name)
        for who in ("jordan" if rng.random() < .5 else "sam", "riley"):
            v.x("INSERT OR IGNORE INTO assignments(preparer_id, client_id) VALUES(?,?)", (pid[who], cid))
    # About a third of the readable documents are approved by the reviewer, the rest wait for review.
    done = 0
    for d in v.q("SELECT d.id FROM docs d WHERE d.status='review' ORDER BY d.id"):
        if d["id"] % 3:
            continue
        for f in v.q("SELECT path FROM fields WHERE doc_id=?", (d["id"],)):
            row = v.one("SELECT * FROM fields WHERE doc_id=? AND path=?", (d["id"], f["path"]))
            if review.needs_confirm(row):
                review.confirm_field(v, "riley", d["id"], f["path"])
        review.approve_doc(v, "riley", d["id"])
        done += 1
    # Spread the received dates over a month, so "last activity" differs.
    for f in v.q("SELECT id FROM files"):
        v.x("UPDATE files SET created=? WHERE id=?", (time.time() - rng.randint(0, 28 * 86400), f["id"]))
    print(f"built {len(docs) + len(NO_DOCUMENTS)} clients, {done} approved documents, in {time.time() - started:.0f} s", file=sys.stderr)
    model.close()
    v.lock()


def serve(home: Path, port: int) -> None:
    import uvicorn

    from taipilot.web import create_app
    s = config.load(home)
    s.require_filevault = False
    s.port = port
    v = Vault(s)
    v.unlock(PASSPHRASE)
    uvicorn.Server(uvicorn.Config(create_app(s, vault=v, start_worker=False), host="127.0.0.1", port=port, log_level="warning", access_log=False)).run()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", type=Path, required=True)
    ap.add_argument("--port", type=int, default=8790)
    ap.add_argument("--clients", type=int, default=124)
    a = ap.parse_args()
    if not (a.home / "intake.db").exists():
        build(a.home, a.clients)
    serve(a.home, a.port)


if __name__ == "__main__":
    main()
