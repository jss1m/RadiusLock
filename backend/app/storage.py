from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS workloads (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, service_type TEXT NOT NULL,
  status TEXT NOT NULL, risk_score REAL NOT NULL, risk_level TEXT NOT NULL,
  contract_id TEXT, contraction_state TEXT NOT NULL,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS capabilities (
  id TEXT PRIMARY KEY, payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS workload_capabilities (
  workload_id TEXT NOT NULL, capability_id TEXT NOT NULL, effective INTEGER NOT NULL,
  grant_type TEXT NOT NULL DEFAULT 'PERMANENT', expires_at TEXT,
  PRIMARY KEY (workload_id, capability_id)
);
CREATE TABLE IF NOT EXISTS contracts (
  id TEXT PRIMARY KEY, workload_id TEXT NOT NULL, version INTEGER NOT NULL,
  verified TEXT NOT NULL, restricted TEXT NOT NULL, status TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
  event_type TEXT NOT NULL, workload_id TEXT, message TEXT NOT NULL, details TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS decisions (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
  workload_id TEXT NOT NULL, capability_id TEXT NOT NULL, decision TEXT NOT NULL,
  br_delta REAL NOT NULL, impact_score REAL NOT NULL, latency_ms REAL NOT NULL,
  blocked_before_acquisition INTEGER NOT NULL, reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pending_approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL,
  workload_id TEXT NOT NULL, capability_id TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING', context TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT, item TEXT NOT NULL, quantity INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'created', created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS service_metrics (
  id INTEGER PRIMARY KEY CHECK (id = 1), successful INTEGER NOT NULL DEFAULT 0,
  failed INTEGER NOT NULL DEFAULT 0, total_latency_ms REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS validation_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at TEXT NOT NULL, payload TEXT NOT NULL
);
"""


class Database:
    def __init__(self, path: str | Path = "radiuslock.db") -> None:
        self.path = str(path)
        self._lock = threading.RLock()
        self._closed = False
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA busy_timeout=5000")
        self._connection.execute("PRAGMA journal_mode=WAL")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        self._connection.execute("PRAGMA foreign_keys=ON")
        self.initialize()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._connection
                self._connection.commit()
            except Exception:
                self._connection.rollback()
                raise

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            conn.execute("INSERT OR IGNORE INTO service_metrics(id) VALUES (1)")

    def reset(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                DELETE FROM workloads;
                DELETE FROM capabilities;
                DELETE FROM workload_capabilities;
                DELETE FROM contracts;
                DELETE FROM audit;
                DELETE FROM decisions;
                DELETE FROM pending_approvals;
                DELETE FROM orders;
                DELETE FROM validation_runs;
                """
            )
            conn.execute("UPDATE service_metrics SET successful=0, failed=0, total_latency_ms=0 WHERE id=1")

    def execute(self, sql: str, parameters: tuple[Any, ...] = ()) -> int:
        with self.connect() as conn:
            cursor = conn.execute(sql, parameters)
            return cursor.lastrowid

    def one(self, sql: str, parameters: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(sql, parameters).fetchone()
            return dict(row) if row else None

    def all(self, sql: str, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, parameters).fetchall()]

    def audit(self, event_type: str, message: str, workload_id: str | None = None, **details: Any) -> None:
        now = datetime.now(timezone.utc).isoformat()
        self.execute(
            "INSERT INTO audit(created_at,event_type,workload_id,message,details) VALUES (?,?,?,?,?)",
            (now, event_type, workload_id, message, json.dumps(details)),
        )

    def record_service_request(self, success: bool, latency_ms: float) -> None:
        if success:
            sql = "UPDATE service_metrics SET successful=successful+1,total_latency_ms=total_latency_ms+? WHERE id=1"
        else:
            sql = "UPDATE service_metrics SET failed=failed+1,total_latency_ms=total_latency_ms+? WHERE id=1"
        self.execute(sql, (latency_ms,))
