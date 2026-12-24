"""Settings kept in a plain JSON file next to the encrypted database. Nothing in it is secret: the database key is never written to disk."""
from __future__ import annotations

import ipaddress
import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from urllib.parse import urlparse

# 2026 social security wage base, from the plan: box 4 is 6.2% of box 3 up to this amount.
SS_WAGE_BASE = "184500.00"
FORMS = ("w2", "w2_sheet", "1099int", "1099div", "1099nec", "1099r", "1098", "ssa1099", "statement")


def default_home() -> Path:
    return Path(os.environ.get("TAI_HOME") or Path.home() / "Library" / "Application Support" / "TaxIntake")


class ConfigError(ValueError):
    pass


def check_loopback_url(url: str) -> str:
    host = urlparse(url).hostname or ""
    try:
        ok = ipaddress.ip_address(host).is_loopback
    except ValueError:
        ok = host == "localhost"
    if not ok:
        raise ConfigError(f"the model server must be on this computer (127.0.0.1), not {host!r}: client documents never leave it")
    return url


def check_office_address(addr: str | None) -> str | None:
    """One private LAN address of the preparer's own computer. Never a range, never a public address."""
    if not addr:
        return None
    try:
        ip = ipaddress.ip_address(addr.strip())
    except ValueError:
        raise ConfigError(f"{addr!r} is not one IP address; list one address, not a range") from None
    if not ip.is_private or ip.is_loopback or ip.is_unspecified:
        raise ConfigError(f"{addr} is not a private office address (10.x, 172.16-31.x, 192.168.x)")
    return str(ip)


NETWORK_MODES = ("office", "server")
DISK_CHECKS = ("filevault", "aws-ebs", "luks")
# Headscale hands out these ranges; a client outside them is not on the firm's VPN.
VPN_RANGES = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))
HOST_NAME = re.compile(r"(?=.{1,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)*")
LOGIN_NAME = re.compile(r"[^\s@,;]+(@[^\s@,;]+)?")


