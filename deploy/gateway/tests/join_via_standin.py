"""Finishes a VPN client's sign-in the way a person's browser would, against the stand-in provider:  join_via_standin.py AUTH_URL WHO
AUTH_URL is the address the VPN client printed (its host is the gateway's public name, so only its path is used); WHO is a name in oidc_standin.py.
Prints the status Headscale answered on its callback."""
import http.cookiejar, sys, urllib.error, urllib.parse, urllib.request

HEADSCALE = "http://headscale:8080"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


jar = http.cookiejar.CookieJar()
web = urllib.request.build_opener(NoRedirect, urllib.request.HTTPCookieProcessor(jar))


def get(url, data=None):
    try:
        r = web.open(url, data=data)
        return r.status, r.headers.get("Location"), r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), e.read().decode(errors="replace")


auth_url, who = sys.argv[1:3]
status, to_provider, _ = get(HEADSCALE + urllib.parse.urlparse(auth_url).path)
assert status in (302, 303) and to_provider, f"Headscale did not send the client to the provider ({status})"
status, back, _ = get(to_provider, urllib.parse.urlencode({"who": who}).encode())
assert status == 302 and back, f"the provider did not send the person back ({status})"
cb = urllib.parse.urlparse(back)
status, _, body = get(f"{HEADSCALE}{cb.path}?{cb.query}")
print(f"callback for {who}: {status} {' '.join(body.split())[:160]}")
