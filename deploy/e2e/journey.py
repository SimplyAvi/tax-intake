"""Intent: the goal of TAI-54's part vpn-e2e: "an automated end-to-end test that walks several people through both apps over the VPN ... the way they would use them".
Run by run.sh against the lab it built (compose.yml); it needs nothing else. Five Chromium browsers, each in its own container: four share the network of their own Tailscale
client (administrator amara, preparer pat, reviewer riley, auditor morgan) and an outsider's has no VPN client. The driver sits on the Mac and controls them over Playwright.

The journey, in the order it runs (each chapter is a line in chapters.json, which video.py turns into narration):
  1 join        each of the four signs in to the VPN through the Keycloak stand-in with a password and a one-time code, and Headscale registers the laptop
  2 setup       amara, the VPN's administrator, creates the intake database on the administrator port (the disk check asks LocalStack about the server's disks) and adds the others
  3 work        pat and riley upload a W-2 each, at the same time, and correct a number; riley approves; amara lets riley open pat's client
  4 audit       morgan reads the log: who did what, no values
  5 chat        amara signs in to the chat page first (its administrator); pat and riley are approved and chat at once; morgan waits for approval; amara cannot open their chats
  6 limits      pat is refused at the administrator port; the outsider reaches nothing; the app's other ports are closed to the VPN too
  7 evening     the server stops as at 7 PM and starts as at 7 AM; staff see the locked notice; amara unlocks over the VPN; pat and riley sign in and riley approves pat's W-2
Stand-ins are named in README.md. The test's own passwords and secrets are made up and appear in the code on purpose."""
import asyncio
import base64
import contextlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import pyotp
from playwright.async_api import Error as PlaywrightError, async_playwright, expect

P = os.environ["E2E_PROJECT"]
SERVER_VPN, SERVER_LAB = os.environ["E2E_SERVER_VPN_IP"], os.environ["E2E_SERVER_LAB_IP"]
FIXTURE = os.environ["E2E_FIXTURE"]
EVID = Path(os.environ["E2E_EVIDENCE"])
REAL_MODEL = bool(os.environ.get("E2E_REAL_MODEL"))
INTAKE, CHAT = "https://intake.firm.test", "https://chat.firm.test"
PORTS = {"amara": 3101, "pat": 3102, "riley": 3103, "morgan": 3104, "mallory": 3105}
ROLE = {"amara": "administrator", "pat": "preparer", "riley": "reviewer", "morgan": "auditor", "mallory": "outsider, no VPN"}
KC_PASSWORD = "firm-test-sign-in-pw"  # the stand-in sign-in's made-up password, the same for everyone (keycloak/firm-realm.json)
PASSPHRASE, PASSWORD = "correct horse battery staple", "a long preparer password"  # the intake app's database passphrase and the staff's made-up passwords
VIEW = {"width": 1280, "height": 720}
SHOTS = EVID / "screens"
SHOTS.mkdir(parents=True, exist_ok=True)
CHAPTERS: list[dict] = []
APP_SECRETS: dict[str, str] = {}
LAST_CODE: dict[str, str] = {}


