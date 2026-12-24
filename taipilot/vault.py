"""The encrypted database (SQLCipher). The key comes from a passphrase typed at start and lives only in this process's memory."""
from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time
from contextlib import contextmanager

import sqlcipher3

from .config import Settings

SCHEMA = """
CREATE TABLE preparers(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL, totp_secret TEXT NOT NULL,
  totp_confirmed INTEGER NOT NULL DEFAULT 0, last_totp_step INTEGER NOT NULL DEFAULT 0, role TEXT NOT NULL DEFAULT 'preparer',
  active INTEGER NOT NULL DEFAULT 1, failed INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE assignments(preparer_id INTEGER NOT NULL REFERENCES preparers(id), client_id INTEGER NOT NULL REFERENCES clients(id),
  PRIMARY KEY(preparer_id, client_id));
CREATE TABLE clients(id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, expected TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL);
CREATE TABLE files(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), name TEXT NOT NULL, kind TEXT NOT NULL,
  sha256 TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', error TEXT, source TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE pages(id INTEGER PRIMARY KEY, file_id INTEGER NOT NULL REFERENCES files(id), idx INTEGER NOT NULL, mime TEXT NOT NULL,
  image BLOB NOT NULL, w INTEGER NOT NULL, h INTEGER NOT NULL, form_class TEXT, doc_id INTEGER);
CREATE TABLE docs(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL REFERENCES clients(id), file_id INTEGER NOT NULL REFERENCES files(id),
  form_type TEXT NOT NULL, status TEXT NOT NULL, error TEXT, page_ids TEXT NOT NULL, model TEXT, created REAL NOT NULL,
  approved_by TEXT, approved_at REAL);
CREATE TABLE fields(id INTEGER PRIMARY KEY, doc_id INTEGER NOT NULL REFERENCES docs(id), path TEXT NOT NULL, label TEXT NOT NULL,
  kind TEXT NOT NULL, ord INTEGER NOT NULL, value_read TEXT, value_alt TEXT, value_final TEXT, flags TEXT NOT NULL DEFAULT '[]',
  confirmed_sig TEXT, corrected INTEGER NOT NULL DEFAULT 0, approved INTEGER NOT NULL DEFAULT 0, bbox TEXT, page INTEGER, match TEXT, printed TEXT, UNIQUE(doc_id, path));
CREATE TABLE findings(id INTEGER PRIMARY KEY, client_id INTEGER NOT NULL, doc_id INTEGER, path TEXT, level TEXT NOT NULL, code TEXT NOT NULL, message TEXT NOT NULL);
CREATE TABLE audit(id INTEGER PRIMARY KEY, ts REAL NOT NULL, preparer TEXT NOT NULL, action TEXT NOT NULL, client_id INTEGER, doc_id INTEGER,
  path TEXT, old TEXT, new TEXT, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
"""


class Locked(Exception):
    pass


class WrongPassphrase(Exception):
    pass


def derive_key(passphrase: str, salt: bytes) -> bytes:
    return hashlib.scrypt(passphrase.encode(), salt=salt, n=2**15, r=8, p=1, dklen=32, maxmem=2**26)


