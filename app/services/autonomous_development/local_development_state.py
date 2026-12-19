from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4


class LocalDevelopmentStateStore:
    """Cross-process state and append-only event journal for the local worker."""

    FIELDS = {
        "run_id", "status", "mode", "program_id", "pid", "started_at",
        "deadline_at", "deadline_epoch", "heartbeat_at", "current_task_id",
        "last_error", "stop_reason", "updated_at", "branch_name",
        "worktree_path", "base_commit", "last_checkpoint", "last_task_id",
    }

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = FULL")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS worker_state (
                    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
                    run_id TEXT,
                    status TEXT NOT NULL,
                    mode TEXT,
                    program_id TEXT,
                    pid INTEGER,
                    started_at TEXT,
                    deadline_at TEXT,
                    deadline_epoch REAL,
                    heartbeat_at TEXT,
                    current_task_id TEXT,
                    last_error TEXT,
                    stop_reason TEXT,
                    branch_name TEXT,
                    worktree_path TEXT,
                    base_commit TEXT,
                    last_checkpoint TEXT,
                    last_task_id TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS worker_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT,
                    created_at TEXT NOT NULL,
                    level TEXT NOT NULL,
                    event TEXT NOT NULL,
                    message TEXT NOT NULL,
                    details_json TEXT NOT NULL
                )
                """
            )
            existing_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(worker_state)").fetchall()
            }
            for column in ("branch_name", "worktree_path", "base_commit", "last_checkpoint", "last_task_id"):
                if column not in existing_columns:
                    connection.execute(f"ALTER TABLE worker_state ADD COLUMN {column} TEXT")
            connection.execute(
                "INSERT OR IGNORE INTO worker_state(singleton, status, updated_at) VALUES (1, 'idle', ?)",
                (self._now(),),
            )

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).isoformat()

    def snapshot(self) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM worker_state WHERE singleton = 1"
            ).fetchone()
        return dict(row) if row else {"status": "idle"}

    def begin_run(
        self,
        *,
        run_id: str | None,
        mode: str,
        program_id: str,
        duration_seconds: int,
        branch_name: str | None = None,
        worktree_path: str | None = None,
        base_commit: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC)
        deadline = now.timestamp() + duration_seconds
        run_id = run_id or str(uuid4())
        values = {
            "run_id": run_id,
            "status": "starting",
            "mode": mode,
            "program_id": program_id,
            "pid": None,
            "started_at": now.isoformat(),
            "deadline_at": datetime.fromtimestamp(deadline, UTC).isoformat(),
            "deadline_epoch": deadline,
            "heartbeat_at": now.isoformat(),
            "current_task_id": None,
            "last_error": None,
            "stop_reason": None,
            "branch_name": branch_name,
            "worktree_path": worktree_path,
            "base_commit": base_commit,
            "last_checkpoint": base_commit,
            "last_task_id": None,
            "updated_at": now.isoformat(),
        }
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute(
                "SELECT status FROM worker_state WHERE singleton=1"
            ).fetchone()
            if existing and existing["status"] in {
                "starting", "running", "pause_requested", "paused",
                "resuming", "stop_requested",
            }:
                raise RuntimeError("local_worker_already_active")
            connection.execute(
                """
                UPDATE worker_state SET
                    run_id=:run_id, status=:status, mode=:mode, program_id=:program_id,
                    pid=:pid, started_at=:started_at, deadline_at=:deadline_at,
                    deadline_epoch=:deadline_epoch, heartbeat_at=:heartbeat_at,
                    current_task_id=:current_task_id, last_error=:last_error,
                    stop_reason=:stop_reason, branch_name=:branch_name,
                    worktree_path=:worktree_path, base_commit=:base_commit,
                    last_checkpoint=:last_checkpoint, last_task_id=:last_task_id,
                    updated_at=:updated_at
                WHERE singleton=1
                """,
                values,
            )
            self._insert_event(
                connection, run_id, "info", "worker_start_requested",
                "Local autonomous development was explicitly started.",
                {"mode": mode, "program_id": program_id, "deadline_at": values["deadline_at"]},
            )
        return values

    def update(self, **changes: Any) -> dict[str, Any]:
        unknown = set(changes) - self.FIELDS
        if unknown:
            raise ValueError(f"Unsupported worker state fields: {sorted(unknown)}")
        if not changes:
            return self.snapshot()
        changes["updated_at"] = self._now()
        assignments = ", ".join(f"{name}=:{name}" for name in changes)
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(
                f"UPDATE worker_state SET {assignments} WHERE singleton=1",
                changes,
            )
            row = connection.execute(
                "SELECT * FROM worker_state WHERE singleton=1"
            ).fetchone()
        return dict(row) if row else {"status": "idle"}

    def append_event(
        self,
        level: str,
        event: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        snapshot = self.snapshot()
        with self._connect() as connection:
            self._insert_event(
                connection,
                snapshot.get("run_id"),
                level,
                event,
                message,
                details or {},
            )
            connection.execute(
                """
                DELETE FROM worker_events
                WHERE event_id NOT IN (
                    SELECT event_id FROM worker_events
                    ORDER BY event_id DESC LIMIT 2000
                )
                """
            )

    @staticmethod
    def _insert_event(
        connection: sqlite3.Connection,
        run_id: str | None,
        level: str,
        event: str,
        message: str,
        details: dict[str, Any],
    ) -> None:
        connection.execute(
            """
            INSERT INTO worker_events(run_id, created_at, level, event, message, details_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                LocalDevelopmentStateStore._now(),
                level[:20],
                event[:80],
                message[:1000],
                json.dumps(details, ensure_ascii=False, default=str)[:12000],
            ),
        )

    def recent_events(self, limit: int = 50) -> list[dict[str, Any]]:
        bounded = max(1, min(int(limit), 200))
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM worker_events ORDER BY event_id DESC LIMIT ?",
                (bounded,),
            ).fetchall()
        events = []
        for row in reversed(rows):
            item = dict(row)
            try:
                item["details"] = json.loads(item.pop("details_json"))
            except (TypeError, ValueError):
                item["details"] = {}
            events.append(item)
        return events