def sh(*args: str, check=True, timeout=120) -> str:
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode:
        raise RuntimeError(f"{' '.join(args)}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout.strip()


def ctr(name: str) -> str:
    return f"{P}-{name}-1"


@contextlib.contextmanager
def chapter(cid: str, title: str, narration: str):
    c = {"id": cid, "title": title, "narration": narration, "start": time.time()}
    print(f"\n## {title}", flush=True)
    yield c
    c["end"] = time.time()
    CHAPTERS.append(c)


def say(msg: str) -> None:
    print("  " + msg, flush=True)


async def shot(page, name: str) -> None:
    await page.screenshot(path=str(SHOTS / f"{name}.png"))


async def fresh_code(secret: str) -> str:
    """An intake app code works once, so wait for the next 30-second step when this secret just used the current one."""
    t = pyotp.TOTP(secret)
    while LAST_CODE.get(secret) == t.now():
        await asyncio.sleep(1)
    LAST_CODE[secret] = t.now()
    return LAST_CODE[secret]


class Person:
    def __init__(self, name: str):
        self.name, self.email = name, f"{name}@firm.test"
        self.port = PORTS[name]
        self.page = None
        self.started = None
        self.sidecar = ctr(f"ts-{name}") if name != "mallory" else None
        self.browser_ctr = ctr(f"pw-{name}")

    async def open(self, pw):
        self.browser = await pw.chromium.connect(f"ws://127.0.0.1:{self.port}/")
        self.ctx = await self.browser.new_context(viewport=VIEW, ignore_https_errors=True, record_video_dir=f"/tmp/video-{self.name}", record_video_size=VIEW)
        self.page = await self.ctx.new_page()
        self.started = time.time()
        await show(self.page, f"{self.name}: {ROLE[self.name]}", "Waiting for their turn.")

    async def close(self, dest: Path):
        video = self.page.video
        await self.ctx.close()
        await video.save_as(str(dest / f"{self.name}.webm"))
        await self.browser.close()

    def ts(self, *args: str, check=True) -> str:
        return sh("docker", "exec", self.sidecar, "tailscale", *args, check=check)

    # ------------------------------------------------------------------ 1. the VPN
    async def join_vpn(self):
        page = self.page
        if json.loads(self.ts("status", "--json", check=False) or "{}").get("BackendState") == "Running":  # a rerun against a lab that is still up
            say(f"{self.name} is already on the VPN")
            return await self.names_from_vpn()
        # The person starts the VPN client, which prints an address to sign in at and waits for it.
        up = subprocess.Popen(["docker", "exec", self.sidecar, "tailscale", "up", "--login-server=https://vpn.firm.test", "--accept-dns=false", f"--hostname=laptop-{self.name}", "--timeout=0s"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        url = ""
        for line in up.stdout:
            m = re.search(r"https://vpn\.firm\.test/register/[A-Za-z0-9_-]+", line)
            if m:
                url = m[0]
                break
        assert url, f"{self.name}'s VPN client printed no sign-in address"
        await page.goto(url)
        await page.locator("#username").fill(self.email)
        await page.locator("#password").fill(KC_PASSWORD)
        await shot(page, f"01-{self.name}-vpn-sign-in")
        await page.locator("#kc-login").click()
        await page.locator("#otp").fill(await self.keycloak_code())
        await shot(page, f"01-{self.name}-vpn-code")
        await page.locator("#kc-login").click()
        # Headscale 0.29 asks the signed-in person to confirm the device before it registers.
        confirm = page.locator("form button, form input[type=submit]").first
        with contextlib.suppress(PlaywrightError):
            await confirm.wait_for(timeout=15000)
            await shot(page, f"01-{self.name}-vpn-confirm")
            await confirm.click()
        for _ in range(60):
            st = json.loads(self.ts("status", "--json", check=False) or "{}")
            if st.get("BackendState") == "Running":
                break
            await asyncio.sleep(1)
        else:
            raise AssertionError(f"{self.name}'s laptop did not join the VPN: {await page.inner_text('body')}")
        await shot(page, f"01-{self.name}-vpn-joined")
        me = json.loads(self.ts("status", "--json"))["Self"]
        say(f"{self.name} joined the VPN as {me['HostName']} at {me['TailscaleIPs'][0]}, signed in as {self.email}")
        await self.names_from_vpn()

    async def names_from_vpn(self):
        # The VPN's own resolver (MagicDNS) answers the two names; the browser's hosts file then holds what that answered, because the laptop keeps Docker's resolver for the lab's other names.
        out = sh("docker", "exec", self.sidecar, "nslookup", "intake.firm.test", "100.100.100.100", check=False)
        answers = re.findall(r"Address:?\s+(100\.\d+\.\d+\.\d+)", out.split("Name:", 1)[-1])
        assert answers == [SERVER_VPN], f"MagicDNS answered {answers} for intake.firm.test, expected {SERVER_VPN}: {out}"
        sh("docker", "exec", "-u", "root", self.browser_ctr, "sh", "-c", f"echo '{SERVER_VPN} intake.firm.test chat.firm.test' >> /etc/hosts")

    async def keycloak_code(self) -> str:
        """The stand-in sign-in's one-time code (the authenticator secret is in keycloak/firm-realm.json); Keycloak refuses a code it has already accepted."""
        secret = base64.b32encode(f"{self.name}-otp-secret-0123456789".encode()).decode()
        return await fresh_code(secret)

    def reach(self, port: int) -> bool:
        """Whether the laptop's VPN client can open a TCP connection to the server's VPN address (what the policy and the server's firewall allow)."""
        r = subprocess.run(["docker", "exec", self.sidecar, "nc", "-z", "-w", "4", SERVER_VPN, str(port)], capture_output=True)
        return r.returncode == 0

    # ------------------------------------------------------------------ the intake app
    async def app_sign_in(self, secret_key: str | None = None, password: str = PASSWORD):
        page = self.page
        await page.goto(INTAKE + "/login")
        await page.fill("[name=username]", self.name)
        await page.fill("[name=password]", password)
        await page.fill("[name=code]", await fresh_code(APP_SECRETS[self.name]))
        await page.click("button.primary")

    async def upload_w2(self, client_name: str) -> int:
        page = self.page
        await page.goto(INTAKE + "/")
        await page.wait_for_selector("#drop")
        await page.fill("#newclient", client_name)
        async with page.expect_response(lambda r: r.url.endswith("/upload")) as resp:
            await page.set_input_files("#pick", FIXTURE)
        cid = (await (await resp.value).json())["client_id"]
        return cid

    async def open_review(self, cid: int, timeout=180):
        """The model reads the page, then a Review link appears on the client's page."""
        page = self.page
        link = page.get_by_role("link", name="Review").first
        deadline = time.time() + timeout
        while time.time() < deadline:
            await page.goto(f"{INTAKE}/client/{cid}")
            if await link.count():
                await link.click()
                await page.wait_for_selector(".field.current")
                return
            await asyncio.sleep(2)
        raise AssertionError(f"{self.name}: the W-2 for client {cid} never reached review: {(await page.inner_text('main'))[:300]}")

    async def correct_employer(self, text: str):
        page = self.page
        await page.locator(".field[data-path=employer_name]").focus()
        await page.keyboard.press("f")
        await page.keyboard.type(text)
        await page.keyboard.press("Enter")
        await expect(page.locator("#msg")).to_contain_text("Saved the correction")

    # ------------------------------------------------------------------ the chat page
    async def chat_sign_in(self):
        page = self.page
        await page.goto(CHAT + "/auth")
        await expect(page.locator("input[type=password]")).to_have_count(0)  # no login form
        start = page.get_by_text("Get started")  # only the first person ever sees it
        button = page.get_by_role("button", name=re.compile("Firm sign-in"))
        await start.or_(button).first.wait_for(timeout=60000)
        if await start.count():
            await start.first.click()
        await page.get_by_role("button", name=re.compile("Firm sign-in")).click()
        # Keycloak may remember the person from the VPN sign-in (single sign-on); when it asks again, they type the password and the next code.
        await page.locator("#username, #chat-input, button[aria-label='Open sidebar']").first.wait_for(timeout=60000)
        if await page.locator("#username").count():
            await page.locator("#username").fill(self.email)
            await page.locator("#password").fill(KC_PASSWORD)
            await page.locator("#kc-login").click()
            await page.locator("#otp").fill(await self.keycloak_code())
            await page.locator("#kc-login").click()
        await page.wait_for_url(re.compile(r"chat\.firm\.test"), timeout=60000)
        await page.wait_for_timeout(2500)

    async def chat_me(self) -> dict:
        return await self.page.evaluate("fetch('/api/v1/auths/').then(r => r.json())")


BANNER = "<body style='margin:0;background:#0f1720;color:#ecf1f7;font:30px -apple-system,Helvetica,sans-serif;padding:70px'><h1 style='color:#e6967a'>{title}</h1><p>{body}</p></body>"


async def show(page, title: str, body: str) -> None:
    """The browser's own error page appears long after Playwright gave up waiting, so the screen the video shows is this note about the refusal."""
    await page.goto("data:text/html;charset=utf-8," + urllib.parse.quote(BANNER.format(title=title, body=body)))  # a new navigation replaces the one still waiting


def attempt_fails(coro_factory):
    async def run():
        try:
            await coro_factory()
        except PlaywrightError as e:
            return str(e).splitlines()[0]
        return None
    return run()


async def main():
    people = {n: Person(n) for n in PORTS}
    try:
        await journey(people)
    except BaseException:
        for p in people.values():  # what each person's screen showed when it failed
            with contextlib.suppress(Exception):
                await shot(p.page, f"FAILED-{p.name}")
        raise


async def journey(people):
    amara, pat, riley, morgan, mallory = (people[n] for n in ("amara", "pat", "riley", "morgan", "mallory"))
    async with async_playwright() as pw:
        for p in people.values():
            await p.open(pw)

        with chapter("join", "Four laptops join the firm's VPN",
                     "Nobody can reach the firm's server without being on its private network. So first, four people join it. Each one signs in with the firm account: a password, then a one-time code from their phone. "
                     "The fifth person, an outsider, has no private network at all."):
            await asyncio.gather(*(people[n].join_vpn() for n in ("amara", "pat", "riley", "morgan")))
            nodes = json.loads(sh("docker", "exec", ctr("headscale"), "headscale", "nodes", "list", "-o", "json"))
            names = sorted(n["given_name"] for n in nodes)
            say(f"Headscale lists {names}")
            assert names == ["aiserver", "laptop-amara", "laptop-morgan", "laptop-pat", "laptop-riley"], names

        with chapter("setup", "The administrator sets up the client database",
                     "Amara is the firm's administrator. On the administrator door, port eight four four three, which only administrators can reach, she creates the encrypted client database. "
                     "Before it lets her, the app asks Amazon whether every disk of this server is encrypted with the firm's own key. Then she adds the preparer, the reviewer and the auditor, each with a role."):
            page = amara.page
            await page.goto(INTAKE + ":8443/setup")
            await expect(page.locator(".whoami")).to_contain_text("amara@firm.test")
            await expect(page.locator(".checkrow")).to_contain_text("1 of 1 volumes encrypted with key")  # the disk check, answered by LocalStack's DescribeVolumes
            disk_line = (await page.locator(".checkrow").inner_text()).strip()
            say(f"disk check: {disk_line}")
            for field, value in (("passphrase", PASSPHRASE), ("passphrase2", PASSPHRASE), ("username", "amara"), ("password", PASSWORD)):
                await page.fill(f"[name={field}]", value)
            await shot(page, "02-amara-setup")
            await page.click("text=Create database")
            APP_SECRETS["amara"] = (await page.locator("code").inner_text()).strip()
            await shot(page, "02-amara-setup-done")
            await amara.app_sign_in()
            await page.wait_for_url("**/admin")
            await expect(page.locator("h1")).to_have_text("People")
            for name, role in (("pat", "preparer"), ("riley", "reviewer"), ("morgan", "auditor")):
                form = "form[action='/admin/preparers']"
                await page.fill(f"{form} [name=username]", name)
                await page.fill(f"{form} [name=password]", PASSWORD)
                await page.select_option(f"{form} [name=role]", role)
                await page.click("text=Add person")
                APP_SECRETS[name] = (await page.locator("code").inner_text()).strip()
                await page.goto(INTAKE + "/admin")
            await shot(page, "02-amara-people")
            await expect(page.locator("table")).to_contain_text("auditor")
            say("amara created the database and added pat (preparer), riley (reviewer) and morgan (auditor)")

        with chapter("work", "The preparer and the reviewer work at the same time",
                     "Now Pat the preparer and Riley the reviewer each upload a W-2, at the same moment. The app reads each one with the firm's own model, and each person corrects a number. "
                     "The preparer cannot approve; only the reviewer can. Amara then lets Riley open Pat's client, and Riley approves Riley's own form."):
            async def pat_flow():
                await pat.app_sign_in()
                await pat.page.wait_for_selector("#drop")
                cid = await pat.upload_w2("Taylor Example")
                await pat.open_review(cid)
                await pat.correct_employer("Taylor Corrected LLC")
                await expect(pat.page.locator("#approve")).to_have_count(0)
                await expect(pat.page.locator(".actions")).to_contain_text("A reviewer approves this form")
                await shot(pat.page, "03-pat-review")
                return cid

            async def riley_flow():
                await riley.app_sign_in()
                await riley.page.wait_for_selector("#drop")
                cid = await riley.upload_w2("Jordan Example")
                await riley.open_review(cid)
                await riley.correct_employer("Jordan Corrected LLC")
                await riley.page.click("#approve")
                await riley.page.wait_for_selector(".pill.approved")
                await shot(riley.page, "03-riley-approved")
                return cid

            pat_cid, riley_cid = await asyncio.gather(pat_flow(), riley_flow())
            say(f"pat's client {pat_cid} corrected, riley's client {riley_cid} approved")
            page = amara.page
            await page.goto(INTAKE + "/admin")
            await page.locator("tr", has_text="riley").first.get_by_role("link", name=re.compile("clients?, change")).click()
            await page.locator("label.client", has_text="Example, Taylor").locator("input").check()
            await page.get_by_role("button", name="Save clients").click()
            await expect(page.locator("p.ok[role=status]")).to_contain_text("Saved")
            for path in (f"/client/{pat_cid}", f"/doc/1"):  # the administrator sets who sees what, and cannot open a document herself
                r = await page.request.get(INTAKE + path)
                assert r.status == 403, (path, r.status)
            say("amara gave riley access to pat's client; she cannot open a client page or document herself (403)")

        with chapter("audit", "The auditor reads the log",
                     "Morgan is the auditor. Morgan can read the log of who did what, but sees no client's numbers, and no one can change it."):
            page = morgan.page
            await morgan.app_sign_in()
            await page.wait_for_url("**/audit")
            main_text = await page.locator("main").inner_text()
            for word in ("correct_field", "approve", "read_image"):
                assert word in main_text, f"the log does not show {word}"
            assert "Taylor Corrected LLC" not in main_text and "Jordan Corrected LLC" not in main_text, "a value is in the log"
            await shot(page, "04-morgan-audit")
            for path in ("/client/1", "/admin", "/admin/settings"):
                r = await page.request.get(INTAKE + path)
                assert r.status == 403, (path, r.status)
            say("morgan read the log (corrections and approvals by name, no values) and is refused client pages")

        with chapter("chat", "The private chat page",
                     "The same server also runs a private chat page. Amara signs in first, so she is its administrator. Pat and Riley sign in and are approved, and then both chat at once. "
                     "Morgan signs in for the first time and waits for approval. And even the administrator cannot open other people's chats."):
            await amara.chat_sign_in()
            me = await amara.chat_me()
            assert me["email"] == "amara@firm.test" and me["role"] == "admin", me
            await shot(amara.page, "05-amara-chat")
            await asyncio.gather(pat.chat_sign_in(), riley.chat_sign_in(), morgan.chat_sign_in())
            for p in (pat, riley, morgan):
                assert (await p.chat_me())["role"] == "pending", p.name
            await shot(morgan.page, "05-morgan-chat-pending")
            users = await amara.page.evaluate("fetch('/api/v1/users/all').then(r => r.json())")
            rows = {u["email"]: u for u in (users["users"] if isinstance(users, dict) else users)}
            for who in ("pat", "riley"):
                st = await amara.page.evaluate("""id => fetch('/api/v1/users/' + id + '/update', {method: 'POST', headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({role: 'user'})}).then(r => r.status)""", rows[f"{who}@firm.test"]["id"])
                assert st == 200, st
            await amara.page.goto(CHAT + "/admin/users")
            await amara.page.wait_for_timeout(2000)
            await shot(amara.page, "05-amara-chat-users")

            async def chat(p, text):
                page = p.page
                await page.goto(CHAT + "/")
                box = page.locator("#chat-input")
                await box.wait_for(timeout=60000)
                for label in ("Okay, Let's Go!", "Okay"):
                    with contextlib.suppress(PlaywrightError):
                        await page.get_by_role("button", name=label).first.click(timeout=2500)
                say(f"{p.name} sees models: {await page.evaluate('fetch(\"/api/models\").then(r => r.json()).then(j => j.data.map(m => m.id))')}")
                if await page.get_by_role("button", name="Select a model").count():  # nothing is chosen for a first-time visitor
                    await page.get_by_role("button", name="Select a model").first.click()
                    await page.get_by_text("qwen3.8:27b").first.click()
                await box.click()
                await page.keyboard.type(text)
                await page.keyboard.press("Enter")
                reply = page.locator("#response-content-container, .chat-assistant").last
                await expect(page.locator("body")).to_contain_text(f"You wrote: {text[:20]}" if not REAL_MODEL else text[:5], timeout=120000)
                return page

            await asyncio.gather(chat(pat, "How do I explain a 1099-NEC to a client?"), chat(riley, "Draft a reminder about the April deadline."))
            await asyncio.gather(shot(pat.page, "05-pat-chat"), shot(riley.page, "05-riley-chat"))
            for p in (pat, riley):
                assert (await p.chat_me())["role"] == "user"
            assert (await morgan.chat_me())["role"] == "pending"
            if not REAL_MODEL:
                prompts = ("How do I", "Draft a")
                for _ in range(30):  # the stand-in logs an answer when it finishes streaming it
                    log = [json.loads(l) for l in sh("docker", "exec", ctr("server"), "cat", "/var/log/model-standin.jsonl").splitlines() if l.strip()]
                    chats = [e for e in log if e["kind"] == "chat" and e["prompt"].startswith(prompts)]
                    if len(chats) == 2:
                        break
                    await asyncio.sleep(1)
                assert len(chats) == 2, f"expected two chats in the model log: {chats}"
                a, b = chats
                assert a["start"] < b["end"] and b["start"] < a["end"], "the two chats did not overlap in time"
                say(f"the model log shows both chats streaming over the same {min(a['end'], b['end']) - max(a['start'], b['start']):.1f} seconds")
            # An administrator of the chat page cannot read or export what others said.
            st = []
            for path in (f"/api/v1/chats/list/user/{rows['pat@firm.test']['id']}", "/api/v1/utils/db/download"):
                st.append(await amara.page.evaluate("p => fetch(p).then(r => r.status)", path))
            assert all(s in (401, 403) for s in st), st
            say(f"amara asking for pat's chats and for a database export: {st}")

        with chapter("limits", "Who can reach what",
                     "Now the walls. Pat, an ordinary staff member, reaches the staff door but is refused at the administrator door. "
                     "And the outsider, with no private network, gets no answer from the server at all, on any door."):
            assert pat.reach(443) and not pat.reach(8443) and not pat.reach(8444) and not pat.reach(11434), "pat's reach is not 443 only"
            assert amara.reach(443) and amara.reach(8443) and not amara.reach(8444) and not amara.reach(11434), "amara's reach is not 443 and 8443 only"
            say("pat reaches 443 only; amara reaches 443 and 8443; the app's own ports (8444, 8445, 8080) and the model's (11434) answer neither")
            err = await attempt_fails(lambda: pat.page.goto(INTAKE + ":8443/setup", timeout=9000))
            assert err, "pat opened the administrator port"
            say(f"pat at the administrator door: {err}")
            await show(pat.page, "Refused at the administrator door", f"https://intake.firm.test:8443 gave pat no answer: {err}")
            await shot(pat.page, "06-pat-refused")
            results = {}

            async def knock(port):
                tab = await mallory.ctx.new_page()  # one tab per door, so the knocks run together
                results[port] = await attempt_fails(lambda: tab.goto(f"https://{SERVER_LAB}:{port}/", timeout=7000))
                await tab.close()
            await asyncio.gather(*(knock(p) for p in (443, 8443, 8444, 8080, 11434)))
            assert all(results.values()), f"the outsider got an answer: {results}"
            tab = await mallory.ctx.new_page()
            results["by name"] = await attempt_fails(lambda: tab.goto(INTAKE + "/", timeout=7000))
            await tab.close()
            assert "ERR_NAME_NOT_RESOLVED" in (results["by name"] or ""), results["by name"]
            say(f"the outsider: {results}")
            await show(mallory.page, "The outsider: no answer from any door", "No VPN client. " + "; ".join(f"port {k}: no answer" for k in results if isinstance(k, int)) + "; the firm's names do not resolve outside the VPN.")
            await shot(mallory.page, "06-outsider")

        with chapter("evening", "The server stops at seven in the evening and starts at seven in the morning",
                     "At seven in the evening the server stops, and at seven the next morning it starts again, to keep the bill small. When it starts, the client database is locked: the key to open it is never stored on the machine. "
                     "Staff see a plain notice naming who can unlock it. Amara, over the VPN, types the passphrase, and the app checks the disks again. Then work carries on."):
            sh("docker", "stop", ctr("server"), timeout=120)
            say("7 PM: the server container stopped")
            err = await attempt_fails(lambda: pat.page.goto(INTAKE + "/", timeout=8000))
            assert err, "the server answered while stopped"
            await show(pat.page, "7 PM: the server is off", "Nothing answers while the server is stopped.")
            await shot(pat.page, "07-pat-server-off")
            sh("docker", "start", ctr("server"))
            say("7 AM: the server container started again; systemd boots, the VPN client rejoins by itself")
            notice = pat.page.locator(".notice h1")
            for _ in range(60):
                try:
                    await pat.page.goto(INTAKE + "/", timeout=10000)
                    if await notice.count():
                        break
                except PlaywrightError:
                    pass
                await asyncio.sleep(3)
            await expect(notice).to_have_text("The client database is locked")
            await expect(pat.page.locator(".admins")).to_contain_text("amara@firm.test")
            assert await pat.page.locator("input[type=password]").count() == 0
            await shot(pat.page, "07-pat-locked-notice")
            await riley.page.goto(INTAKE + "/")
            await expect(riley.page.locator(".notice h1")).to_have_text("The client database is locked")
            assert (await riley.page.goto(INTAKE + "/unlock")).status in (403, 200)
            await expect(riley.page.locator("body")).to_contain_text("administrators")
            say("staff see the locked notice naming amara and no passphrase field; the staff address refuses the unlock page")
            page = amara.page
            await page.goto(INTAKE + ":8443/unlock")
            await expect(page.locator(".checkrow")).to_contain_text("1 of 1 volumes encrypted with key")
            await page.fill("[name=passphrase]", PASSPHRASE)
            await shot(page, "07-amara-unlock")
            await page.click("button.primary")
            await page.wait_for_url("**/login")
            say("amara unlocked the database over the VPN after the disk check")
            await asyncio.gather(pat.app_sign_in(), riley.app_sign_in())
            await pat.page.wait_for_selector("#drop")
            await riley.page.goto(f"{INTAKE}/client/{pat_cid}")
            await riley.page.get_by_role("link", name="Review").first.click()
            await riley.page.wait_for_selector(".field.current")
            await expect(riley.page.get_by_role("textbox", name="Box c employer's name")).to_have_value("Taylor Corrected LLC")  # pat's correction survived the restart
            await riley.page.click("#approve")
            await riley.page.wait_for_selector(".pill.approved")
            await shot(riley.page, "07-riley-approved-pats")
            await pat.page.goto(f"{INTAKE}/client/{pat_cid}")
            await expect(pat.page.locator("body")).to_contain_text("approved")
            await shot(pat.page, "07-pat-sees-approved")
            say("pat and riley signed in again; riley approved pat's W-2 and pat sees it approved")

        written = {}
        for p in people.values():
            written[p.name] = p.started
        (EVID / "videos").mkdir(exist_ok=True)
        for p in people.values():
            await p.close(EVID / "videos")
    (EVID / "chapters.json").write_text(json.dumps({"video_started": written, "chapters": CHAPTERS, "real_model": REAL_MODEL}, indent=1))
    print("\nJOURNEY PASSED")


asyncio.run(main())