class Vault:
    def __init__(self, settings: Settings):
        self.s = settings
        self._conn = None
        self._lock = threading.RLock()
        self.last_use = time.monotonic()

    @property
    def exists(self) -> bool:
        return self.s.db_path.exists() and self.s.kdf_path.exists()

    @property
    def unlocked(self) -> bool:
        return self._conn is not None

    def _open(self, key: bytes):
        conn = sqlcipher3.connect(str(self.s.db_path), check_same_thread=False, isolation_level=None)
        conn.row_factory = sqlcipher3.Row
        conn.execute(f"PRAGMA key = \"x'{key.hex()}'\"")
        try:
            conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        except sqlcipher3.DatabaseError:
            conn.close()
            raise WrongPassphrase("that passphrase does not open this database") from None
        self._migrate(conn)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @staticmethod
    def _migrate(conn) -> None:
        """A database made before roles existed has is_admin and no role or assignments; its administrators keep administering and its other
        accounts become preparers with no clients until an administrator assigns some."""
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(preparers)")}
        if not cols:
            return  # a new database: create() writes the current schema
        have = {r["name"] for r in conn.execute("PRAGMA table_info(fields)")}
        for col, typ in (("page", "INTEGER"), ("match", "TEXT"), ("printed", "TEXT")):  # a database made before outlines came from the printed text
            if col not in have:
                conn.execute(f"ALTER TABLE fields ADD COLUMN {col} {typ}")
        if "role" not in cols:
            conn.execute("ALTER TABLE preparers ADD COLUMN role TEXT NOT NULL DEFAULT 'preparer'")
            conn.execute("UPDATE preparers SET role='admin' WHERE is_admin=1")
        conn.execute("CREATE TABLE IF NOT EXISTS assignments(preparer_id INTEGER NOT NULL REFERENCES preparers(id), "
                     "client_id INTEGER NOT NULL REFERENCES clients(id), PRIMARY KEY(preparer_id, client_id))")

    def create(self, passphrase: str) -> None:
        if self.exists:
            raise FileExistsError("a database already exists")
        self.s.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        salt = secrets.token_bytes(16)
        self.s.kdf_path.write_text(json.dumps({"kdf": "scrypt", "n": 2**15, "r": 8, "p": 1, "salt": salt.hex()}))
        conn = self._open(derive_key(passphrase, salt))
        conn.executescript(SCHEMA)
        for p in (self.s.db_path, self.s.kdf_path):
            os.chmod(p, 0o600)
        with self._lock:
            self._conn = conn

    def unlock(self, passphrase: str) -> None:
        salt = bytes.fromhex(json.loads(self.s.kdf_path.read_text())["salt"])
        conn = self._open(derive_key(passphrase, salt))
        self._migrate(conn)
        with self._lock:
            if self._conn:
                self._conn.close()
            self._conn = conn
            self.last_use = time.monotonic()

    def lock(self) -> None:
        with self._lock:
            if self._conn:
                self._conn.close()
            self._conn = None

    def _c(self, touch=True):
        if self._conn is None:
            raise Locked("the database is locked")
        if touch:
            self.last_use = time.monotonic()
        return self._conn

    def q(self, sql: str, args=()):
        with self._lock:
            return self._c().execute(sql, args).fetchall()

    def one(self, sql: str, args=(), touch=True):
        """touch=False is for the background queue's idle polling, which must not keep the database unlocked forever."""
        with self._lock:
            return self._c(touch).execute(sql, args).fetchone()

    def x(self, sql: str, args=()) -> int:
        with self._lock:
            return self._c().execute(sql, args).lastrowid

    @contextmanager
    def tx(self):
        with self._lock:
            c = self._c()
            c.execute("BEGIN IMMEDIATE")
            try:
                yield c
            except BaseException:
                c.execute("ROLLBACK")
                raise
            c.execute("COMMIT")

    def audit(self, preparer: str, action: str, client_id=None, doc_id=None, path=None, old=None, new=None, conn=None) -> None:
        """Append to a hash chain, so a removed or edited entry shows when the chain is verified."""
        with self._lock:
            c = conn or self._c()
            prev = c.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
            prev_hash = prev["hash"] if prev else "0" * 64
            ts = time.time()
            body = json.dumps([ts, preparer, action, client_id, doc_id, path, old, new, prev_hash])
            c.execute("INSERT INTO audit(ts,preparer,action,client_id,doc_id,path,old,new,prev_hash,hash) VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (ts, preparer, action, client_id, doc_id, path, old, new, prev_hash, hashlib.sha256(body.encode()).hexdigest()))

    def audit_intact(self) -> bool:
        prev = "0" * 64
        for r in self.q("SELECT * FROM audit ORDER BY id"):
            body = json.dumps([r["ts"], r["preparer"], r["action"], r["client_id"], r["doc_id"], r["path"], r["old"], r["new"], r["prev_hash"]])
            if r["prev_hash"] != prev or r["hash"] != hashlib.sha256(body.encode()).hexdigest():
                return False
            prev = r["hash"]
        return True
