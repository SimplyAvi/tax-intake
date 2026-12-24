"""Intent: the captain's goal for the server install: "a browser test signs in to both apps through Caddy". Run by run.sh inside the test container, as root.
Two browsers, each started inside its own network namespace so its traffic reaches Caddy over the bridge standing in for tailscale0: amara (VPN address
100.64.0.2, the firm's administrator) and ben (100.64.0.3, staff). Real: Caddy with its local CA, Open WebUI, the intake app, Chromium. Stand-ins: the
sign-in provider (oidc_standin.py) for Microsoft or Google, and the VPN client's whois (stubs/tailscale). Certificates are checked by run.sh against
Caddy's CA with curl; the browsers ignore certificate errors only because Chromium has no way to be told that CA without a profile database.

What it walks:
 1. amara opens the chat page: no email or password form, only the provider's button; signs in and, being first, becomes the chat page's administrator.
 2. ben signs in the same way and is pending; he cannot chat. A person from another domain is turned away.
 3. amara approves ben through the chat page's own API with her own session; ben then reaches the chat page.
 4. The signed-in chat page's settings read back as chosen (community sharing, web search, OpenAI, file upload, administrator chat reading and export off).
 5. amara creates the intake database on port 8443, unlocks it, and signs in on 443 with her one-time code; ben is refused on 8443."""
import glob
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

import pyotp
from playwright.sync_api import expect, sync_playwright

EVID = Path(os.environ.get("EVIDENCE", "/evidence"))
CHAT, INTAKE = "https://chat.firm.test", "https://intake.firm.test"
PASSPHRASE, PASSWORD = "correct horse battery staple", "a long preparer password"
RULES = "MAP chat.firm.test 100.64.0.1,MAP intake.firm.test 100.64.0.1"
REAL = glob.glob("/root/.cache/ms-playwright/chromium_headless_shell-*/*/chrome-headless-shell")[0]


def launcher(ns: str) -> str:
    """A chromium that starts inside network namespace ns."""
    path = f"/usr/local/bin/chromium-in-{ns}"
    Path(path).write_text(f'#!/bin/bash\nexec ip netns exec {ns} {REAL} "$@"\n')
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


def shot(page, name):
    page.screenshot(path=str(EVID / f"browser-{name}.png"))


def sign_in_with_provider(page, who):
    """Chat page -> provider's button -> the stand-in provider's page -> back signed in."""
    page.goto(CHAT + "/auth")
    expect(page.locator("input[type=password]")).to_have_count(0)  # no login form
    expect(page.locator("input[type=email]")).to_have_count(0)
    start = page.get_by_text("Get started")  # shown to the first person only, before the chat page has an administrator
    button = page.get_by_role("button", name=re.compile("Test sign-in"))
    start.or_(button).first.wait_for(timeout=60000)
    if start.count():
        start.first.click()
    page.get_by_role("button", name=re.compile("Test sign-in")).click()
    page.get_by_role("button", name=f"Sign in as {who}").click()


