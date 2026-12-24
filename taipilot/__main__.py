"""python -m taipilot serve | report | settings"""
from __future__ import annotations

import argparse
import getpass
import socket
import sys
from pathlib import Path

from . import config, ollama, report
from .vault import Vault, WrongPassphrase


def lan_address_toward(office_address: str) -> str | None:
    """The address of this Mac's own network interface that reaches the office address (a UDP connect sends nothing)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect((office_address, 9))
            return s.getsockname()[0]
    except OSError:
        return None


def listen_addresses(s: config.Settings, resolve=lan_address_toward) -> list[str]:
    """This Mac, plus the one network interface that faces the office address when one is set. Never every interface."""
    if not s.office_address:
        return ["127.0.0.1"]
    lan = resolve(s.office_address)
    if lan is None or lan.startswith("127."):
        print(f"Warning: this Mac has no network route to {s.office_address}; serving this Mac only.", file=sys.stderr)
        return ["127.0.0.1"]
    return ["127.0.0.1", lan]


def listen_sockets_for(s: config.Settings, resolve=lan_address_toward) -> list[tuple[str, int]]:
    """Server mode listens on 127.0.0.1 only, one port for staff and one for administrators; the proxy in front is the only thing that reaches them."""
    if s.network_mode == "server":
        return [("127.0.0.1", s.staff_port), ("127.0.0.1", s.admin_port)]
    return [(addr, s.port) for addr in listen_addresses(s, resolve)]


def serve(s: config.Settings) -> None:
    import uvicorn

    from .web import create_app, filevault_on
    if s.network_mode == "office" and s.require_filevault and not filevault_on():
        sys.exit("FileVault is off. Turn it on in System Settings, Privacy & Security, FileVault, then start again.")
    s.watch_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not ollama.alive(s.ollama_host):
        print(f"Warning: no model server answers at {s.ollama_host}; start Ollama before reading documents.", file=sys.stderr)
    socks = []
    for addr, port in listen_sockets_for(s):
        sk = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sk.bind((addr, port))
        socks.append(sk)
    # In server mode the guard alone decides the caller from X-Forwarded-For; uvicorn's own forwarded-header handling would rewrite it first.
    cfg = uvicorn.Config(create_app(s), log_level="warning", server_header=False, access_log=False, proxy_headers=s.network_mode != "server")
    uvicorn.Server(cfg).run(sockets=socks)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="taipilot")
    ap.add_argument("--home", type=Path, help="data folder (default: ~/Library/Application Support/TaxIntake)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="start the local web page")
    sub.add_parser("report", help="write the weekly counts report (asks for the database passphrase)")
    st = sub.add_parser("settings", help="show or change settings")
    st.add_argument("--office-address"); st.add_argument("--clear-office-address", action="store_true")
    st.add_argument("--watch-dir", type=Path); st.add_argument("--confirm-existing-files", action="store_true", help="the watched folder already holds files; read and then delete them")
    st.add_argument("--model"); st.add_argument("--port", type=int)
    st.add_argument("--network-mode", choices=config.NETWORK_MODES, help="office (a Mac and one office address) or server (a Linux server reached over the VPN)")
    st.add_argument("--server-name", action="append", help="a name staff type in the browser; repeat for more (server mode)")
    st.add_argument("--admin-login", action="append", help="a VPN login allowed on the admin port; repeat for more (server mode)")
    st.add_argument("--staff-port", type=int); st.add_argument("--admin-port", type=int)
    st.add_argument("--disk-check", choices=config.DISK_CHECKS); st.add_argument("--kms-key", help="the firm's KMS key ARN, for the aws-ebs disk check")
    a = ap.parse_args(argv)
    s = config.load(a.home)
    if a.cmd == "serve":
        serve(s)
    elif a.cmd == "report":
        v = Vault(s)
        try:
            v.unlock(getpass.getpass("Database passphrase: "))
        except WrongPassphrase:
            sys.exit("That passphrase did not open the database.")
        path, _ = report.write(v, s.reports_dir)
        print(path.read_text())
        print(f"Saved to {path}")
    else:
        if a.clear_office_address:
            s.office_address = None
        if a.office_address:
            s.office_address = config.check_office_address(a.office_address)
        if a.watch_dir is not None:
            try:
                a.watch_dir = config.check_watch_dir(a.watch_dir, s.home, a.confirm_existing_files)
            except config.ConfigError as e:
                sys.exit(str(e))
        for k in ("watch_dir", "model", "port", "network_mode", "staff_port", "admin_port", "disk_check"):
            if getattr(a, k) is not None:
                setattr(s, k, getattr(a, k))
        if a.server_name is not None:
            s.server_names = a.server_name
        if a.admin_login is not None:
            s.admin_logins = a.admin_login
        if a.kms_key is not None:
            s.kms_key_arn = a.kms_key
        try:
            s.validate().save()
        except config.ConfigError as e:
            sys.exit(str(e))
        if s.network_mode == "server":
            print(f"server mode\nnames {', '.join(s.server_names)}\nadministrators {', '.join(s.admin_logins)}\nports staff {s.staff_port}, admin {s.admin_port}\n"
                  f"disk check {s.disk_check}\nmodel {s.model}\nwatched folder {s.watch_dir}")
            return
        print(f"model {s.model}\nmodel server {s.ollama_host}\nport {s.port}\noffice address {s.office_address or 'none (this computer only)'}\nwatched folder {s.watch_dir}")


if __name__ == "__main__":
    main()
