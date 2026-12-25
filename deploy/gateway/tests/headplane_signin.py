"""An administrator signs in to Headplane over HTTPS with the sign-in stand-in: /admin/oidc/start, the provider's page, the callback, then the signed-in page.
Usage: headplane_signin.py HEADPLANE_IP NAME WHO. Prints each step; BREAK=callback-fails forges the state and BREAK=session-lost drops the cookies before the signed-in page, and each must fail; exits 1 unless the last page is signed in."""
import http.client, os, socket, ssl, sys, urllib.parse

ip, name, who = sys.argv[1:4]
jar = {}
ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE


def get(url, body=None):
    u = urllib.parse.urlparse(url)
    if u.hostname == name:
        c = http.client.HTTPSConnection(name, 443, timeout=20)
        c.sock = ctx.wrap_socket(socket.create_connection((ip, 443), timeout=20), server_hostname=name)
    else:
        c = http.client.HTTPConnection(u.hostname, u.port or 80, timeout=20)
    h = {"Host": u.netloc, "Cookie": "; ".join(f"{k}={v}" for k, v in jar.items())} if u.hostname == name else {}
    if body is not None:
        h["Content-Type"] = "application/x-www-form-urlencoded"
    c.request("POST" if body is not None else "GET", u.path + ("?" + u.query if u.query else ""), body, h)
    r = c.getresponse(); data = r.read().decode("utf-8", "replace")
    if u.hostname == name:
        for k, v in r.getheaders():
            if k.lower() == "set-cookie":
                p = v.split(";")[0]; jar[p.split("=", 1)[0]] = p.split("=", 1)[1]
    return r.status, r.getheader("Location"), data


def follow(url, body=None):
    s, loc, data = get(url, body)
    print(f"{'POST' if body is not None else 'GET '} {url.split('?')[0]} -> {s}")
    return s, (urllib.parse.urljoin(url, loc) if loc else None), data


s, loc, _ = follow(f"https://{name}/admin/oidc/start")
assert s in (302, 303) and loc, "the start page did not send the browser to the provider"
s, loc2, _ = follow(loc, urllib.parse.urlencode({"who": who}))
assert s in (302, 303) and loc2 and loc2.startswith(f"https://{name}/admin/oidc/callback"), f"the provider did not return to Headplane's https address: {loc2}"
if os.environ.get("BREAK") == "callback-fails":
    loc2 = loc2.rsplit("state=", 1)[0] + "state=forged"
s, loc3, data = follow(loc2)
assert s in (302, 303) and loc3, f"the callback did not sign anyone in: {s} {data[:200]}"
url = loc3
if os.environ.get("BREAK") == "session-lost":
    jar.clear()
for _ in range(4):
    s, nxt, page = follow(url)
    print("  ->", nxt)
    if s not in (301, 302, 303) or not nxt:
        break
    url = nxt
print("signed-in page:", s, url, "|", "login button present" if "oidc/start" in page or "/login" in url else "no login button")
sys.exit(0 if s == 200 and "oidc/start" not in page and "/login" not in url else 1)
