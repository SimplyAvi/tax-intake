"""The local web page. Served to this computer and at most one allowlisted office address, or in server mode to VPN callers behind the proxy on 127.0.0.1
and, for setup, unlock and settings, to administrators on the admin port; nothing here calls out to the internet."""
from __future__ import annotations

import asyncio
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

from . import auth, disk, handoff, imaging, lists, ocr, pipeline, report, review, roles, sources
from . import config
from .config import Settings
from .forms import FORM_HELP, FORM_TYPES, TITLES, box_of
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


def host_ok(host_header: str, names: list[str] | None = None) -> bool:
    """Reject a Host that is not this computer: a web page on another site cannot reach the app by rebinding its own name to 127.0.0.1.
    In server mode only the configured server names pass, because every request arrives from the proxy on 127.0.0.1."""
    host = host_header.rsplit(":", 1)[0] if not host_header.startswith("[") else host_header.split("]")[0] + "]"
    host = host.strip("[]")
    if names is not None:
        return host.lower().rstrip(".") in names
    if host == "localhost" or host.endswith(".local"):
        return True
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def tailscale_login(addr: str, run=subprocess.run) -> str | None:
    """The VPN login the server's own VPN client names for a caller's VPN address (tailscale whois), or None for a tagged machine, an unknown
    address or a client that does not answer. The caller's address comes from the proxy, never from a header the caller wrote."""
    try:
        out = run(["tailscale", "whois", "--json", addr], capture_output=True, text=True, timeout=5)
        who = json.loads(out.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if out.returncode != 0 or not isinstance(who, dict) or (who.get("Node") or {}).get("Tags"):
        return None
    login = ((who.get("UserProfile") or {}).get("LoginName") or "").strip().lower()
    return login or None


def forwarded_client(headers: dict, peer: str) -> str | None:
    """The caller's address behind the proxy: the last address of X-Forwarded-For, the one the proxy itself appended, and only when the peer is
    the proxy on 127.0.0.1. A header from any other peer is ignored, so that peer is judged by its own address."""
    if peer not in LOOPBACK:
        return peer
    chain = [a.strip() for a in headers.get("x-forwarded-for", "").split(",") if a.strip()]
    return chain[-1] if chain else None


class Guard:
    """Pure ASGI middleware: client address allowlist, Host check, security headers. In server mode the client address is the VPN address the
    proxy saw, the Host must be a configured name, setup, unlock and settings answer on the admin port to a configured administrator, and
    pages carry HSTS."""

    def __init__(self, app, settings: Settings, whois=tailscale_login):
        self.app, self.s, self.whois = app, settings, whois

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        s = self.s
        server = s.network_mode == "server"
        peer = (scope.get("client") or ("", 0))[0]
        headers = {k.decode(): v.decode() for k, v in scope["headers"]}
        path = scope["path"]
        refuse = lambda text: Response(text, status_code=403)(scope, receive, send)
        client = forwarded_client(headers, peer) if server else peer
        if server:
            allowed = client is not None and config.in_vpn(client)
        else:
            allowed = peer in LOOPBACK or (s.office_address is not None and peer == s.office_address)
        if not allowed or not host_ok(headers.get("host", ""), s.server_names if server else None):
            return await refuse("Not allowed")
        if scope["method"] not in ("GET", "HEAD") and not same_origin(headers):
            return await refuse("Not allowed from another site")
        if server:
            port = (scope.get("server") or ("", 0))[1]
            if port == s.admin_port:
                login = await asyncio.to_thread(self.whois, client) if client else None
                if login not in s.admin_logins:
                    return await refuse("This address is for the firm's administrators")
                scope.setdefault("state", {})["vpn_login"] = login
            elif port != s.staff_port or path.startswith(LOCAL_ONLY):
                return await refuse("Open this page on the administrators' address")
        elif path.startswith(LOCAL_ONLY) and peer not in LOOPBACK:
            return await refuse("Open this page on the office computer itself")

        async def send_with(msg):
            if msg["type"] == "http.response.start":
                h = msg.setdefault("headers", [])
                h += [(b"cache-control", b"no-store"), (b"x-frame-options", b"DENY"), (b"referrer-policy", b"same-origin"), (b"x-content-type-options", b"nosniff"),
                      (b"content-security-policy", b"default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'self'")]
                if server:
                    h.append((b"strict-transport-security", b"max-age=31536000"))
            await send(msg)

        await self.app(scope, receive, send_with)


def create_app(settings: Settings, vault: Vault | None = None, filevault_check=None, start_worker=True, restart=restart_process, whois=tailscale_login,
               disk_result_for=disk.disk_result) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    handoff.use_profiles(settings.home / "profiles.json")
    v = vault or Vault(settings)
    sessions = auth.Sessions(v, settings.session_idle_minutes * 60)
    worker = Worker(v, settings)
    tpl = Jinja2Templates(directory=str(HERE / "templates"))
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")
    app.add_middleware(Guard, settings=settings, whois=whois)
    server = settings.network_mode == "server"
    where = "the firm's private server" if server else "this Mac"
    disk_check = filevault_check or ((lambda: disk.disk_result(settings)) if server else filevault_on)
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

    def model_strip(request) -> dict:
        """What the local-model strip says: the model's name, and the page being read now. A page of a client the person is not assigned is counted, never named."""
        s = request.state.session
        now = v.one("""SELECT c.name client, (SELECT count(*) FROM pages p WHERE p.file_id=f.id) pages,
            EXISTS(SELECT 1 FROM assignments a WHERE a.preparer_id=? AND a.client_id=f.client_id) mine
            FROM files f JOIN clients c ON c.id=f.client_id WHERE f.status='working' ORDER BY f.id LIMIT 1""", (s.preparer_id,))
        waiting = v.one("SELECT count(*) n FROM files WHERE status IN ('queued','working')")["n"]
        reading = None
        if now:
            reading = {"client": now["client"] if now["mine"] else None, "pages": now["pages"]}
        return {"name": settings.model, "reading": reading, "waiting": waiting, "where": where}

    def disk_state() -> tuple[bool, str, str]:
        """Whether client data may be created or opened, the sentence that says why not, and the detail a pass shows. Mac mode keeps FileVault's own sentences."""
        r = disk_check()
        if r or not settings.require_filevault:
            return True, "", getattr(r, "detail", "")
        return False, getattr(r, "reason", "") or "FileVault is off. Turn it on in System Settings, Privacy & Security, FileVault, then reload this page.", ""

    def page(request, name, status=200, **ctx):
        ctx["server"] = server
        ctx["where"] = where
        ctx["idle"] = int(settings.key_idle_minutes)
        ctx["vpn_login"] = getattr(request.state, "vpn_login", None)
        ctx["admins"] = settings.admin_logins
        ctx["disk_label"] = disk.what_is_checked(settings)
        ctx.setdefault("user", getattr(request.state, "session", None))
        ctx["TITLES"] = TITLES
        ctx["number"] = lists.number
        if ctx["user"] is not None and ctx["user"].role in roles.STAFF and v.unlocked:
            ctx["strip"] = model_strip(request)
        ctx["profile_error"] = handoff.PROFILES_ERROR["msg"]
        return tpl.TemplateResponse(request, name, ctx, status_code=status)

    def gate_locked(request: Request):
        """In server mode, staff who reach the app while its database is locked or not yet created get a notice naming who opens it; only the admin
        port asks for the passphrase."""
        if server and (not v.exists or not v.unlocked) and request.scope["server"][1] != settings.admin_port:
            return page(request, "locked_notice.html", status=503, exists=v.exists)
        return None

    def gate(request: Request):
        """Returns a redirect when the person must set up, unlock or sign in first; otherwise None and request.state.session is set."""
        activity["t"] = time.monotonic()
        if (r := gate_locked(request)):
            return r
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

    def deny(request: Request, status: int, text: str):
        """Every refusal for a signed-in person is written to the audit log, so probing shows up."""
        s = request.state.session
        v.audit(s.username, "access_denied", new=f"{request.method} {request.url.path} as {s.role}")
        return PlainTextResponse(text, status)

    def only(request: Request, allowed) -> Response | None:
        """Refuses a signed-in person whose role is not in `allowed`."""
        if request.state.session.role in allowed:
            return None
        return deny(request, 403, "Not allowed for your role")

    def client_access(request: Request, cid: int | None, allowed=roles.STAFF) -> Response | None:
        """None when the person's role may open this client's content and the client is assigned to them. A client that does not exist and one that
        is not theirs get the same answer, so a person cannot find out which clients the office has."""
        if (r := only(request, allowed)):
            return r
        s = request.state.session
        if cid is None or not v.one("SELECT 1 FROM assignments WHERE preparer_id=? AND client_id=?", (s.preparer_id, cid)):
            return deny(request, 404, "Not found")
        return None

    def client_of(table: str, rid: int) -> int | None:
        row = {"docs": lambda: v.one("SELECT client_id FROM docs WHERE id=?", (rid,)),
               "files": lambda: v.one("SELECT client_id FROM files WHERE id=?", (rid,)),
               "pages": lambda: v.one("SELECT f.client_id FROM pages p JOIN files f ON f.id=p.file_id WHERE p.id=?", (rid,))}[table]()
        return row["client_id"] if row else None

    @app.get("/health")
    def health():
        return {"ok": True, "locked": not v.unlocked, "needs_setup": not v.exists}

    # ------------------------------------------------------------- setup, unlock, sign in
    @app.get("/setup")
    def setup_form(request: Request):
        if v.exists:
            return RedirectResponse("/", 303)
        ok, why, detail = disk_state()
        return page(request, "setup.html", filevault=ok, disk_why=why, disk_detail=detail, error=None)

    @app.post("/setup")
    def setup_post(request: Request, passphrase: str = Form(...), passphrase2: str = Form(...), username: str = Form(...), password: str = Form(...)):
        if v.exists:
            return RedirectResponse("/", 303)
        err = None
        ok, why, detail = disk_state()
        if not ok:
            err = why if server else "Turn on FileVault first (System Settings, Privacy & Security, FileVault), then reload this page."
        elif len(passphrase) < 12 or passphrase != passphrase2:
            err = "The passphrase must be at least 12 characters and typed the same twice."
        if not err:
            try:
                v.create(passphrase)
                secret = auth.add_preparer(v, username, password, role=roles.ADMIN)
                v.audit(username, "setup")
            except auth.AuthError as e:
                v.lock()
                for p in (settings.db_path, settings.kdf_path):
                    p.unlink(missing_ok=True)
                err = str(e)
        if err:
            return page(request, "setup.html", status=400, filevault=ok if server else True, disk_why=why, disk_detail=detail, error=err)
        uri = auth.provisioning_uri(username, secret)
        return page(request, "enroll.html", username=username, secret=secret, qr=auth.qr_svg(uri))

    @app.get("/unlock")
    def unlock_form(request: Request):
        if not v.exists:
            return RedirectResponse("/setup", 303)
        if v.unlocked:
            return RedirectResponse("/login", 303)
        ok, why, detail = disk_state()
        return page(request, "unlock.html", error=None if ok or not server else why, disk_ok=ok, disk_detail=detail)

    @app.post("/unlock")
    def unlock_post(request: Request, passphrase: str = Form(...)):
        ok, why, detail = disk_state()
        if not ok:
            return page(request, "unlock.html", status=400, disk_ok=False, disk_detail=detail, error=why if server else "FileVault is off. Turn it on before opening client data.")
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
        if (r := gate_locked(request)):
            return r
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
        r.set_cookie("sid", token, httponly=True, samesite="strict", max_age=None, secure=server)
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
        if server and (r := only(request, roles.CAN_ADMIN)):  # one press would lock the whole firm out; staff ask an administrator, and the idle lock still runs
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        v.audit(request.state.session.username, "lock")
        lock_all()
        return RedirectResponse("/" if server else "/unlock", 303)  # on the staff port "/" is the notice; /unlock is the admin port's alone

    # ------------------------------------------------------------- clients and uploads
    def list_page(request: Request, name: str, path: str):
        role = request.state.session.role
        f = lists.query_from(request.query_params)
        rows = lists.rows_for(v, request.state.session.preparer_id)
        return page(request, name, res=lists.apply(rows, f), f=f, path=path, statuses=lists.STATUSES, csrf=request.state.session.csrf, watch=str(settings.watch_dir),
                    error=worker.last_error, all_clients=rows)

    @app.get("/")
    def home(request: Request):
        if (r := gate(request)):
            return r
        role = request.state.session.role
        if role not in roles.STAFF:
            return RedirectResponse("/admin" if role == roles.ADMIN else "/audit", 303)
        return list_page(request, "clients.html", "/")

    @app.get("/handoff")
    def handoff_list(request: Request):
        if (r := gate(request)) or (r := only(request, roles.STAFF)):
            return r
        return list_page(request, "handoff_list.html", "/handoff")

    @app.post("/upload")
    async def upload(request: Request, files: list[UploadFile] = File(...), client_id: str = Form(""), new_client: str = Form("")):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if request.headers.get("x-csrf") != request.state.session.csrf:
            return bad("bad token", 403)
        s = request.state.session
        who = s.username
        if (r := only(request, roles.STAFF)):
            return JSONResponse({"error": "Not allowed for your role"}, r.status_code)
        if client_id.isdigit():
            if (r := client_access(request, int(client_id))):
                return JSONResponse({"error": "Choose one of your clients"}, r.status_code)
            cid = int(client_id)
        else:
            name = new_client.strip()
            if not name:
                return bad("Choose a client or type a new client name.")
            existing = v.one("SELECT id FROM clients WHERE name=?", (name,))
            if existing and not v.one("SELECT 1 FROM assignments WHERE preparer_id=? AND client_id=?", (s.preparer_id, existing["id"])):
                deny(request, 409, "")
                return bad("A client with that name exists. Ask the office administrator to assign it to you.", 409)
            if existing:
                cid = existing["id"]
            else:
                cid = pipeline.client_id_for(v, name)
                v.x("INSERT INTO assignments(preparer_id, client_id) VALUES(?,?)", (s.preparer_id, cid))
                v.audit(who, "create_client", cid)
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
        if (r := gate(request)) or (r := client_access(request, cid)):
            return r
        c = v.one("SELECT * FROM clients WHERE id=?", (cid,))
        docs = [dict(d) for d in v.q("""SELECT d.*, f.name file_name,
            (SELECT count(*) FROM fields x WHERE x.doc_id=d.id AND x.flags!='[]' AND x.approved=0) flagged FROM docs d JOIN files f ON f.id=d.file_id
            WHERE d.client_id=? ORDER BY d.id""", (cid,))]
        for d in docs:
            ids = json.loads(d["page_ids"])
            d["first_page"], d["pages"] = (ids[0] if ids else None), len(ids)
        files = v.q("SELECT * FROM files WHERE client_id=? ORDER BY id", (cid,))
        named = {d["id"]: f"{TITLES.get(d['form_type'], d['form_type'])}, {d['file_name']}" for d in docs}
        approved = {d["id"] for d in docs if d["status"] == "approved"}
        checks = []
        for f in v.q("SELECT * FROM findings WHERE client_id=? ORDER BY doc_id IS NOT NULL, id", (cid,)):
            boxes = sources.doc_check_boxes(f) if f["doc_id"] else sources.client_check_boxes(v, cid, f)
            # A check on one value is settled once a person kept, corrected or approved that value; the check still ran, it no longer needs a decision.
            row = v.one("SELECT flags, confirmed_sig FROM fields WHERE doc_id=? AND path=?", (f["doc_id"], f["path"])) if f["doc_id"] and f["path"] else None
            settled = f["doc_id"] in approved or (row is not None and not review.needs_confirm(row))
            links = [{"doc": d, "name": named.get(d, ""), "show": sources.as_query(boxes, d), "boxes": len({p for dd, p in boxes if dd == d and p})}
                     for d in dict.fromkeys(d for d, _ in boxes)]
            checks.append({**dict(f), "settled": settled, "doc_name": named.get(f["doc_id"], ""), "links": links})
        tiles = {"docs": len(docs), "review": sum(1 for d in docs if d["status"] in ("review", "manual")), "flagged": sum(d["flagged"] for d in docs if d["status"] == "review"),
                 "approved": sum(1 for d in docs if d["status"] == "approved")}
        people = [r["username"] for r in v.q("SELECT p.username FROM assignments a JOIN preparers p ON p.id=a.preparer_id WHERE a.client_id=? AND p.role IN ('preparer','reviewer') ORDER BY 1", (cid,))]
        return page(request, "client.html", c=c, docs=docs, files=files, checks=checks, tiles=tiles, people=people, expected=json.loads(c["expected"]), csrf=request.state.session.csrf,
                    software=handoff.SOFTWARE, form_types=FORM_TYPES)

    @app.post("/client/{cid}/expected")
    async def expected(request: Request, cid: int):
        if (r := gate(request)) or (r := client_access(request, cid)):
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
        if (r := gate(request)) or (r := client_access(request, client_of("files", fid))):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        f = v.one("SELECT * FROM files WHERE id=?", (fid,))
        v.x("UPDATE files SET status='queued', error=NULL WHERE id=? AND status='error'", (fid,))
        return RedirectResponse(f"/client/{f['client_id']}", 303)

    # ------------------------------------------------------------- review
    def field_row(f, show: set | None = None, changes: dict | None = None, by_hand: bool = False) -> dict:
        """changes and by_hand are review.corrections and review.typed_by_hand of the field's document."""
        flags = json.loads(f["flags"])
        uses = []
        for fl in flags:
            uses += sources.inputs_of(fl.get("code"), f["path"]) if fl.get("kind") == "check" else []
        changed = (changes or {}).get(f["path"]) if f["corrected"] else None
        if changed:
            changed = {**changed, "iso": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(changed["at"])),
                       "text": time.strftime("%b %-d, %-I:%M %p", time.localtime(changed["at"])), "reads": None if by_hand else review.model_reads(f)}
        return {**dict(f), "flag_list": flags, "needs": review.needs_confirm(f), "value": review.effective(f), "bbox_json": f["bbox"] or "",
                "other": review.other_reading(f) if any(fl["kind"] == "differ" for fl in flags) else None, "uses": list(dict.fromkeys(uses)),
                "show": bool(show and f["path"] in show), "box": box_of(f["path"]), "changed": changed}

    @app.get("/doc/{did}")
    def doc_page(request: Request, did: int):
        if (r := gate(request)) or (r := client_access(request, client_of("docs", did))):
            return r
        d = v.one("SELECT * FROM docs WHERE id=?", (did,))
        v.audit(request.state.session.username, "read_fields", d["client_id"], did)
        show = {p for p in request.query_params.get("show", "").split(",") if p}
        changes, by_hand = review.corrections(v, did), review.typed_by_hand(v, did)
        rows = [field_row(f, show, changes, by_hand) for f in v.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,))]
        pages = json.loads(d["page_ids"])
        sibs = v.q("SELECT id, form_type, status FROM docs WHERE client_id=? ORDER BY id", (d["client_id"],))
        client_row = v.one("SELECT * FROM clients WHERE id=?", (d["client_id"],))
        recv = v.one("SELECT name, created FROM files WHERE id=?", (d["file_id"],))
        return page(request, "doc.html", d=d, rows=rows, pages=pages, sibs=sibs, c=client_row, csrf=request.state.session.csrf, form_types=FORM_TYPES, descriptions=FORM_HELP,
                    recv=recv, counts={"match": sum(1 for r in rows if r["value"] and r["match"] == "found"), "total": sum(1 for r in rows if r["value"]), "need": sum(1 for r in rows if r["needs"])},
                    show=list(show))

    @app.get("/doc/{did}/crop")
    def crop(request: Request, did: int, path: str):
        """The part of the page around one value's box, for the entry sheet's Source."""
        if (r := gate(request)) or (r := client_access(request, client_of("docs", did))):
            return r
        d = v.one("SELECT * FROM docs WHERE id=?", (did,))
        f = v.one("SELECT bbox, page FROM fields WHERE doc_id=? AND path=?", (did, path))
        pid = sources.page_of(json.loads(d["page_ids"]), f["page"]) if f else None
        if not f or not f["bbox"] or pid is None:
            return PlainTextResponse("This value was not found on its page", 404)
        img = v.one("SELECT image FROM pages WHERE id=?", (pid,))
        v.audit(request.state.session.username, "read_image", d["client_id"], did, f"crop of page {pid}")
        return Response(imaging.crop_box(img["image"], json.loads(f["bbox"])), media_type="image/png")

    @app.get("/page/{pid}.img")
    def page_image(request: Request, pid: int):
        if gate(request):
            return Response(status_code=401)
        if (r := client_access(request, client_of("pages", pid))):
            return r
        p = v.one("SELECT mime, image, doc_id, file_id FROM pages WHERE id=?", (pid,))
        v.audit(request.state.session.username, "read_image", client_of("pages", pid), p["doc_id"], f"page {pid}")
        return Response(p["image"], media_type=p["mime"])

    @app.get("/page/{pid}.thumb")
    def page_thumb(request: Request, pid: int):
        if gate(request):
            return Response(status_code=401)
        if (r := client_access(request, client_of("pages", pid))):
            return r
        p = v.one("SELECT image, doc_id FROM pages WHERE id=?", (pid,))
        v.audit(request.state.session.username, "read_image", client_of("pages", pid), p["doc_id"], f"thumbnail of page {pid}")
        return Response(imaging.thumbnail(p["image"]), media_type="image/jpeg")

    @app.post("/doc/{did}/field")
    async def field_post(request: Request, did: int):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if not await csrf_ok(request):
            return bad("bad token", 403)
        if (r := client_access(request, client_of("docs", did))):
            return r
        body = await request.json()
        who = request.state.session.username
        if body.get("action") != "confirm" and request.state.session.role != roles.PREPARER:
            v.audit(who, "access_denied", new=f"{request.method} {request.url.path} as {request.state.session.role}")
            return bad("Only a preparer can correct a value.", 403)
        try:
            if body.get("action") == "confirm":
                review.confirm_field(v, who, did, body["path"])
            elif body.get("action") == "printed":
                review.use_printed_text(v, who, did, body["path"])
            elif body.get("action") == "other":
                review.use_other_reading(v, who, did, body["path"])
            else:
                review.correct_field(v, who, did, body["path"], body.get("value"))
        except review.ReviewError as e:
            return bad(str(e), 409)
        rows = v.q("SELECT * FROM fields WHERE doc_id=? ORDER BY ord", (did,))
        d = v.one("SELECT * FROM docs WHERE id=?", (did,))
        row_tpl = tpl.get_template("_field.html")
        changes, by_hand = review.corrections(v, did), review.typed_by_hand(v, did)
        return {"fields": {r["path"]: {"value": review.effective(r), "flags": json.loads(r["flags"]), "needs": review.needs_confirm(r),
                                       "html": row_tpl.render(r=field_row(r, None, changes, by_hand), d=d, user=request.state.session,
                                                              pages=json.loads(d["page_ids"]))} for r in rows}}

    @app.post("/doc/{did}/approve")
    async def approve(request: Request, did: int):
        if gate(request):
            return JSONResponse({"error": "sign in"}, 401)
        if not await csrf_ok(request):
            return bad("bad token", 403)
        if (r := client_access(request, client_of("docs", did), roles.CAN_APPROVE)):
            return r
        try:
            n = review.approve_doc(v, request.state.session.username, did)
        except review.ReviewError as e:
            return bad(str(e), 409)
        return {"approved": n}

    @app.post("/doc/{did}/reopen")
    async def reopen(request: Request, did: int):
        if (r := gate(request)) or (r := client_access(request, client_of("docs", did), roles.CAN_APPROVE)):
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
        if (r := gate(request)) or (r := client_access(request, client_of("docs", did))):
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
        if (r := gate(request)) or (r := client_access(request, cid)):
            return r
        if software not in handoff.SOFTWARE:
            return PlainTextResponse("Unknown software", 404)
        c = v.one("SELECT * FROM clients WHERE id=?", (cid,))
        v.audit(request.state.session.username, "read_handoff", cid, new=software)
        sh = handoff.sheet(v, cid, software)
        for d in sh["docs"]:  # where each value sits: the page to open as the original, and whether its box was found for a crop
            ids = json.loads(v.one("SELECT page_ids FROM docs WHERE id=?", (d["id"],))["page_ids"])
            where = {r["path"]: r for r in v.q("SELECT path, page, bbox FROM fields WHERE doc_id=?", (d["id"],))}
            for f in d["fields"]:
                w = where.get(f["path"])
                f["page_id"] = sources.page_of(ids, w["page"]) if w else None
                f["crop"] = bool(w and w["bbox"])
        return page(request, "handoff.html", c=c, sh=sh, software=software, softwares=handoff.SOFTWARE, csrf=request.state.session.csrf)

    @app.get("/client/{cid}/handoff.{ext}")
    def handoff_file(request: Request, cid: int, ext: str, software: str = "generic"):
        if (r := gate(request)) or (r := client_access(request, cid)):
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
        return page(request, "report.html", rep=rep, text=report.render(rep), csrf=request.state.session.csrf, saved=None, tiles=report.tiles(rep), report=report, nav="counts")

    @app.post("/report/weekly")
    async def weekly_save(request: Request):
        if (r := gate(request)):
            return r
        form = await request.form()
        if not await csrf_ok(request, form):
            return bad("bad token", 403)
        path, rep = report.write(v, settings.reports_dir)
        return page(request, "report.html", rep=rep, text=report.render(rep), csrf=request.state.session.csrf, saved=str(path), tiles=report.tiles(rep), report=report, nav="counts")

    def admin_page(request, status=200, error=None, notice=None):
        rows = v.q("""SELECT p.id, p.username, p.role, p.active, p.locked_until,
            (SELECT count(*) FROM assignments a WHERE a.preparer_id=p.id) clients FROM preparers p ORDER BY p.username""")
        total = len(rows)
        by_role = {r: sum(1 for x in rows if x["role"] == r) for r in roles.ROLES}
        q, role_f, state_f = request.query_params.get("q", ""), request.query_params.get("role", ""), request.query_params.get("state", "")
        now = time.time()

        def state(r):
            return "off" if not r["active"] else "locked" if r["locked_until"] > now else "active"
        rows = [r for r in rows if q.lower() in r["username"].lower() and (not role_f or r["role"] == role_f) and (not state_f or state(r) == state_f)]
        return page(request, "admin.html", status=status, preparers=rows, total=total, q=q, role_f=role_f, state_f=state_f, by_role=by_role, csrf=request.state.session.csrf, error=error,
                    notice=notice, now=now, roles=roles, staff=roles.STAFF)

    async def admin_post(request: Request):
        """The signed-in administrator and the form, or the refusal to send back."""
        if (r := gate(request)):
            return r, None
        if (r := only(request, roles.CAN_ADMIN)):
            return r, None
        form = await request.form()
        if not await csrf_ok(request, form):
            return PlainTextResponse("Not allowed", 403), None
        return None, form

    def other_active_admins(pid: int) -> int:
        return v.one("SELECT count(*) n FROM preparers WHERE role='admin' AND active=1 AND id!=?", (pid,))["n"]

    @app.get("/admin")
    def admin(request: Request):
        if (r := gate(request)) or (r := only(request, roles.CAN_ADMIN)):
            return r
        return admin_page(request)

    @app.post("/admin/preparers")
    async def add_preparer(request: Request):
        r, form = await admin_post(request)
        if r:
            return r
        s = request.state.session
        username, password, role = str(form.get("username", "")), str(form.get("password", "")), str(form.get("role", roles.PREPARER))
        try:
            secret = await run_in_threadpool(auth.add_preparer, v, username, password, role)
        except auth.AuthError as e:
            return admin_page(request, 400, error=str(e))
        v.audit(s.username, "add_account", new=f"{username.strip()} as {role}")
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
        if not on and row["role"] == roles.ADMIN and row["active"] and not other_active_admins(pid):
            return admin_page(request, 400, error="The office must keep one active administrator.")
        v.x("UPDATE preparers SET active=? WHERE id=?", (int(on), pid))
        if not on:
            sessions.drop_user(pid)
        v.audit(s.username, "preparer_on" if on else "preparer_off", new=row["username"])
        return RedirectResponse("/admin", 303)

    @app.post("/admin/preparers/{pid}/role")
    async def preparer_role(request: Request, pid: int):
        r, form = await admin_post(request)
        if r:
            return r
        s = request.state.session
        row, role = v.one("SELECT * FROM preparers WHERE id=?", (pid,)), str(form.get("role", ""))
        if row is None:
            return PlainTextResponse("No such preparer", 404)
        if role not in roles.ROLES:
            return admin_page(request, 400, error="That role does not exist.")
        if row["role"] == roles.ADMIN and role != roles.ADMIN and row["active"] and not other_active_admins(pid):
            return admin_page(request, 400, error="The office must keep one active administrator.")
        with v.tx() as c:
            c.execute("UPDATE preparers SET role=? WHERE id=?", (role, pid))
            if role not in roles.STAFF:
                c.execute("DELETE FROM assignments WHERE preparer_id=?", (pid,))
            v.audit(s.username, "change_role", new=f"{row['username']}: {row['role']} to {role}", conn=c)
        sessions.drop_user(pid)
        return RedirectResponse("/admin", 303)

    @app.get("/admin/preparers/{pid}/clients")
    def assign_form(request: Request, pid: int):
        if (r := gate(request)) or (r := only(request, roles.CAN_ADMIN)):
            return r
        return assign_page(request, pid)

    def assign_page(request, pid, status=200, saved=False):
        person = v.one("SELECT id, username, role FROM preparers WHERE id=?", (pid,))
        if person is None or person["role"] not in roles.STAFF:
            return PlainTextResponse("Clients are assigned to preparers and reviewers", 404)
        clients = [{"id": c["id"], "mine": c["mine"], "number": lists.number(c["id"]), **dict(zip(("last", "first"), lists.split_name(c["name"])))}
                   for c in v.q("""SELECT c.id, c.name, EXISTS(SELECT 1 FROM assignments a WHERE a.client_id=c.id AND a.preparer_id=?) mine FROM clients c""", (pid,))]
        clients.sort(key=lambda c: (c["last"].lower(), c["first"].lower(), c["id"]))
        return page(request, "assign.html", status=status, person=person, clients=clients, csrf=request.state.session.csrf, saved=saved, roles=roles)

    @app.post("/admin/preparers/{pid}/clients")
    async def assign_save(request: Request, pid: int):
        r, form = await admin_post(request)
        if r:
            return r
        person = v.one("SELECT id, username, role FROM preparers WHERE id=?", (pid,))
        if person is None or person["role"] not in roles.STAFF:
            return PlainTextResponse("Clients are assigned to preparers and reviewers", 404)
        want = {int(x) for x in form.getlist("client") if str(x).isdigit()}
        want &= {r["id"] for r in v.q("SELECT id FROM clients")}
        have = {r["client_id"] for r in v.q("SELECT client_id FROM assignments WHERE preparer_id=?", (pid,))}
        s = request.state.session
        with v.tx() as c:
            for cid in sorted(want - have):
                c.execute("INSERT INTO assignments(preparer_id, client_id) VALUES(?,?)", (pid, cid))
                v.audit(s.username, "assign_client", cid, new=person["username"], conn=c)
            for cid in sorted(have - want):
                c.execute("DELETE FROM assignments WHERE preparer_id=? AND client_id=?", (pid, cid))
                v.audit(s.username, "unassign_client", cid, new=person["username"], conn=c)
        return assign_page(request, pid, saved=True)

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

    def audit_new(a) -> str | None:
        """Entries on the log page never carry typed values or an uploaded file's name (scan names often hold the client's name)."""
        if a["path"]:
            return None
        if a["action"] == "upload" and a["new"] and " (" in a["new"]:
            return "(" + a["new"].rsplit(" (", 1)[1]
        return a["new"]

    @app.get("/audit")
    def audit_log(request: Request, user: str = "", action: str = "", client: str = "", q: str = ""):
        """The log with field values withheld: an entry that names a field says which box changed and by whom, never what was typed in it."""
        if (r := gate(request)) or (r := only(request, roles.CAN_READ_LOG)):
            return r
        who = request.state.session.username
        v.audit(who, "read_audit_log", new=f"user={user or '*'} action={action or '*'}")
        where, args = [], []
        for col, val in (("preparer", user), ("action", action), ("client_id", lists.client_id_of(client))):
            if val:
                where.append(f"{col}=?")
                args.append(val)
        if q.strip():  # words in the person, the action or the box name; never the values, which the log does not show
            for word in q.lower().split():
                where.append("(lower(preparer) LIKE ? OR lower(action) LIKE ? OR lower(coalesce(path,'')) LIKE ?)")
                args += [f"%{word}%"] * 3
        rows = v.q(f"SELECT * FROM audit {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY id DESC LIMIT 200", tuple(args))
        shown = [{**dict(a), "old": None if a["path"] else a["old"], "new": audit_new(a), "withheld": bool(a["path"] and (a["old"] or a["new"]))} for a in rows]
        users = [r["preparer"] for r in v.q("SELECT DISTINCT preparer FROM audit ORDER BY preparer")]
        actions = [r["action"] for r in v.q("SELECT DISTINCT action FROM audit ORDER BY action")]
        return page(request, "audit.html", audit=shown, intact=v.audit_intact(), users=users, actions=actions, user_f=user, action_f=action, client_f=client, q=q, nav="audit")

    # ------------------------------------------------------------- settings (this Mac only like setup; in server mode the admin port only)
    @app.get("/admin/settings")
    def settings_form(request: Request):
        if (r := gate(request)) or (r := only(request, roles.CAN_ADMIN)):
            return r
        return page(request, "settings.html", st=settings, csrf=request.state.session.csrf, error=None, saved=False, typed=None, ask_files=0)

    @app.post("/admin/settings")
    async def settings_save(request: Request):
        r, form = await admin_post(request)
        if r:
            return r
        try:
            new = dataclasses.replace(
                settings, office_address=None if server else str(form.get("office_address", "")).strip() or None, model=str(form.get("model", "")).strip() or settings.model,
                text_reader=str(form.get("text_reader", "")).strip() or settings.text_reader,
                watch_dir=Path(str(form.get("watch_dir", "")).strip()).expanduser() if str(form.get("watch_dir", "")).strip() else settings.watch_dir)
            if server:
                new.server_names = config.split_lines(str(form.get("server_names", "")))
                new.admin_logins = config.split_lines(str(form.get("admin_logins", "")))
                new.disk_check = str(form.get("disk_check", settings.disk_check))
                new.kms_key_arn = str(form.get("kms_key_arn", "")).strip() or None
                if (str(form.get("staff_port", "")).strip(), str(form.get("admin_port", "")).strip()) != (str(settings.staff_port), str(settings.admin_port)):
                    raise config.ConfigError("the ports cannot be changed on this page: the proxy forwards to fixed ports (deploy/server/files/Caddyfile), so a change here would take "
                                             "the app offline. Change both together: set STAFF_PORT and ADMIN_PORT in the server's firm.conf and run install.sh again")
                if request.url.hostname.lower() not in config.check_names(new.server_names):
                    raise config.ConfigError("keep the name you are using now in the server names, or this page would refuse you after the restart")
                if (new.disk_check, new.kms_key_arn) != (settings.disk_check, settings.kms_key_arn):
                    proven = await asyncio.to_thread(disk_result_for, new)
                    if not proven:
                        raise config.ConfigError(f"this server fails that disk check, so the app would be locked after the restart. {proven.reason}")
                if request.state.vpn_login not in config.check_logins(new.admin_logins):
                    raise config.ConfigError("keep your own VPN login in the administrator list, or no one could open this page after the restart")
            port = "" if server else str(form.get("port", "")).strip()
            if port:
                if not port.isdigit() or not 1024 <= int(port) <= 65535:
                    raise config.ConfigError("the port is a number from 1024 to 65535")
                new.port = int(port)
            new.watch_dir = config.check_watch_dir(new.watch_dir, settings.home, form.get("confirm_files") == "1")
            new.validate()
            if new.text_reader != "auto" and (why := ocr.unusable(new.text_reader)):
                raise config.ConfigError(f"the text reader {new.text_reader} cannot run on this computer: {why}")
            try:
                new.watch_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
            except OSError as e:
                raise config.ConfigError(f"the watched folder cannot be created: {e.strerror or e}") from None
            if not server and new.port != settings.port:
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
                        typed={k: str(form.get(k, "")) for k in ("office_address", "watch_dir", "model", "port", "server_names", "admin_logins", "disk_check", "kms_key_arn", "staff_port", "admin_port", "text_reader")}, ask_files=getattr(e, "n", 0))
        v.audit(request.state.session.username, "change_settings", new=f"{len(new.server_names)} server names, {len(new.admin_logins)} administrators, disk check {new.disk_check}, ports {new.staff_port} and {new.admin_port}" if server
                else f"office address {'set' if new.office_address else 'off'}, port {new.port}")
        restart()
        return page(request, "settings.html", st=new, csrf=request.state.session.csrf, error=None, saved=True, typed=None, ask_files=0)

    return app
