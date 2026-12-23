"""Account sign-in: password plus a one-time code, sessions held in memory, idle expiry."""
from __future__ import annotations

import io
import secrets
import time
from dataclasses import dataclass

import pyotp
import segno
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from . import roles
from .vault import Vault

MAX_FAILED = 5
LOCK_SECONDS = 15 * 60
MIN_PASSWORD = 12
_ph = PasswordHasher()
# A real hash to verify against when the user name is unknown, so a wrong user name takes as long as a wrong password.
_DUMMY = _ph.hash("not-a-real-password")


class AuthError(Exception):
    """The message is safe to show: it never says which of the user name, password or code was wrong."""


@dataclass
class Session:
    preparer_id: int
    username: str
    role: str
    csrf: str
    last_seen: float

    @property
    def is_admin(self) -> bool:
        return self.role == roles.ADMIN


def add_preparer(vault: Vault, username: str, password: str, role: str = roles.PREPARER) -> str:
    """Create an account with a role and return the one-time-code secret to enroll in an authenticator app."""
    username = username.strip()
    if role not in roles.ROLES:
        raise AuthError("that role does not exist")
    if not username or len(password) < MIN_PASSWORD:
        raise AuthError(f"a user name and a password of at least {MIN_PASSWORD} characters are required")
    if vault.one("SELECT 1 FROM preparers WHERE username=?", (username,)):
        raise AuthError("that user name is taken")
    secret = pyotp.random_base32()
    vault.x("INSERT INTO preparers(username,pw_hash,totp_secret,role,created) VALUES(?,?,?,?,?)",
            (username, _ph.hash(password), secret, role, time.time()))
    return secret


def new_totp_secret(vault: Vault, preparer_id: int) -> str:
    """Replaces a preparer's one-time-code key (a lost phone). The old key stops working at once; failed-attempt locks are cleared."""
    secret = pyotp.random_base32()
    vault.x("UPDATE preparers SET totp_secret=?, totp_confirmed=0, last_totp_step=0, failed=0, locked_until=0 WHERE id=?", (secret, preparer_id))
    return secret


def provisioning_uri(username: str, secret: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name="Tax Intake")


def qr_svg(uri: str) -> str:
    buf = io.BytesIO()
    segno.make(uri).save(buf, kind="svg", scale=5, xmldecl=False, svgns=True, nl=False)
    return buf.getvalue().decode()


class Sessions:
    def __init__(self, vault: Vault, idle_seconds: float, clock=time.monotonic):
        self.v, self.idle, self.clock = vault, idle_seconds, clock
        self._s: dict[str, Session] = {}

    def login(self, username: str, password: str, code: str) -> str:
        row = self.v.one("SELECT * FROM preparers WHERE username=?", (username.strip(),))
        now = time.time()
        if row is None:
            try:
                _ph.verify(_DUMMY, password)
            except VerifyMismatchError:
                pass
            raise AuthError("sign-in failed")
        if row["locked_until"] > now:
            raise AuthError("sign-in failed or the account is locked; try again later")
        ok = row["active"] and self._password_ok(row, password) and self._code_ok(row, code)
        if not ok:
            failed = row["failed"] + 1
            lock = now + LOCK_SECONDS if failed >= MAX_FAILED else 0
            self.v.x("UPDATE preparers SET failed=?, locked_until=? WHERE id=?", (0 if lock else failed, lock, row["id"]))
            self.v.audit(row["username"], "sign_in_failed")
            raise AuthError("sign-in failed or the account is locked; try again later")
        self.v.x("UPDATE preparers SET failed=0, totp_confirmed=1 WHERE id=?", (row["id"],))
        self.v.audit(row["username"], "sign_in")
        token = secrets.token_urlsafe(32)
        self._s[token] = Session(row["id"], row["username"], row["role"], secrets.token_urlsafe(24), self.clock())
        return token

    @staticmethod
    def _password_ok(row, password: str) -> bool:
        try:
            return _ph.verify(row["pw_hash"], password)
        except VerifyMismatchError:
            return False

    def _code_ok(self, row, code: str) -> bool:
        t = pyotp.TOTP(row["totp_secret"])
        code = (code or "").strip().replace(" ", "")
        for offset in (0, -1, 1):
            step = int(time.time() // 30) + offset
            if code == t.at(step * 30) and step > row["last_totp_step"]:
                self.v.x("UPDATE preparers SET last_totp_step=? WHERE id=?", (step, row["id"]))  # a code works once
                return True
        return False

    def get(self, token: str | None) -> Session | None:
        s = self._s.get(token or "")
        if s is None:
            return None
        if self.clock() - s.last_seen > self.idle:
            del self._s[token]
            return None
        s.last_seen = self.clock()
        return s

    def logout(self, token: str | None) -> None:
        self._s.pop(token or "", None)

    def drop_user(self, preparer_id: int) -> None:
        for token in [t for t, s in self._s.items() if s.preparer_id == preparer_id]:
            del self._s[token]

    def clear(self) -> None:
        self._s.clear()
