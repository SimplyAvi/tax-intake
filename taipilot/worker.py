"""Background work: the watched folder and the file queue. One file at a time, because the model uses the whole machine."""
from __future__ import annotations

import logging
import shutil
import threading
import time
from pathlib import Path

from . import imaging, pipeline
from .config import Settings
from .vault import Locked, Vault

log = logging.getLogger("taipilot.worker")


class Worker:
    def __init__(self, vault: Vault, settings: Settings, poll_seconds: float = 3.0, settle_seconds: float = 3.0):
        self.v, self.s, self.poll, self.settle = vault, settings, poll_seconds, settle_seconds
        self._sizes: dict[Path, tuple[int, float]] = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.last_error: str | None = None

    def scan_inbox(self) -> int:
        """Ingest files in the watched folder that stopped growing. A subfolder name is the client; loose files go to 'Unassigned'.
        The original is deleted only after its pages are stored, so the client's document does not stay in plain form on disk."""
        root = self.s.watch_dir
        if not root or not root.is_dir():
            return 0
        done = 0
        for p in sorted(root.rglob("*")):
            try:
                if not p.is_file() or p.name.startswith(".") or "_failed" in p.parts:
                    continue
                st = p.stat()
            except OSError:
                continue
            seen = self._sizes.get(p)
            self._sizes[p] = (st.st_size, st.st_mtime)
            if seen != (st.st_size, st.st_mtime) or time.time() - st.st_mtime < self.settle:
                continue
            rel = p.relative_to(root)
            client = rel.parts[0] if len(rel.parts) > 1 else "Unassigned"
            try:
                pipeline.ingest(self.v, pipeline.client_id_for(self.v, client), p.name, p.read_bytes(), "watched folder", "watched folder")
                p.unlink()
                done += 1
            except imaging.IntakeError as e:
                bad = root / "_failed" / rel
                bad.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(p, bad)
                (bad.parent / (bad.name + ".txt")).write_text(str(e))
            except OSError as e:  # moved or deleted between listing and reading; the next scan sees what is left
                self.last_error = f"{p.name}: {e}"
                log.warning("watched file %s skipped: %s", p, e)
                continue
            self._sizes.pop(p, None)
        return done

    def run_queue_once(self) -> bool:
        row = self.v.one("SELECT id FROM files WHERE status='queued' ORDER BY id LIMIT 1", touch=False)
        if row is None:
            return False
        try:
            pipeline.process_file(self.v, self.s, row["id"])
            self.last_error = None
        except Exception as e:
            self.last_error = str(e)
            log.warning("file %s failed: %s", row["id"], e)
        return True

    def tick(self) -> bool:
        try:
            self.scan_inbox()
            return self.run_queue_once()
        except Locked:
            return False
        except Exception as e:  # one bad pass must not end the thread: every later upload would sit queued with no message
            self.last_error = str(e)
            log.exception("worker pass failed")
            return False

    def _loop(self):
        while not self._stop.is_set():
            if not self.tick():
                self._stop.wait(self.poll)

    def start(self):
        self._thread = threading.Thread(target=self._loop, daemon=True, name="taipilot-worker")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
