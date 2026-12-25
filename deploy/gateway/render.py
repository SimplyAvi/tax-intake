#!/usr/bin/env python3
"""Writes the gateway's configuration files from the firm's settings:  ./render.py --config gateway.conf [--out DIR]
Run it again whenever a person is added to or removed from ADMIN_LOGINS, or once the AI server and the gateway have joined the VPN and AISERVER_VPN_IP and GATEWAY_VPN_IP are known.
The settings file is read as data, never run."""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = {"VPN_NAME", "TAILNET_DOMAIN", "GATEWAY_PUBLIC_IP", "INTAKE_NAME", "CHAT_NAME", "AISERVER_VPN_IP", "GATEWAY_VPN_IP", "HEADPLANE_NAME", "TLS_MODE", "AWS_REGION", "OIDC_ISSUER", "OIDC_CLIENT_ID", "OIDC_ALLOWED_DOMAINS",
        "OIDC_ALLOWED_GROUPS", "EMAIL_VERIFIED_REQUIRED", "ADMIN_LOGINS", "NODE_EXPIRY"}
REQUIRED = KEYS - {"AISERVER_VPN_IP", "GATEWAY_VPN_IP", "TLS_MODE", "AWS_REGION", "OIDC_ALLOWED_GROUPS", "EMAIL_VERIFIED_REQUIRED", "NODE_EXPIRY"}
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
    c.setdefault("TLS_MODE", "dns")
    c.setdefault("AWS_REGION", "us-east-1")
    if c["TLS_MODE"] not in ("dns", "local-ca"):
        sys.exit("TLS_MODE is dns or local-ca")
    if c["EMAIL_VERIFIED_REQUIRED"] not in ("true", "false"):
        sys.exit("EMAIL_VERIFIED_REQUIRED is true or false")
    return c


def values(c: dict[str, str]) -> dict[str, str]:
    yaml_list = lambda words: "\n".join(f"    - {w}" for w in words.split())
    v = dict(c)
    v["ALLOWED_DOMAINS"] = yaml_list(c["OIDC_ALLOWED_DOMAINS"])
    groups = c.get("OIDC_ALLOWED_GROUPS", "")
    v["ALLOWED_GROUPS_BLOCK"] = "  allowed_groups:\n" + yaml_list(groups) if groups else ""
    v["ADMIN_JSON"] = ", ".join(json.dumps(w) for w in c["ADMIN_LOGINS"].split())
    # Certificates for Headplane's name by DNS-01 in the firm's Route 53 zone (the gateway's role answers); local-ca is for a test machine only.
    v["TLS_BLOCK"] = "\ttls {\n\t\tdns route53\n\t}" if c["TLS_MODE"] == "dns" else "\ttls internal"
    records = [{"name": c[n], "type": "A", "value": c["AISERVER_VPN_IP"]} for n in ("INTAKE_NAME", "CHAT_NAME")] if c.get("AISERVER_VPN_IP") else []
    if c.get("GATEWAY_VPN_IP"):
        records.append({"name": c["HEADPLANE_NAME"], "type": "A", "value": c["GATEWAY_VPN_IP"]})
    v["RECORDS"] = json.dumps(records, indent=2)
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
    for d in ("data", "secrets"):
        (out / d).mkdir(parents=True, exist_ok=True)
    t = HERE / "templates"
    for name in ("headscale-config.yaml", "policy.hujson", "headplane-config.yaml", "Caddyfile", "Caddyfile.vpn", "Dockerfile.caddy", "docker-compose.yml"):
        (out / name).write_text(re.sub(r"\n{3,}", "\n\n", render((t / name).read_text(), v)))
    (out / "data" / "extra-records.json").write_text(render((t / "extra-records.json").read_text(), v))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
