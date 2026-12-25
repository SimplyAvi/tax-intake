"""Finishes a VPN client's sign-in the way a person's browser would, against the stand-in provider:  join_via_standin.py AUTH_URL WHO
AUTH_URL is the address the VPN client printed (its host is the gateway's public name, so only its path is used); WHO is a name in oidc_standin.py.
Prints the status Headscale answered on its callback."""
import re, sys, urllib.error, urllib.parse, urllib.request

HEADSCALE = "http://headscale:8080"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


web = urllib.request.build_opener(NoRedirect)
cookies: dict[str, str] = {}  # kept by hand: Headscale marks its state cookie Secure because its public address is https, and this test reaches it over http


def get(url, data=None):
    req = urllib.request.Request(url, data=data, headers={"Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items())} if cookies else {})
    try:
        r = web.open(req)
    except urllib.error.HTTPError as e:
        r = e
    for c in r.headers.get_all("Set-Cookie") or []:
        k, _, v = c.split(";", 1)[0].partition("=")
        cookies[k] = v
    return r.status if hasattr(r, "status") else r.code, r.headers.get("Location"), r.read().decode(errors="replace")


auth_url, who = sys.argv[1:3]
status, to_provider, _ = get(HEADSCALE + urllib.parse.urlparse(auth_url).path)
assert status in (302, 303) and to_provider, f"Headscale did not send the client to the provider ({status})"
status, back, _ = get(to_provider, urllib.parse.urlencode({"who": who}).encode())
assert status == 302 and back, f"the provider did not send the person back ({status})"
cb = urllib.parse.urlparse(back)
status, location, body = get(f"{HEADSCALE}{cb.path}?{cb.query}")
if status == 303 and location and "/register/confirm/" in location:
    # Headscale 0.29 shows a confirmation page after a successful sign-in; pressing its button is what registers the device.
    path = urllib.parse.urlparse(location).path
    status, _, page = get(HEADSCALE + path)
    form = re.search(r"<form[^>]*>", page)
    assert status == 200 and form, f"no confirmation page ({status})"
    action = re.search(r'action="([^"]*)"', form[0])
    fields = {m[1]: m[2] for m in re.finditer(r'<input[^>]*name="([^"]*)"[^>]*value="([^"]*)"', page)}
    status, location, body = get(HEADSCALE + (urllib.parse.urlparse(action[1]).path if action and action[1] else path), urllib.parse.urlencode(fields).encode())
text = re.sub(r"<[^>]+>", " ", body.split("</head>")[-1])
print(f"callback for {who}: {status} {location or ''} {' '.join(text.split())[:160]}")