def in_vpn(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return any(ip in net for net in VPN_RANGES)


def check_names(names: list[str] | None) -> list[str]:
    out = []
    for n in names or []:
        n = n.strip().lower().rstrip(".")
        if n and not HOST_NAME.fullmatch(n):
            raise ConfigError(f"{n!r} is not a server name such as intake.firm.example")
        if n and n not in out:
            out.append(n)
    return out


def check_logins(logins: list[str] | None) -> list[str]:
    out = []
    for n in logins or []:
        n = n.strip().lower()
        if n and not LOGIN_NAME.fullmatch(n):
            raise ConfigError(f"{n!r} is not a VPN login such as amara@firm.example")
        if n and n not in out:
            out.append(n)
    return out


def split_lines(text: str) -> list[str]:
    return [p for p in re.split(r"[\s,;]+", text or "") if p]


class FolderHasFiles(ConfigError):
    def __init__(self, n: int):
        self.n = n
        super().__init__(f"that folder already holds {n} file(s). Every PDF or image in it would be read and then deleted, and any other file "
                         "moved to a _failed folder. Tick the box to continue, or choose an empty folder")


def watch_dir_files(path: Path) -> int:
    """Files the worker would take from this folder: everything below it except hidden files and the _failed folder."""
    if not path.is_dir():
        return 0
    return sum(1 for p in path.rglob("*") if p.is_file() and not p.name.startswith(".") and "_failed" not in p.parts)


def check_watch_dir(path: Path, home: Path, confirmed_files: bool = False) -> Path:
    """The worker deletes each file it stores and moves every other file into _failed, so the folder must be one the app may empty:
    never the data folder or a folder holding it, and a folder that already holds files only when the administrator confirmed them."""
    if not path.is_absolute():
        raise ConfigError("the watched folder must be a full path such as /Users/office/Inbox")
    path, home = path.resolve(), home.resolve()
    if path == home or path in home.parents:
        raise ConfigError("the watched folder cannot be the data folder or a folder that holds it: the app deletes the files it reads there")
    if home in path.parents and path != home / "inbox" and (home / "inbox") not in path.parents:
        raise ConfigError("the watched folder cannot be inside the data folder except its own inbox folder")
    n = watch_dir_files(path)
    if n and not confirmed_files:
        raise FolderHasFiles(n)
    return path


@dataclass
class Settings:
    home: Path
    model: str = "qwen3.8:27b"
    ollama_host: str = "http://127.0.0.1:11434"
    port: int = 8765
    office_address: str | None = None
    watch_dir: Path | None = None
    session_idle_minutes: float = 10
    key_idle_minutes: float = 60
    scales: tuple = (2000, 1400)
    locate: bool = True
    text_reader: str = "auto"  # auto, vision, rapidocr or tesseract; see ocr.reader_for
    require_filevault: bool = True  # the disk check is required; its kind is disk_check
    network_mode: str = "office"
    server_names: list = field(default_factory=list)
    admin_logins: list = field(default_factory=list)
    staff_port: int = 8444
    admin_port: int = 8445
    disk_check: str = "filevault"
    kms_key_arn: str | None = None
    classify_side: int = 1024
    extras: dict = field(default_factory=dict)

    @property
    def db_path(self) -> Path:
        return self.home / "intake.db"

    @property
    def kdf_path(self) -> Path:
        return self.home / "kdf.json"

    @property
    def config_path(self) -> Path:
        return self.home / "config.json"

    @property
    def reports_dir(self) -> Path:
        return self.home / "reports"

    def validate(self) -> "Settings":
        check_loopback_url(self.ollama_host)
        self.office_address = check_office_address(self.office_address)
        if self.text_reader not in ("auto", "vision", "rapidocr", "tesseract"):
            raise ConfigError(f"the text reader is auto, vision, rapidocr or tesseract, not {self.text_reader!r}")
        if self.network_mode not in NETWORK_MODES:
            raise ConfigError(f"the network mode is one of {', '.join(NETWORK_MODES)}")
        if self.disk_check not in DISK_CHECKS:
            raise ConfigError(f"the disk check is one of {', '.join(DISK_CHECKS)}")
        if self.network_mode == "server":
            self.server_names = check_names(self.server_names)
            self.admin_logins = check_logins(self.admin_logins)
            if not self.server_names:
                raise ConfigError("server mode needs at least one server name, the name staff type in the browser")
            if not self.admin_logins:
                raise ConfigError("server mode needs at least one administrator VPN login")
            if self.office_address:
                raise ConfigError("server mode is reached over the VPN; it has no office address")
            for p in (self.staff_port, self.admin_port):
                if not isinstance(p, int) or not 1024 <= p <= 65535:
                    raise ConfigError("the staff and admin ports are numbers from 1024 to 65535")
            if self.staff_port == self.admin_port:
                raise ConfigError("the staff port and the admin port must differ")
            if self.disk_check == "aws-ebs" and not self.kms_key_arn:
                raise ConfigError("the aws-ebs disk check needs the firm's KMS key")
        if len(self.scales) != 2 or self.scales[0] == self.scales[1]:
            raise ConfigError("reads need two different image scales")
        return self

    def save(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        d = asdict(self)
        d["home"] = str(self.home)
        d["watch_dir"] = str(self.watch_dir) if self.watch_dir else None
        self.config_path.write_text(json.dumps(d, indent=2))


def load(home: Path | None = None) -> Settings:
    home = Path(home) if home else default_home()
    s = Settings(home=home)
    p = home / "config.json"
    if p.exists():
        d = json.loads(p.read_text())
        for k, v in d.items():
            if k == "home" or not hasattr(s, k):
                continue
            setattr(s, k, Path(v) if k == "watch_dir" and v else (tuple(v) if k == "scales" else v))
    if s.watch_dir is None:
        s.watch_dir = home / "inbox"
    return s.validate()
