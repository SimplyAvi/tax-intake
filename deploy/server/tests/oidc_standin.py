"""A stand-in for the firm's Microsoft or Google sign-in, for tests only: a minimal OpenID Connect provider with a page that signs in as whichever
test person you press. It signs real RS256 ID tokens with a key made at start, serves discovery and keys, and accepts any client secret.
Run with the chat page's own Python (it has PyJWT and cryptography):  python oidc_standin.py HOST PORT ISSUER"""
import base64, hashlib, html, json, secrets, sys, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

HOST, PORT, ISSUER = sys.argv[1], int(sys.argv[2]), sys.argv[3]
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
# The third value is the provider's groups claim: the gateway test's allowed group is 11111111-..., which amara and mallory hold and ben does not.
IN_GROUP, OTHER_GROUP = "11111111-2222-3333-4444-555555555555", "99999999-8888-7777-6666-555555555555"
PEOPLE = {"amara": ("amara@firm.test", "Amara Okafor", [IN_GROUP]), "ben": ("ben@firm.test", "Ben Rivera", [OTHER_GROUP]), "mallory": ("mallory@elsewhere.test", "Mallory", [IN_GROUP])}
CODES = {}


def b64(n):
    return base64.urlsafe_b64encode(n.to_bytes((n.bit_length() + 7) // 8, "big")).rstrip(b"=").decode()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json", status=200):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(status); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query))
        if u.path == "/.well-known/openid-configuration":
            self.send(json.dumps({"issuer": ISSUER, "authorization_endpoint": ISSUER + "/authorize", "token_endpoint": ISSUER + "/token", "jwks_uri": ISSUER + "/jwks",
                                  "userinfo_endpoint": ISSUER + "/userinfo", "response_types_supported": ["code"], "subject_types_supported": ["public"],
                                  "id_token_signing_alg_values_supported": ["RS256"], "scopes_supported": ["openid", "email", "profile"],
                                  "token_endpoint_auth_methods_supported": ["client_secret_post", "client_secret_basic"], "code_challenge_methods_supported": ["S256"]}))
        elif u.path == "/jwks":
            n = KEY.public_key().public_numbers()
            self.send(json.dumps({"keys": [{"kty": "RSA", "use": "sig", "alg": "RS256", "kid": "k1", "n": b64(n.n), "e": b64(n.e)}]}))
        elif u.path == "/authorize":
            buttons = "".join(f'<form method="post" action="/authorize?{html.escape(u.query)}"><button name="who" value="{k}">Sign in as {html.escape(v[0])}</button></form>' for k, v in PEOPLE.items())
            self.send(f"<!doctype html><title>Test sign-in</title><h1>Test sign-in</h1><p>A stand-in for the firm's Microsoft or Google account.</p>{buttons}", "text/html")
        elif u.path == "/userinfo":
            tok = self.headers.get("Authorization", "")[7:]
            self.send(json.dumps(CODES.get(tok, {})))
        else:
            self.send("not found", "text/plain", 404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path); n = int(self.headers.get("content-length") or 0); body = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode()))
        if u.path == "/authorize":
            q = dict(urllib.parse.parse_qsl(u.query)); email, name, groups = PEOPLE[body["who"]]
            code = secrets.token_urlsafe(16)
            CODES[code] = {"sub": body["who"], "email": email, "email_verified": True, "name": name, "groups": groups, "nonce": q.get("nonce"), "client_id": q.get("client_id")}
            loc = q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": code, "state": q.get("state", "")})
            self.send_response(302); self.send_header("Location", loc); self.send_header("Content-Length", "0"); self.end_headers()
        elif u.path == "/token":
            claims = CODES.get(body.get("code"))
            if not claims:
                return self.send(json.dumps({"error": "invalid_grant"}), status=400)
            now = int(time.time()); at = secrets.token_urlsafe(16); CODES[at] = claims
            idt = jwt.encode({**{k: v for k, v in claims.items() if v is not None}, "iss": ISSUER, "aud": claims["client_id"], "iat": now, "exp": now + 600}, KEY, "RS256", {"kid": "k1"})
            self.send(json.dumps({"access_token": at, "token_type": "Bearer", "expires_in": 600, "id_token": idt}))
        else:
            self.send("not found", "text/plain", 404)


ThreadingHTTPServer((HOST, PORT), H).serve_forever()
