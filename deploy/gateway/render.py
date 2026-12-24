#!/usr/bin/env python3
"""Writes the gateway's configuration files from the firm's settings:  ./render.py --config gateway.conf [--out DIR]
Run it again whenever a person is added to or removed from STAFF_LOGINS or ADMIN_LOGINS, or once the AI server has joined and AISERVER_VPN_IP is known.
The settings file is read as data, never run."""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = {"VPN_NAME", "TAILNET_DOMAIN", "GATEWAY_PUBLIC_IP", "INTAKE_NAME", "CHAT_NAME", "AISERVER_VPN_IP", "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_ALLOWED_DOMAINS",
        "OIDC_ALLOWED_GROUPS", "EMAIL_VERIFIED_REQUIRED", "STAFF_LOGINS", "ADMIN_LOGINS", "NODE_EXPIRY", "PRIVATE_SUBNET"}
REQUIRED = KEYS - {"AISERVER_VPN_IP", "OIDC_ALLOWED_GROUPS", "EMAIL_VERIFIED_REQUIRED", "NODE_EXPIRY"}
SAFE = re.compile(r"[A-Za-z0-9._:/@=+, -]*")  # nothing that could end a line or a quote in the files these values go into


def read_settings(path: Path) -> dict[str, str]:
    c: dict[str, str] = {}
    for line in path.read_text().splitlines():
        m = re.match(r"\s*([A-Z_]+)=(.*)$", line.split("#", 1)[0])
        if not m:
            continue
        if m[1] not in KEYS:
            sys.exit(f"{path}: unknown setting {m[1]}")
        c[m[1]] = m[2].strip()
    for k in sorted(REQUIRED):
        if not c.get(k):
            sys.exit(f"{path}: {k} is empty")
    for k, v in c.items():
        if not SAFE.fullmatch(v):
            sys.exit(f"{path}: {k} holds a character that is not allowed")
    c.setdefault("NODE_EXPIRY", "90d")
    c.setdefault("EMAIL_VERIFIED_REQUIRED", "true")
    if c["EMAIL_VERIFIED_REQUIRED"] not in ("true", "false"):
        sys.exit("EMAIL_VERIFIED_REQUIRED is true or false")
    return c


def values(c: dict[str, str]) -> dict[str, str]:
    yaml_list = lambda words: "\n".join(f"    - {w}" for w in words.split())
    v = dict(c)
    v["ALLOWED_DOMAINS"] = yaml_list(c["OIDC_ALLOWED_DOMAINS"])
    groups = c.get("OIDC_ALLOWED_GROUPS", "")
    v["ALLOWED_GROUPS_BLOCK"] = "  allowed_groups:\n" + yaml_list(groups) if groups else ""
    v["STAFF_JSON"] = ", ".join(json.dumps(w) for w in c["STAFF_LOGINS"].split())
    v["ADMIN_JSON"] = ", ".join(json.dumps(w) for w in c["ADMIN_LOGINS"].split())
    ip = c.get("AISERVER_VPN_IP", "")
    v["RECORDS"] = json.dumps([{"name": c[n], "type": "A", "value": ip} for n in ("INTAKE_NAME", "CHAT_NAME")] if ip else [], indent=2)
    return v


def render(text: str, v: dict[str, str]) -> str:
    return re.sub(r"@([A-Z_]+)@", lambda m: v[m[1]], text)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=HERE / "out")
    a = ap.parse_args()
    v = values(read_settings(a.config))
    out = a.out
    for d in ("data", "host", "secrets"):
        (out / d).mkdir(parents=True, exist_ok=True)
    t = HERE / "templates"
    for name in ("headscale-config.yaml", "policy.hujson", "headplane-config.yaml", "Caddyfile", "docker-compose.yml"):
        (out / name).write_text(re.sub(r"\n{3,}", "\n\n", render((t / name).read_text(), v)))
    (out / "data" / "extra-records.json").write_text(render((t / "extra-records.json").read_text(), v))
    (out / "host" / "nat.nft").write_text(render((t / "nat.nft").read_text(), v))
    shutil.copy(t / "99-gateway.conf", out / "host" / "99-gateway.conf")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
