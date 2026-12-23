"""The local web page. Served to this computer and at most one allowlisted office address; nothing here calls out to the internet."""
from __future__ import annotations

import dataclasses
import ipaddress
import json
import os
import re
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import auth, handoff, imaging, pipeline, report, review
from . import config
from .config import Settings
from .forms import FORM_TYPES, TITLES
from .vault import Vault, WrongPassphrase
from .worker import Worker

HERE = Path(__file__).parent
LOOPBACK = {"127.0.0.1", "::1", "::ffff:127.0.0.1", "localhost"}
LOCAL_ONLY = ("/setup", "/unlock", "/admin/settings")


def filevault_on() -> bool:
    try:
        out = subprocess.run(["/usr/bin/fdesetup", "status"], capture_output=True, text=True, timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return "FileVault is On" in out


def restart_process() -> None:
    """Ends the app a moment after the answer is sent; the login service starts it again with the saved settings, and it asks for the passphrase."""
    threading.Timer(1.5, lambda: os.kill(os.getpid(), signal.SIGTERM)).start()


def same_origin(headers: dict) -> bool:
    """A page on another site can make the browser post to this address, so a change request must come from this app's own pages.
    Requests with neither header come from programs, not from a web page's script, and pass. The Referrer-Policy is same-origin, not
    no-referrer, because under no-referrer Chrome sends "Origin: null" even on this app's own forms."""
    origin, site = headers.get("origin"), headers.get("sec-fetch-site")
    if site not in (None, "same-origin", "none"):
        return False
    return origin is None or origin.split("://", 1)[-1] == headers.get("host")


def host_ok(host_header: str) -> bool:
    """Reject a Host that is not this computer: a web page on another site cannot reach the app by rebinding its own name to 127.0.0.1."""
    host = host_header.rsplit(":", 1)[0] if not host_header.startswith("[") else host_header.split("]")[0] + "]"
    host = host.strip("[]")
    if host == "localhost" or host.endswith(".local"):
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


class Guard:
    """Pure ASGI middleware: client address allowlist, Host check, security headers."""

    def __init__(self, app, settings: Settings):
        self.app, self.s = app, settings

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        client = (scope.get("client") or ("", 0))[0]
        allowed = client in LOOPBACK or (self.s.office_address is not None and client == self.s.office_address)
        headers = {k.decode(): v.decode() for k, v in scope["headers"]}
        if not allowed or not host_ok(headers.get("host", "")):
            return await Response("Not allowed", status_code=403)(scope, receive, send)
        if scope["method"] not in ("GET", "HEAD") and not same_origin(headers):
            return await Response("Not allowed from another site", status_code=403)(scope, receive, send)
        if scope["path"].startswith(LOCAL_ONLY) and client not in LOOPBACK:
            return await Response("Open this page on the office computer itself", status_code=403)(scope, receive, send)

        async def send_with(msg):
            if msg["type"] == "http.response.start":
                h = msg.setdefault("headers", [])
                h += [(b"cache-control", b"no-store"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"same-origin"), (b"x-content-type-options", b"nosniff"),
                      (b"content-security-policy", b"default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'self'")]
            await send(msg)

        await self.app(scope, receive, send_with)


def create_app(settings: Settings, vault: Vault | None = None, filevault_check=filevault_on, start_worker=True, restart=restart_process) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    handoff.use_profiles(settings.home / "profiles.json")
    v = vault or Vault(settings)
    sessions = auth.Sessions(v, settings.session_idle_minutes * 60)
    worker = Worker(v, settings)
    tpl = Jinja2Templates(directory=str(HERE / "templates"))
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")
    app.add_middleware(Guard, settings=settings)
    app.state.vault, app.state.sessions, app.state.worker, app.state.settings = v, sessions, worker, settings
    activity = {"t": time.monotonic()}

    def lock_all():
        sessions.clear()
        v.lock()

    def watchdog_step() -> bool:
        """Drops the database key when nothing has used it for the key idle limit. Returns whether it did."""
        if v.unlocked and time.monotonic() - max(activity["t"], v.last_use) > settings.key_idle_minutes * 60:
            lock_all()
            return True
        return False

    def watchdog():
        while True:
            time.sleep(5)
            watchdog_step()

    app.state.lock_all = lock_all
    app.state.watchdog_step = watchdog_step
    if start_worker:
        threading.Thread(target=watchdog, daemon=True, name="taipilot-autolock").start()
        worker.start()

    def page(request, name, status=200, **ctx):
        ctx.setdefault("user", getattr(request.state, "session", None))
        ctx["TITLES"] = TITLES
        ctx["profile_error"] = handoff.PROFILES_ERROR["msg"]
        return tpl.TemplateResponse(request, name, ctx, status_code=status)

    def gate(request: Request):
        """Returns a redirect when the person must set up, unlock or sign in first; otherwise None and request.state.session is set."""
        activity["t"] = time.monotonic()
        if not v.exists:
            return RedirectResponse("/setup", 303)
        if not v.unlocked:
            return RedirectResponse("/unlock", 303)
        s = sessions.get(request.cookies.get("sid"))
        if s is None:
            return RedirectResponse("/login", 303)
        request.state.session = s
        return None

    async def csrf_ok(request: Request, form=None) -> bool:
        s = request.state.session
        token = request.headers.get("x-csrf") or (form.get("csrf") if form is not None else None)
        return bool(token) and token == s.csrf

    def bad(msg, status=400):
        return JSONResponse({"error": msg}, status_code=status)

    @app.get("/health")
    def health():
        return {"ok": True, "locked": not v.unlocked, "needs_setup": not v.exists}

    # ------------------------------------------------------------- setup, unlock, sign in
    @app.get("/setup")
    def setup_form(request: Request):
        if v.exists:
            return RedirectResponse("/", 303)
        return page(request, "setup.html", filevault=filevault_check() or not settings.require_filevault, error=None)

    @app.post("/setup")
    def setup_post(request: Request, passphrase: str = Form(...), passphrase2: str = Form(...), username: str = Form(...), password: str = Form(...)):
        if v.exists:
            return RedirectResponse("/", 303)
        err = None
        if settings.require_filevault and not filevault_check():
            err = "Turn on FileVault first (System Settings, Privacy & Security, FileVault), then reload this page."
        elif len(passphrase) < 12 or passphrase != passphrase2:
            err = "The passphrase must be at least 12 characters and typed the same twice."
        if not err:
            try:
                v.create(passphrase)
                secret = auth.add_preparer(v, username, password, is_admin=True)
                v.audit(username, "setup")
            except auth.AuthError as e:
                v.lock()
                for p in (settings.db_path, settings.kdf_path):
                    p.unlink(missing_ok=True)
                err = str(e)
        if err:
            return page(request, "setup.html", status=400, filevault=True, error=err)
        uri = auth.provisioning_uri(username, secret)
        return page(request, "enroll.html", username=username, secret=secret, qr=auth.qr_svg(uri))

    @app.get("/unlock")
    def unlock_form(request: Request):
        if not v.exists:
            return RedirectResponse("/setup", 303)
        if v.unlocked:
            return RedirectResponse("/login", 303)
        return page(request, "unlock.html", error=None)

    @app.post("/unlock")
    def unlock_post(request: Request, passphrase: str = Form(...)):
        if settings.require_filevault and not filevault_check():
            return page(request, "unlock.html", status=400, error="FileVault is off. Turn it on before opening client data.")
        try:
            v.unlock(passphrase)
        except WrongPassphrase:
            time.sleep(1)
            return page(request, "unlock.html", status=400, error="That passphrase did not open the database.")
        activity["t"] = time.monotonic()
        v.x("UPDATE files SET status='queued' WHERE status='working'")  # a lock or restart stopped these mid-read
        return RedirectResponse("/login", 303)

    @app.get("/login")
    def login_form(request: Request):
        r = None if v.exists and v.unlocked else RedirectResponse("/", 303)
        return r or page(request, "login.html", error=None)

    @app.post("/login")
    def login_post(request: Request, username: str = Form(...), password: str = Form(...), code: str = Form(...)):
        if not v.unlocked:
            return RedirectResponse("/", 303)
        try:
            token = sessions.login(username, password, code)
        except auth.AuthError as e:
            return page(request, "login.html", status=401, error=str(e))
        r = RedirectResponse("/", 303)
        r.set_cookie("sid", token, httponly=True, samesite="strict", max_age=None)
        return r

    @app.post("/logout")
    async def logout(request: Request):
        sessions.logout(request.cookies.get("sid"))
        r = RedirectResponse("/login", 303)
        r.delete_cookie("sid")
        return r

    @app.post("/lock")
    async def lock_now(request: Request):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        v.audit(request.state.session.username, "lock")
        lock_all()
        return RedirectResponse("/unlock", 303)

    # ------------------------------------------------------------- clients and uploads
    @app.get("/")
    def home(request: Request):
        if (r := gate(request)):
            return r
        clients = v.q("""SELECT c.*, (SELECT count(*) FROM docs d WHERE d.client_id=c.id) docs,
            (SELECT count(*) FROM docs d WHERE d.client_id=c.id AND d.status IN ('review','manual')) open_docs,
            (SELECT count(*) FROM files f WHERE f.client_id=c.id AND f.status IN ('queued','working')) queued
            FROM clients c ORDER BY c.name""")
        return page(request, "clients.html", clients=clients, csrf=request.state.session.csrf, watch=str(settings.watch_dir), error=worker.last_error)

    @app.post("/upload")
    async def upload(request: Request, files: list[UploadFile] = File(...), client_id: str = Form(""), new_client: str = Form("")):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if request.headers.get("x-csrf") != request.state.session.csrf:
            return bad("bad token", 403)
        who = request.state.session.username
        cid = int(client_id) if client_id.isdigit() and v.one("SELECT 1 FROM clients WHERE id=?", (int(client_id),)) else pipeline.client_id_for(v, new_client or "Unassigned")
        notes = []
        for f in files:
            data = await f.read()
            try:
                # Splitting a large PDF renders every page; off the event loop so other pages keep answering.
                _, note = await run_in_threadpool(pipeline.ingest, v, cid, f.filename or "upload", data, "upload", who)
            except imaging.IntakeError as e:
                note = str(e)
            notes.append(note)
        return {"client_id": cid, "notes": notes}

    @app.get("/client/{cid}")
    def client(request: Request, cid: int):
        if (r := gate(request)):
            return r
        c = v.one("SELECT * FROM clients WHERE id=?", (cid,))
        if c is None:
            return PlainTextResponse("No such client", 404)
        docs = v.q("SELECT d.*, (SELECT count(*) FROM fields f WHERE f.doc_id=d.id AND f.flags!='[]' AND f.approved=0) flagged FROM docs d WHERE client_id=? ORDER BY id", (cid,))
        files = v.q("SELECT * FROM files WHERE client_id=? ORDER BY id", (cid,))
        finds = v.q("SELECT * FROM findings WHERE client_id=? AND doc_id IS NULL", (cid,))
        return page(request, "client.html", c=c, docs=docs, files=files, finds=finds, expected=json.loads(c["expected"]), csrf=request.state.session.csrf,
                    software=handoff.SOFTWARE, form_types=FORM_TYPES)

    @app.post("/client/{cid}/expected")
    async def expected(request: Request, cid: int):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        exp = {}
        for t in FORM_TYPES:
            n = str(form.get(f"exp_{t}", "")).strip()
            if n.isdigit() and int(n) > 0:
                exp[t] = int(n)
        v.x("UPDATE clients SET expected=? WHERE id=?", (json.dumps(exp), cid))
        pipeline.refresh_client(v, cid)
        return RedirectResponse(f"/client/{cid}", 303)

    @app.post("/file/{fid}/retry")
    async def retry(request: Request, fid: int):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        f = v.one("SELECT * FROM files WHERE id=?", (fid,))
        v.x("UPDATE files SET status='queued', error=NULL WHERE id=? AND status='error'", (fid,))
        return RedirectResponse(f"/client/{f['client_id']}", 303)

    # ------------------------------------------------------------- review
    @app.get("/doc/{did}")
    def doc_page(request: Request, did: int):
        if (r := gate(request)):
            return r
        d = v.one("SELECT * FROM docs WHERE id=?", (did,))
        if d is None:
            return PlainTextResponse("No such document", 404)
        rows = []
        for f in v.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,)):
            flags = json.loads(f["flags"])
            rows.append({**dict(f), "flag_list": flags, "needs": review.needs_confirm(f), "value": review.effective(f),
                         "bbox_json": f["bbox"] or ""})
        pages = json.loads(d["page_ids"])
        sibs = v.q("SELECT id, form_type, status FROM docs WHERE client_id=? ORDER BY id", (d["client_id"],))
        client_row = v.one("SELECT * FROM clients WHERE id=?", (d["client_id"],))
        return page(request, "doc.html", d=d, rows=rows, pages=pages, sibs=sibs, c=client_row, csrf=request.state.session.csrf, form_types=FORM_TYPES)

    @app.get("/page/{pid}.img")
    def page_image(request: Request, pid: int):
        if gate(request):
            return Response(status_code=401)
        p = v.one("SELECT mime, image FROM pages WHERE id=?", (pid,))
        return Response(p["image"], media_type=p["mime"]) if p else Response(status_code=404)

    @app.post("/doc/{did}/field")
    async def field_post(request: Request, did: int):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if not await csrf_ok(request):
            return bad("bad token", 403)
        body = await request.json()
        who = request.state.session.username
        try:
            if body.get("action") == "confirm":
                review.confirm_field(v, who, did, body["path"])
            elif body.get("action") == "printed":
                review.use_printed_text(v, who, did, body["path"])
            else:
                review.correct_field(v, who, did, body["path"], body.get("value"))
        except review.ReviewError as e:
            return bad(str(e), 409)
        rows = v.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,))
        return {"fields": {r["path"]: {"value": review.effective(r), "flags": json.loads(r["flags"]), "needs": review.needs_confirm(r)} for r in rows}}

    @app.post("/doc/{did}/approve")
    async def approve(request: Request, did: int):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if not await csrf_ok(request):
            return bad("bad token", 403)
        try:
            n = review.approve_doc(v, request.state.session.username, did)
        except review.ReviewError as e:
            return bad(str(e), 409)
        return {"approved": n}

    @app.post("/doc/{did}/reopen")
    async def reopen(request: Request, did: int):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        try:
            review.reopen_doc(v, request.state.session.username, did)
        except review.ReviewError as e:
            return bad(str(e), 409)
        return RedirectResponse(f"/doc/{did}", 303)

    @app.post("/doc/{did}/type")
    async def form_type(request: Request, did: int):
        """Another form type for a page: read it again as that form (read=1), or type a manual-entry page's boxes by hand."""
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        change = pipeline.change_type if form.get("read") == "1" else pipeline.set_manual_type
        try:
            change(v, did, str(form.get("form_type")), request.state.session.username)
        except ValueError as e:
            return bad(str(e), 409)
        return RedirectResponse(f"/doc/{did}", 303)

    # ------------------------------------------------------------- hand-off
    @app.get("/client/{cid}/handoff")
    def handoff_page(request: Request, cid: int, software: str = "generic"):
        if (r := gate(request)):
            return r
        if software not in handoff.SOFTWARE:
            return PlainTextResponse("Unknown software", 404)
        c = v.one("SELECT * FROM clients WHERE id=?", (cid,))
        return page(request, "handoff.html", c=c, sh=handoff.sheet(v, cid, software), software=software, softwares=handoff.SOFTWARE, csrf=request.state.session.csrf)

    @app.get("/client/{cid}/handoff.{ext}")
    def handoff_file(request: Request, cid: int, ext: str, software: str = "generic"):
        if (r := gate(request)):
            return r
        if software not in handoff.SOFTWARE or ext not in ("csv", "pdf"):
            return PlainTextResponse("Unknown format", 404)
        c = v.one("SELECT * FROM clients WHERE id=?", (cid,))
        sh = handoff.sheet(v, cid, software)
        who = request.state.session.username
        v.audit(who, "export", cid, new=f"{ext} {software}")
        safe = re.sub(r"[^A-Za-z0-9_-]+", "_", c["name"]) or "client"
        if ext == "csv":
            body, mime = handoff.to_csv(c["name"], software, sh).encode(), "text/csv"
        else:
            body, mime = handoff.to_pdf(c["name"], software, who, sh), "application/pdf"
        return Response(body, media_type=mime, headers={"Content-Disposition": f'attachment; filename="entry-sheet-{safe}-{software}.{ext}"'})

    # ------------------------------------------------------------- reports and administration
    @app.get("/report/weekly")
    def weekly(request: Request):
        if (r := gate(request)):
            return r
        rep = report.weekly(v)
        return page(request, "report.html", rep=rep, text=report.render(rep), csrf=request.state.session.csrf, saved=None)

    @app.post("/report/weekly")
    async def weekly_save(request: Request):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        path, rep = report.write(v, settings.reports_dir)
        return page(request, "report.html", rep=rep, text=report.render(rep), csrf=request.state.session.csrf, saved=str(path))

    def admin_page(request, status=200, error=None, notice=None):
        rows = v.q("SELECT id, username, is_admin, active, locked_until FROM preparers ORDER BY username")
        audit = v.q("SELECT * FROM audit ORDER BY id DESC LIMIT 100")
        return page(request, "admin.html", status=status, preparers=rows, audit=audit, intact=v.audit_intact(), csrf=request.state.session.csrf,
                    error=error, notice=notice, now=time.time())

    async def admin_post(request: Request):
        """The signed-in administrator and the form, or the refusal to send back."""
        if (r := gate(request)):
            return r, None
        form = await request.form()
        if not request.state.session.is_admin or not await csrf_ok(request, form):
            return PlainTextResponse("Not allowed", 403), None
        return None, form

    @app.get("/admin")
    def admin(request: Request):
        if (r := gate(request)):
            return r
        if not request.state.session.is_admin:
            return PlainTextResponse("Administrators only", 403)
        return admin_page(request)

    @app.post("/admin/preparers")
    async def add_preparer(request: Request):
        r, form = await admin_post(request)
        if r:
            return r
        s = request.state.session
        username, password = str(form.get("username", "")), str(form.get("password", ""))
        try:
            secret = await run_in_threadpool(auth.add_preparer, v, username, password)
        except auth.AuthError as e:
            return admin_page(request, 400, error=str(e))
        v.audit(s.username, "add_preparer", new=username.strip())
        return page(request, "enroll.html", username=username.strip(), secret=secret, qr=auth.qr_svg(auth.provisioning_uri(username.strip(), secret)))

    @app.post("/admin/preparers/{pid}/active")
    async def preparer_active(request: Request, pid: int):
        r, form = await admin_post(request)
        if r:
            return r
        s = request.state.session
        row, on = v.one("SELECT * FROM preparers WHERE id=?", (pid,)), form.get("active") == "1"
        if row is None:
            return PlainTextResponse("No such preparer", 404)
        if row["id"] == s.preparer_id and not on:
            return admin_page(request, 400, error="You cannot turn off the account you are signed in with.")
        v.x("UPDATE preparers SET active=? WHERE id=?", (int(on), pid))
        if not on:
            sessions.drop_user(pid)
        v.audit(s.username, "preparer_on" if on else "preparer_off", new=row["username"])
        return RedirectResponse("/admin", 303)

    @app.post("/admin/preparers/{pid}/newkey")
    async def preparer_new_key(request: Request, pid: int):
        r, form = await admin_post(request)
        if r:
            return r
        row = v.one("SELECT * FROM preparers WHERE id=?", (pid,))
        if row is None:
            return PlainTextResponse("No such preparer", 404)
        secret = auth.new_totp_secret(v, pid)
        sessions.drop_user(pid)
        v.audit(request.state.session.username, "new_one_time_code_key", new=row["username"])
        return page(request, "enroll.html", username=row["username"], secret=secret, qr=auth.qr_svg(auth.provisioning_uri(row["username"], secret)))

    # ------------------------------------------------------------- settings (this Mac only, like setup)
    @app.get("/admin/settings")
    def settings_form(request: Request):
        if (r := gate(request)):
            return r
        if not request.state.session.is_admin:
            return PlainTextResponse("Administrators only", 403)
        return page(request, "settings.html", st=settings, csrf=request.state.session.csrf, error=None, saved=False, typed=None, ask_files=0)

    @app.post("/admin/settings")
    async def settings_save(request: Request):
        r, form = await admin_post(request)
        if r:
            return r
        try:
            new = dataclasses.replace(
                settings, office_address=str(form.get("office_address", "")).strip() or None, model=str(form.get("model", "")).strip() or settings.model,
                watch_dir=Path(str(form.get("watch_dir", "")).strip()).expanduser() if str(form.get("watch_dir", "")).strip() else settings.watch_dir)
            port = str(form.get("port", "")).strip()
            if port:
                if not port.isdigit() or not 1024 <= int(port) <= 65535:
                    raise config.ConfigError("the port is a number from 1024 to 65535")
                new.port = int(port)
            new.watch_dir = config.check_watch_dir(new.watch_dir, settings.home, form.get("confirm_files") == "1")
            new.validate()
            try:
                new.watch_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            except OSError as e:
                raise config.ConfigError(f"the watched folder cannot be created: {e.strerror or e}") from None
            if new.port != settings.port:
                try:
                    with socket.socket() as probe:
                        probe.bind(("127.0.0.1", new.port))
                except OSError:
                    raise config.ConfigError(f"port {new.port} is already in use by another program") from None
            new.save()
            shortcut = settings.home / "Open Tax Intake.command"
            if new.port != settings.port and shortcut.exists():
                shortcut.write_text(f"#!/bin/bash\nopen http://127.0.0.1:{new.port}/\n")
        except config.ConfigError as e:
            return page(request, "settings.html", status=400, st=settings, csrf=request.state.session.csrf, error=str(e), saved=False,
                        typed={k: str(form.get(k, "")) for k in ("office_address", "watch_dir", "model", "port")}, ask_files=getattr(e, "n", 0))
        v.audit(request.state.session.username, "change_settings", new=f"office address {'set' if new.office_address else 'off'}, port {new.port}")
        restart()
        return page(request, "settings.html", st=new, csrf=request.state.session.csrf, error=None, saved=True, typed=None, ask_files=0)

    return app
