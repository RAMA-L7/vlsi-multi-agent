"""
WEFT Mission Persistence — save/load missions and tasks to/from SQLite.

Uses the same ``WEFT_DB_PATH`` environment variable and connection
pattern as the existing dashboard database.
"""

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

# ── Schema (applied to the shared dashboard.db) ─────────────────────────

MISSION_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS missions (
    mission_id TEXT PRIMARY KEY,
    objective TEXT,
    status TEXT DEFAULT 'created',
    confidence REAL DEFAULT 0.0,
    summary TEXT,
    error_message TEXT,
    tasks_json TEXT DEFAULT '[]',
    evidence_json TEXT DEFAULT '{}',
    worker_count INTEGER DEFAULT 0,
    total_findings INTEGER DEFAULT 0,
    created_at TEXT,
    updated_at TEXT,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS mission_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mission_id TEXT NOT NULL REFERENCES missions(mission_id),
    event_type TEXT NOT NULL,
    event_data TEXT DEFAULT '{}',
    timestamp TEXT
);

CREATE INDEX IF NOT EXISTS idx_mission_events_id ON mission_events(mission_id, timestamp);
"""

# ── Connection ──────────────────────────────────────────────────────────


def _get_db_path() -> str:
    return os.environ.get(
        "WEFT_DB_PATH",
        os.path.join(os.path.dirname(__file__), "..", "data", "dashboard.db"),
    )


def get_connection() -> sqlite3.Connection:
    db_path = _get_db_path()
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_mission_schema() -> None:
    """Create the missions and mission_events tables if they don't exist."""
    conn = get_connection()
    try:
        for stmt in MISSION_SCHEMA_SQL.split(";"):
            s = stmt.strip()
            if s:
                conn.execute(s + ";")
        conn.commit()
    finally:
        conn.close()

# ── CRUD ────────────────────────────────────────────────────────────────


def save_mission(mission: dict) -> None:
    """Upsert a mission dict to the missions table."""
    conn = get_connection()
    try:
        tasks_json = json.dumps(mission.get("tasks", []))
        evidence_json = json.dumps(mission.get("evidence", {}))
        worker_ids = set(t["worker_id"] for t in mission.get("tasks", []))
        total_findings = mission.get("evidence", {}).get("total_findings", 0)

        conn.execute("""
            INSERT INTO missions
                (mission_id, objective, status, confidence, summary, error_message,
                 tasks_json, evidence_json, worker_count, total_findings,
                 created_at, updated_at, completed_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(mission_id) DO UPDATE SET
                status=excluded.status,
                confidence=excluded.confidence,
                summary=excluded.summary,
                error_message=excluded.error_message,
                tasks_json=excluded.tasks_json,
                evidence_json=excluded.evidence_json,
                worker_count=excluded.worker_count,
                total_findings=excluded.total_findings,
                updated_at=excluded.updated_at,
                completed_at=excluded.completed_at
        """, (
            mission["mission_id"],
            mission.get("objective"),
            mission["status"],
            mission.get("confidence", 0.0),
            mission.get("summary"),
            mission.get("error"),
            tasks_json,
            evidence_json,
            len(worker_ids),
            total_findings,
            mission.get("created_at"),
            mission.get("updated_at"),
            mission.get("completed_at"),
        ))
        conn.commit()
    finally:
        conn.close()


def load_mission(mission_id: str) -> Optional[dict]:
    """Load a mission dict from the database."""
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM missions WHERE mission_id = ?", (mission_id,)
        ).fetchone()
        if not row:
            return None
        return _row_to_mission(dict(row))
    finally:
        conn.close()


def list_missions(limit: int = 20, status: Optional[str] = None) -> list[dict]:
    """List recent missions ordered by created_at desc."""
    conn = get_connection()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM missions WHERE status = ? ORDER BY created_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM missions ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [_row_to_mission(dict(r)) for r in rows]
    finally:
        conn.close()


def delete_mission(mission_id: str) -> bool:
    """Delete a mission and its events.  Returns True if deleted."""
    conn = get_connection()
    try:
        conn.execute("DELETE FROM mission_events WHERE mission_id = ?", (mission_id,))
        cur = conn.execute("DELETE FROM missions WHERE mission_id = ?", (mission_id,))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()

# ── Events ──────────────────────────────────────────────────────────────


def save_event(event: dict) -> None:
    """Persist a single orchestration event."""
    conn = get_connection()
    try:
        conn.execute("""
            INSERT INTO mission_events (mission_id, event_type, event_data, timestamp)
            VALUES (?, ?, ?, ?)
        """, (
            event["mission_id"],
            event["event_type"],
            json.dumps(event.get("data", {})),
            event.get("timestamp"),
        ))
        conn.commit()
    finally:
        conn.close()


def list_events(mission_id: str) -> list[dict]:
    """Return all events for a mission ordered by timestamp."""
    conn = get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM mission_events WHERE mission_id = ? ORDER BY timestamp",
            (mission_id,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()

# ── Stats ───────────────────────────────────────────────────────────────


def get_mission_stats() -> dict:
    """Aggregate mission statistics."""
    conn = get_connection()
    try:
        total = conn.execute("SELECT COUNT(*) FROM missions").fetchone()[0]
        active = conn.execute(
            "SELECT COUNT(*) FROM missions WHERE status IN ('planning','in_progress')"
        ).fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM missions WHERE status='completed'"
        ).fetchone()[0]
        failed = conn.execute(
            "SELECT COUNT(*) FROM missions WHERE status='failed'"
        ).fetchone()[0]
        avg_confidence = conn.execute(
            "SELECT ROUND(AVG(confidence), 4) FROM missions WHERE status='completed'"
        ).fetchone()[0] or 0.0
        return {
            "total_missions": total,
            "active_missions": active,
            "completed_missions": completed,
            "failed_missions": failed,
            "avg_confidence": avg_confidence,
        }
    finally:
        conn.close()

# ── Helpers ─────────────────────────────────────────────────────────────


def _row_to_mission(row: dict) -> dict:
    """Convert a SQLite row to a mission dict."""
    mission = {
        "mission_id": row["mission_id"],
        "objective": row["objective"],
        "status": row["status"],
        "confidence": row["confidence"],
        "summary": row["summary"],
        "error": row["error_message"],
        "tasks": json.loads(row.get("tasks_json", "[]")),
        "evidence": json.loads(row.get("evidence_json", "{}")),
        "worker_count": row["worker_count"],
        "total_findings": row["total_findings"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "completed_at": row["completed_at"],
    }
    return mission