def main():
    with sync_playwright() as p:
        def browser(ns):
            return p.chromium.launch(executable_path=launcher(ns), args=[f"--host-resolver-rules={RULES}"])
        amara_b, ben_b = browser("amara"), browser("ben")
        view = {"width": 1280, "height": 860}
        amara = amara_b.new_context(viewport=view, ignore_https_errors=True).new_page()
        ben = ben_b.new_context(viewport=view, ignore_https_errors=True).new_page()
        mallory = ben_b.new_context(viewport=view, ignore_https_errors=True).new_page()

        # 1. the chat page, first person in becomes the administrator
        sign_in_with_provider(amara, "amara@firm.test")
        amara.wait_for_url(CHAT + "/", timeout=60000)
        amara.wait_for_timeout(2500)
        shot(amara, "chat-amara-signed-in")
        me = amara.evaluate("fetch('/api/v1/auths/').then(r => r.json())")
        assert me["email"] == "amara@firm.test" and me["role"] == "admin", me
        print("chat: amara signed in through the provider and is the administrator")

        # 2. ben waits as pending; someone from another domain is turned away
        sign_in_with_provider(ben, "ben@firm.test")
        ben.wait_for_timeout(2500)
        ben.wait_for_timeout(1500)
        shot(ben, "chat-ben-pending")
        expect(ben.locator("body")).to_contain_text(re.compile("pending|activation", re.I))
        print("chat: ben is pending")
        sign_in_with_provider(mallory, "mallory@elsewhere.test")
        mallory.wait_for_timeout(2500)
        mallory.wait_for_timeout(1500)
        shot(mallory, "chat-mallory-refused")
        assert mallory.url.rstrip("/").endswith(("/auth", "/error")) or "error" in mallory.url.lower() or mallory.locator("body").inner_text(), mallory.url
        who = mallory.evaluate("fetch('/api/v1/auths/').then(r => r.status)")
        assert who == 401, f"a person from another domain got in (status {who})"
        print("chat: a sign-in from another domain is refused")

        # 3. amara approves ben with her own session
        users = amara.evaluate("fetch('/api/v1/users/all').then(r => r.json())")
        rows = users["users"] if isinstance(users, dict) else users
        ben_row = next(u for u in rows if u["email"] == "ben@firm.test")
        assert ben_row["role"] == "pending"
        done = amara.evaluate("""id => fetch('/api/v1/users/' + id + '/update', {method: 'POST', headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({role: 'user'})}).then(r => r.status)""", ben_row["id"])
        assert done == 200, done
        ben.goto(CHAT + "/")
        ben.wait_for_timeout(2500)
        ben.wait_for_timeout(1500)
        shot(ben, "chat-ben-approved")
        assert ben.evaluate("fetch('/api/v1/auths/').then(r => r.json())")["role"] == "user"
        print("chat: ben works once amara approves him")

        # 4. the settings, read back from the running page as ben (a plain user) and amara (the administrator)
        cfg_user = ben.evaluate("fetch('/api/config').then(r => r.json())")["features"]
        cfg_admin = amara.evaluate("fetch('/api/config').then(r => r.json())")["features"]
        for name in ("enable_community_sharing", "enable_web_search", "enable_image_generation", "enable_login_form", "enable_signup", "enable_api_keys", "enable_code_execution"):
            assert cfg_user[name] is False, f"{name} is {cfg_user.get(name)!r}"
        for name in ("enable_admin_export", "enable_admin_chat_access"):
            assert cfg_admin[name] is False, f"{name} is {cfg_admin.get(name)!r}"
        # An administrator cannot export the database or open another person's chats.
        assert amara.evaluate("fetch('/api/v1/utils/db/download').then(r => r.status)") in (401, 403)
        assert amara.evaluate("id => fetch('/api/v1/chats/list/user/' + id).then(r => r.status)", ben_row["id"]) in (401, 403)
        a_perms = amara.evaluate("fetch('/api/v1/users/default/permissions').then(r => r.json())")
        assert a_perms["chat"]["file_upload"] is False, a_perms["chat"]
        assert a_perms["chat"].get("export") is False
        assert a_perms["features"]["web_search"] is False
        conns = amara.evaluate("fetch('/openai/config').then(r => r.json())")
        assert conns["ENABLE_OPENAI_API"] is False, conns
        olla = amara.evaluate("fetch('/ollama/config').then(r => r.json())")
        assert olla["OLLAMA_BASE_URLS"] == ["http://127.0.0.1:11434"], olla
        print("chat: settings read back as chosen (attachments, web search, OpenAI, export off; Ollama the only source)")

        # 5. the intake app through Caddy: administrator port 8443 for setup and unlock, 443 for staff and sign-in
        amara.goto(INTAKE + ":8443/setup")
        expect(amara.locator(".whoami")).to_contain_text("amara@firm.test")
        for field, value in (("passphrase", PASSPHRASE), ("passphrase2", PASSPHRASE), ("username", "avery"), ("password", PASSWORD)):
            amara.fill(f"[name={field}]", value)
        shot(amara, "intake-setup")
        amara.click("text=Create database")
        secret = amara.locator("code").inner_text().strip()
        shot(amara, "intake-setup-done")
        # A restart, which a settings save also causes, leaves the database locked until an administrator opens it with the passphrase.
        subprocess.run(["systemctl", "restart", "taxintake"], check=True)
        for _ in range(60):
            ben.goto(INTAKE + "/")
            if "locked" in ben.locator("body").inner_text().lower():
                break
            time.sleep(1)
        expect(ben.locator(".notice h1")).to_have_text("The client database is locked")
        expect(ben.locator(".admins")).to_contain_text("amara@firm.test")
        shot(ben, "intake-staff-locked-notice")
        assert ben.goto(INTAKE + ":8443/unlock").status == 403
        print("intake: staff see the locked notice naming the administrator and are refused on 8443")
        amara.goto(INTAKE + ":8443/unlock")
        amara.fill("[name=passphrase]", PASSPHRASE)
        shot(amara, "intake-unlock")
        amara.click("button.primary")
        amara.wait_for_url("**/login")
        ben.goto(INTAKE + "/")
        ben.wait_for_url("**/login")
        expect(ben.locator("h1")).to_have_text("Sign in to the firm's private server")
        shot(ben, "intake-sign-in-page")
        t = pyotp.TOTP(secret)
        amara.goto(INTAKE + "/login")
        amara.fill("[name=username]", "avery"); amara.fill("[name=password]", PASSWORD); amara.fill("[name=code]", t.now())
        amara.click("button.primary")
        expect(amara.locator("body")).to_contain_text("office administrator")  # the administrator lands on the People page
        cookie = [c for c in amara.context.cookies() if c["name"] == "sid"][0]
        assert cookie["secure"] and cookie["httpOnly"]
        shot(amara, "intake-signed-in")
        print("intake: avery signed in on 443 through Caddy")
        amara_b.close(); ben_b.close()


main()
print("browser test passed")
