"""python -m taipilot serve | report | settings"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

from . import config, ollama, report
from .vault import Vault, WrongPassphrase


def bind_host(s: config.Settings) -> str:
    """One office address means listening on the network interface; the page itself still refuses every other client address."""
    return "0.0.0.0" if s.office_address else "127.0.0.1"


def serve(s: config.Settings) -> None:
    import uvicorn

    from .web import create_app, filevault_on
    if s.require_filevault and not filevault_on():
        sys.exit("FileVault is off. Turn it on in System Settings, Privacy & Security, FileVault, then start again.")
    s.watch_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not ollama.alive(s.ollama_host):
        print(f"Warning: no model server answers at {s.ollama_host}; start Ollama before reading documents.", file=sys.stderr)
    uvicorn.run(create_app(s), host=bind_host(s), port=s.port, log_level="warning", server_header=False, access_log=False)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="taipilot")
    ap.add_argument("--home", type=Path, help="data folder (default: ~/Library/Application Support/TaxIntake)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="start the local web page")
    sub.add_parser("report", help="write the weekly counts report (asks for the database passphrase)")
    st = sub.add_parser("settings", help="show or change settings")
    st.add_argument("--office-address"); st.add_argument("--clear-office-address", action="store_true")
    st.add_argument("--watch-dir", type=Path); st.add_argument("--model"); st.add_argument("--port", type=int)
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
        for k in ("watch_dir", "model", "port"):
            if getattr(a, k) is not None:
                setattr(s, k, getattr(a, k))
        s.validate().save()
        print(f"model {s.model}\nmodel server {s.ollama_host}\nport {s.port}\noffice address {s.office_address or 'none (this computer only)'}\nwatched folder {s.watch_dir}")


if __name__ == "__main__":
    main()
