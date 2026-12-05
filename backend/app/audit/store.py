"""SQLite persistence for traces and learning state. Swap for Postgres by replacing this module."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

from app.schemas import DecisionTrace


class Store:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS traces (
                trace_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, created_at TEXT NOT NULL,
                final_decision TEXT NOT NULL, revealed INTEGER NOT NULL DEFAULT 0, body TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS ix_traces_case ON traces(case_id, created_at);
            CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)

    def save_trace(self, t: DecisionTrace) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO traces VALUES (?,?,?,?,?,?)",
                (t.trace_id, t.case_id, t.created_at, t.final_decision, int(t.outcome is not None),
                 t.model_dump_json()))
            self._conn.commit()

    def _rows(self, sql: str, args=()) -> list[DecisionTrace]:
        with self._lock:
            rows = self._conn.execute(sql, args).fetchall()
        return [DecisionTrace.model_validate_json(r[0]) for r in rows]

    def get_trace(self, trace_id: str) -> DecisionTrace | None:
        r = self._rows("SELECT body FROM traces WHERE trace_id=?", (trace_id,))
        return r[0] if r else None

    def traces_for_case(self, case_id: str) -> list[DecisionTrace]:
        return self._rows("SELECT body FROM traces WHERE case_id=? ORDER BY created_at", (case_id,))

    def unrevealed(self) -> list[DecisionTrace]:
        return self._rows("SELECT body FROM traces WHERE revealed=0 ORDER BY created_at")

    def latest_per_case(self) -> dict[str, DecisionTrace]:
        out: dict[str, DecisionTrace] = {}
        for t in self._rows("SELECT body FROM traces ORDER BY created_at"):
            out[t.case_id] = t
        return out

    def get(self, key: str, default=None):
        with self._lock:
            r = self._conn.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
        return json.loads(r[0]) if r else default

    def put(self, key: str, value) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO kv VALUES (?,?)", (key, json.dumps(value)))
            self._conn.commit()

    def wipe(self) -> None:
        with self._lock:
            self._conn.executescript("DELETE FROM traces; DELETE FROM kv;")
            self._conn.commit()
