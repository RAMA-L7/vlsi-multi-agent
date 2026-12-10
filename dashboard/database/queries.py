"""Database queries for WEFT Dashboard. All read/write operations."""

import json, os, time
from datetime import datetime
from typing import Optional
from schema import get_connection, init_database, seed_initial_agents


def get_db():
    db_path = os.environ.get("WEFT_DB_PATH", None)
    conn = get_connection(db_path)
    # Schema and seeding are handled by server.py on startup —
    # skip here to avoid re-seeding on every API request.
    return conn


def get_all_agents():
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT a.*, m.total_runs, m.success_rate, m.avg_runtime_ms,
                   COALESCE(m.total_findings, 0) as total_findings, m.last_run_at
            FROM agents a LEFT JOIN metrics m ON a.id = m.agent_id
            ORDER BY CASE a.status WHEN 'active' THEN 1 WHEN 'development' THEN 2 ELSE 3 END, a.name
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_agent(agent_id: str):
    conn = get_db()
    try:
        row = conn.execute("""
            SELECT a.*, m.total_runs, m.success_rate, m.avg_runtime_ms,
                   COALESCE(m.total_findings, 0) as total_findings, m.last_run_at
            FROM agents a LEFT JOIN metrics m ON a.id = m.agent_id WHERE a.id = ?
        """, (agent_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_runs(agent_id: Optional[str] = None, limit: int = 50):
    conn = get_db()
    try:
        if agent_id:
            rows = conn.execute("""
                SELECT r.*, a.name as agent_name FROM runs r
                JOIN agents a ON r.agent_id = a.id
                WHERE r.agent_id = ? ORDER BY r.created_at DESC LIMIT ?
            """, (agent_id, limit)).fetchall()
        else:
            rows = conn.execute("""
                SELECT r.*, a.name as agent_name FROM runs r
                JOIN agents a ON r.agent_id = a.id
                ORDER BY r.created_at DESC LIMIT ?
            """, (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_run(run_id: int):
    conn = get_db()
    try:
        row = conn.execute("""
            SELECT r.*, a.name as agent_name FROM runs r
            JOIN agents a ON r.agent_id = a.id WHERE r.id = ?
        """, (run_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_run_stats(agent_id: str):
    conn = get_db()
    try:
        stats = conn.execute("""
            SELECT COUNT(*) as total_runs,
                SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) as successful_runs,
                SUM(CASE WHEN status = 'insufficient_evidence' THEN 1 ELSE 0 END) as abstained_runs,
                SUM(CASE WHEN status = 'error' THEN 1 ELSE 0 END) as error_runs,
                ROUND(AVG(CASE WHEN runtime_ms IS NOT NULL THEN runtime_ms ELSE NULL END), 1) as avg_runtime_ms,
                ROUND(AVG(confidence), 2) as avg_confidence,
                SUM(CASE WHEN verdict = 'regression_detected' THEN 1 ELSE 0 END) as regression_found,
                MAX(created_at) as last_run_at,
                (SELECT COUNT(*) FROM findings f JOIN runs r2 ON f.run_id = r2.id WHERE r2.agent_id = ?) as total_findings
            FROM runs WHERE agent_id = ?
        """, (agent_id, agent_id)).fetchone()
        return dict(stats) if stats else {}
    finally:
        conn.close()


def get_findings(run_id: Optional[int] = None, agent_id: Optional[str] = None,
                 severity: Optional[str] = None, limit: int = 100):
    conn = get_db()
    try:
        conditions, params = [], []
        if run_id:
            conditions.append("f.run_id = ?"); params.append(run_id)
        if agent_id:
            conditions.append("r.agent_id = ?"); params.append(agent_id)
        if severity:
            conditions.append("f.severity = ?"); params.append(severity)
        where = " AND ".join(conditions) if conditions else "1=1"
        rows = conn.execute(f"""
            SELECT f.*, r.agent_id, a.name as agent_name FROM findings f
            JOIN runs r ON f.run_id = r.id JOIN agents a ON r.agent_id = a.id
            WHERE {where}
            ORDER BY CASE f.severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END,
                     f.created_at DESC LIMIT ?
        """, params + [limit]).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_unique_findings(agent_id: Optional[str] = None, limit: int = 100):
    """Return only the latest finding per finding_id (deduplicated)."""
    conn = get_db()
    try:
        conditions, params = [], []
        if agent_id:
            conditions.append("r.agent_id = ?"); params.append(agent_id)
        where = " AND ".join(conditions) if conditions else "1=1"
        rows = conn.execute(f"""
            SELECT f.*, r.agent_id, a.name as agent_name
            FROM findings f
            JOIN runs r ON f.run_id = r.id
            JOIN agents a ON r.agent_id = a.id
            WHERE {where}
            AND f.id IN (
                SELECT MAX(f2.id) FROM findings f2
                JOIN runs r2 ON f2.run_id = r2.id
                WHERE {where.replace('r.','r2.')}
                GROUP BY f2.finding_id
            )
            ORDER BY CASE f.severity WHEN 'high' THEN 1 WHEN 'medium' THEN 2 WHEN 'low' THEN 3 ELSE 4 END,
                     f.created_at DESC LIMIT ?
        """, params + params + [limit]).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_evidence(finding_id: int):
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM evidence WHERE finding_id = ? ORDER BY created_at", (finding_id,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_severity_distribution(agent_id: str):
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT f.severity, COUNT(*) as count FROM findings f
            JOIN runs r ON f.run_id = r.id WHERE r.agent_id = ? GROUP BY f.severity
        """, (agent_id,)).fetchall()
        return {r["severity"]: r["count"] for r in rows}
    finally:
        conn.close()


def get_verdict_distribution(agent_id: str):
    conn = get_db()
    try:
        rows = conn.execute("""
            SELECT verdict, COUNT(*) as count FROM runs WHERE agent_id = ? GROUP BY verdict
        """, (agent_id,)).fetchall()
        return {r["verdict"]: r["count"] for r in rows}
    finally:
        conn.close()


def ingest_result(agent_id: str, result: dict, input_mode: str = "fixtures",
                  manifest_baseline: str = "", manifest_candidate: str = "", runtime_ms: Optional[int] = None):
    conn = get_db()
    try:
        cursor = conn.execute("""
            INSERT INTO runs (agent_id, task_id, execution_mode, status, verdict, confidence,
                              runtime_ms, input_mode, manifest_baseline, manifest_candidate, result_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (agent_id, result.get("task_id"), result.get("execution_mode", "standalone"),
              result.get("status"), result.get("summary", {}).get("overall_verdict"),
              result.get("confidence", {}).get("value"), runtime_ms, input_mode,
              manifest_baseline, manifest_candidate, json.dumps(result)))
        run_id = cursor.lastrowid

        for finding in result.get("findings", []):
            fc = conn.execute("""
                INSERT INTO findings (run_id, finding_id, severity, domain, description, metric,
                                      baseline_value, candidate_value, delta, confidence,
                                      root_cause_hypothesis, owner)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (run_id, finding.get("id"), finding.get("severity"), finding.get("domain"),
                  finding.get("description"), finding.get("metric"), finding.get("baseline_value"),
                  finding.get("candidate_value"), finding.get("delta"), finding.get("confidence"),
                  finding.get("root_cause_hypothesis"), finding.get("owner")))
            for ev in finding.get("evidence", []):
                conn.execute("INSERT INTO evidence (finding_id, artifact) VALUES (?, ?)", (fc.lastrowid, ev))

        for action in result.get("recommended_actions", []):
            conn.execute("""
                INSERT INTO actions (run_id, action, owner, priority) VALUES (?, ?, ?, ?)
            """, (run_id, action.get("action"), action.get("owner", "unassigned"), action.get("priority", "medium")))

        _update_metrics(conn, agent_id)
        conn.commit()
        return run_id
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def _update_metrics(conn, agent_id: str):
    stats = conn.execute("""
        SELECT COUNT(*) as total_runs,
            ROUND(100.0 * SUM(CASE WHEN status='completed' THEN 1 ELSE 0 END) / COUNT(*), 1) as success_rate,
            ROUND(AVG(CASE WHEN runtime_ms IS NOT NULL THEN runtime_ms ELSE NULL END), 1) as avg_runtime_ms,
            COALESCE(SUM(s.finding_count), 0) as total_findings
        FROM runs r LEFT JOIN (SELECT run_id, COUNT(*) as finding_count FROM findings GROUP BY run_id) s ON r.id = s.run_id
        WHERE r.agent_id = ?
    """, (agent_id,)).fetchone()
    last_run = conn.execute("SELECT MAX(created_at) as last_run_at FROM runs WHERE agent_id = ?", (agent_id,)).fetchone()
    cursor = conn.execute("""
        UPDATE metrics SET total_runs=?, success_rate=?, avg_runtime_ms=?, total_findings=?, last_run_at=?, updated_at=CURRENT_TIMESTAMP
        WHERE agent_id = ?
    """, (stats["total_runs"], stats["success_rate"] or 0.0, stats["avg_runtime_ms"] or 0.0,
          stats["total_findings"] or 0, last_run["last_run_at"] if last_run else None, agent_id))
    if cursor.rowcount == 0:
        conn.execute("""
            INSERT INTO metrics (agent_id, total_runs, success_rate, avg_runtime_ms, total_findings, last_run_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
        """, (agent_id, stats["total_runs"], stats["success_rate"] or 0.0, stats["avg_runtime_ms"] or 0.0,
              stats["total_findings"] or 0, last_run["last_run_at"] if last_run else None))


# ── Mission queries ────────────────────────────────────────────────────────


import json


def get_missions(limit: int = 20, status: str = None):
    """List missions ordered by created_at desc."""
    conn = get_db()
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
        result = []
        for r in rows:
            d = dict(r)
            d["tasks"] = json.loads(d.pop("tasks_json", "[]"))
            d["evidence"] = json.loads(d.pop("evidence_json", "{}"))
            result.append(d)
        return result
    finally:
        conn.close()


def get_mission(mission_id: str):
    """Get a single mission with events."""
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT * FROM missions WHERE mission_id = ?", (mission_id,)
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["tasks"] = json.loads(d.pop("tasks_json", "[]"))
        d["evidence"] = json.loads(d.pop("evidence_json", "{}"))
        events = conn.execute(
            "SELECT * FROM mission_events WHERE mission_id = ? ORDER BY timestamp",
            (mission_id,),
        ).fetchall()
        d["events"] = [dict(e) for e in events]
        return d
    finally:
        conn.close()


def get_mission_stats():
    """Aggregate mission statistics."""
    conn = get_db()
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
        avg_conf = conn.execute(
            "SELECT ROUND(AVG(confidence), 4) FROM missions WHERE status='completed'"
        ).fetchone()[0] or 0.0
        return {
            "total_missions": total,
            "active_missions": active,
            "completed_missions": completed,
            "failed_missions": failed,
            "avg_confidence": avg_conf,
        }
    finally:
        conn.close()
