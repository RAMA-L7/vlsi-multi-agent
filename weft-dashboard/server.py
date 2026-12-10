#!/usr/bin/env python3
"""
WEFT Dashboard — Backend API Server
Evidence-first command center for VLSI agents.
"""

import json, os, sys
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
import uvicorn

# Add project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
_DB_DIR = Path(__file__).resolve().parent / "data"
_DB_DIR.mkdir(parents=True, exist_ok=True)
_DB_PATH = str(_DB_DIR / "dashboard.db")

# Set env var so queries.py uses this path
os.environ["WEFT_DB_PATH"] = _DB_PATH
_db_dir = Path(__file__).resolve().parent.parent / "dashboard" / "database"
sys.path.insert(0, str(_db_dir.parent))
sys.path.insert(0, str(_db_dir))

# Add orchestration package to path
_vlsi_root = Path(__file__).resolve().parent.parent  # vlsi-multi-agent-system/
_ORCH_DIR = str(_vlsi_root)
if _ORCH_DIR not in sys.path:
    sys.path.insert(0, _ORCH_DIR)

# Initialize database
from schema import init_database, seed_initial_agents, get_connection
_db_conn = get_connection(_DB_PATH)

# Deduplicate metrics before creating UNIQUE index (fixes duplicate agent cards)
try:
    dup_count = _db_conn.execute("""
        DELETE FROM metrics WHERE id NOT IN (
            SELECT MIN(id) FROM metrics GROUP BY agent_id
        )
    """).rowcount
    if dup_count:
        print(f"  Cleaned {dup_count} duplicate metrics rows")
except Exception:
    pass  # table may not exist yet on first run

init_database(_db_conn)
seed_initial_agents(_db_conn)

# Initialize mission orchestration schema (same DB)
from orchestration.persistence import init_mission_schema as _init_mission_schema
_init_mission_schema()

_db_conn.close()

app = FastAPI(title="WEFT Dashboard", version="0.1.0")

# ── API Routes ───────────────────────────────────────────────────────────────

@app.get("/api/agents")
def get_agents():
    """Get all agents with latest metrics."""
    from queries import get_all_agents, get_run_stats
    agents = get_all_agents()
    for a in agents:
        stats = get_run_stats(a["id"])
        a["stats"] = stats
    return {"agents": agents}

@app.get("/api/agents/{agent_id}")
def get_agent_detail(agent_id: str):
    """Get detailed info for one agent."""
    from queries import get_agent, get_runs, get_run_stats, get_findings, get_evidence, get_severity_distribution, get_verdict_distribution
    agent = get_agent(agent_id)
    if not agent:
        return JSONResponse({"error": "Agent not found"}, 404)
    stats = get_run_stats(agent_id)
    runs = get_runs(agent_id=agent_id, limit=20)
    severity = get_severity_distribution(agent_id)
    verdict = get_verdict_distribution(agent_id)
    findings = get_findings(agent_id=agent_id, limit=10)
    for f in findings:
        ev = get_evidence(f["id"])
        f["evidence"] = [e["artifact"] for e in ev]
        f["evidence_raw"] = ev
    return {"agent": agent, "stats": stats, "runs": runs, "severity": severity, "verdict": verdict, "findings": findings}

@app.get("/api/runs")
def get_runs_list(limit: int = 20):
    """Get recent runs across all agents."""
    from queries import get_runs
    runs = get_runs(limit=limit)
    return {"runs": runs}

@app.get("/api/runs/{run_id}")
def get_run_detail(run_id: int):
    """Get full details for one run."""
    from queries import get_run, get_findings, get_evidence
    run = get_run(run_id)
    if not run:
        return JSONResponse({"error": "Run not found"}, 404)
    findings = get_findings(run_id=run_id)
    for f in findings:
        f["evidence"] = get_evidence(f["id"])
    return {"run": run, "findings": findings}

@app.get("/api/findings")
def get_findings_list(agent_id: Optional[str] = None, severity: Optional[str] = None, limit: int = 50):
    """Get deduplicated findings with filters (latest per finding_id)."""
    from queries import get_unique_findings, get_evidence
    findings = get_unique_findings(agent_id=agent_id, limit=limit)
    for f in findings:
        ev = get_evidence(f["id"])
        f["evidence"] = [e["artifact"] for e in ev]
        f["evidence_raw"] = ev
    return {"findings": findings}

@app.get("/api/stats")
def get_global_stats():
    """Get global dashboard statistics from direct DB counts."""
    from queries import get_db
    conn = get_db()
    try:
        total_agents = conn.execute("SELECT COUNT(*) FROM agents").fetchone()[0]
        active_agents = conn.execute("SELECT COUNT(*) FROM agents WHERE status='active'").fetchone()[0]
        total_runs = conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        total_findings = conn.execute("SELECT COUNT(DISTINCT f.finding_id) FROM findings f").fetchone()[0]
        regressions = conn.execute("SELECT COUNT(*) FROM runs WHERE verdict='regression_detected'").fetchone()[0]
    finally:
        conn.close()
    return {
        "total_agents": total_agents,
        "active_agents": active_agents,
        "total_runs": total_runs,
        "total_findings": total_findings,
        "regressions_detected": regressions,
    }

@app.get("/api/trajectories")
def get_trajectories_list():
    """List all saved trajectories."""
    traj_dir = PROJECT_ROOT / "vlsi-multi-agent-system" / "agents" / "synthesis-regression-agent" / "trajectories"
    trajectories = []
    if traj_dir.exists():
        # Add trajectories module to path
        if str(traj_dir) not in sys.path:
            sys.path.insert(0, str(traj_dir))
        try:
            from verifier import TrajectoryVerifier
            verifier = TrajectoryVerifier()
        except ImportError:
            return {"trajectories": [], "error": "verifier module not found"}
        for f in sorted(traj_dir.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            if f.name == "test_results.json":
                continue
            try:
                with open(f) as fh:
                    traj = json.load(fh)
                report = verifier.verify(traj)
                trajectories.append({
                    "run_id": traj.get("run_id"),
                    "file": f.name,
                    "status": traj.get("status"),
                    "verdict": traj.get("verdict"),
                    "steps": traj.get("step_count", 0),
                    "score": report["score"],
                    "verified": report["pass"],
                })
            except:
                continue
    return {"trajectories": trajectories}


# ── Run Agent ────────────────────────────────────────────────────────────────

AGENT_SCRIPT = PROJECT_ROOT / "vlsi-multi-agent-system" / "agents" / "synthesis-regression-agent" / "adapters" / "agent.py"

@app.post("/api/run")
def run_agent():
    """Run the Synthesis Regression Agent on the default fixture task."""
    import subprocess, time, tempfile
    task_path = str(PROJECT_ROOT / "vlsi-multi-agent-system" / "agents" / "synthesis-regression-agent" / "fixtures" / "tasks" / "task_standalone.json")
    output_fd, output_path = tempfile.mkstemp(suffix=".json", prefix="weft_run_")
    os.close(output_fd)
    start = time.time()
    try:
        result = subprocess.run(
            [sys.executable, str(AGENT_SCRIPT), "--mode", "standalone",
             "--task", task_path, "--output", output_path,
             "--work-dir", str(PROJECT_ROOT)],
            capture_output=True, text=True, cwd=str(PROJECT_ROOT), timeout=120)
        duration_ms = int((time.time() - start) * 1000)
        if os.path.exists(output_path):
            with open(output_path) as f:
                data = json.load(f)
            try:
                from queries import ingest_result
                ingest_result("synthesis-regression-agent", data, "fixtures",
                              task_path, "", duration_ms)
            except Exception as e:
                pass
            status = data.get("status", "unknown")
            verdict = data.get("summary", {}).get("overall_verdict", "unknown")
            return {"status": status, "verdict": verdict, "duration_ms": duration_ms,
                    "findings": len(data.get("findings", [])), "result": data}
        return {"status": "error", "message": result.stderr[:500]}
    except subprocess.TimeoutExpired:
        return {"status": "error", "message": "Agent timeout (120s)"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        if os.path.exists(output_path):
            try: os.unlink(output_path)
            except: pass


# ── Orchestrate via LangGraph ────────────────────────────────────────────────

@app.post("/api/orchestrate")
def orchestrate_agents(task: dict = None):
    """Run a task through the WEFT mission lifecycle.

    Accepts a goal dict.  Backward-compatible with the original
    ``/api/orchestrate`` contract.
    """
    import time

    if task is None:
        return JSONResponse({"error": "Request body must be a JSON object"}, 400)

    if not task.get("work_dir"):
        task["work_dir"] = str(PROJECT_ROOT)

    start = time.time()
    try:
        from orchestration import init_mission_schema, run_mission, save_mission

        init_mission_schema()

        final_state = run_mission(task)
        mission = final_state["mission"]
        duration_ms = int((time.time() - start) * 1000)

        # Persist mission
        save_mission(mission)

        # Get the first task result for backward compat
        tasks = mission.get("tasks", [])
        first_result = tasks[0].get("result", {}) if tasks else {}
        worker_id = tasks[0].get("worker_id", "unknown") if tasks else "unknown"

        # Ingest into legacy dashboard tables (best-effort)
        try:
            from queries import ingest_result
            ingest_result(
                worker_id,
                first_result,
                "orchestrated",
                str(task.get("baseline_revision", {}).get("manifest_path", "")),
                str(task.get("candidate_revision", {}).get("manifest_path", "")),
                duration_ms,
            )
        except Exception:
            pass

        return {
            "status": mission["status"],
            "worker_id": worker_id,
            "mission_id": mission["mission_id"],
            "duration_ms": duration_ms,
            "result": first_result,
            "error": mission.get("error"),
        }
    except Exception as e:
        return JSONResponse({"status": "error", "error": str(e)}, 500)


# ── Mission Endpoints ───────────────────────────────────────────────────────

@app.get("/api/missions")
def get_missions_list(limit: int = 20, status: str = None):
    """List missions with optional status filter."""
    from queries import get_missions as _list_missions
    missions = _list_missions(limit=limit, status=status)
    return {"missions": missions}


@app.get("/api/missions/{mission_id}")
def get_mission_by_id(mission_id: str):
    """Get a single mission with full task detail and events."""
    from queries import get_mission
    mission = get_mission(mission_id)
    if not mission:
        return JSONResponse({"error": "Mission not found"}, 404)
    return {"mission": mission}


@app.post("/api/missions")
def create_and_run_mission(goal: dict = None):
    """Create a new mission and execute it through the LangGraph lifecycle.

    Accepts a goal dict.  Fields:
        - ``worker_id`` (optional) — single worker
        - ``worker_ids`` (optional) — multiple workers (parallel)
        - ``tasks`` (optional) — explicit task list with dependencies
        - ``objective`` — human-readable goal
        - Any other fields passed to the worker as input.

    Returns the completed mission with evidence and summary.
    """
    import time

    if goal is None:
        return JSONResponse({"error": "Request body must be a JSON object"}, 400)

    if not goal.get("work_dir"):
        goal["work_dir"] = str(PROJECT_ROOT)

    start = time.time()

    try:
        from orchestration import init_mission_schema, run_mission, save_mission, save_event

        # Ensure schema exists
        init_mission_schema()

        # Run
        final_state = run_mission(goal)
        mission = final_state["mission"]
        events = final_state.get("events", [])

        # Persist
        save_mission(mission)
        for event in events:
            try:
                save_event(event)
            except Exception:
                pass

        duration_ms = int((time.time() - start) * 1000)

        return {
            "mission_id": mission["mission_id"],
            "status": mission["status"],
            "confidence": mission.get("confidence", 0.0),
            "summary": mission.get("summary"),
            "error": mission.get("error"),
            "evidence": mission.get("evidence"),
            "task_count": len(mission.get("tasks", [])),
            "duration_ms": duration_ms,
        }
    except Exception as e:
        return JSONResponse({"status": "error", "error": str(e)}, 500)


@app.get("/api/missions-stats")
def get_missions_statistics():
    """Aggregate mission statistics."""
    from queries import get_mission_stats
    return get_mission_stats()


# ── Serve Dashboard HTML ────────────────────────────────────────────────────

HTML_PATH = Path(__file__).parent / "dashboard.html"

@app.get("/", response_class=HTMLResponse)
def serve_dashboard():
    if HTML_PATH.exists():
        return HTML_PATH.read_text(encoding="utf-8")
    return HTMLResponse("<h1>WEFT Dashboard</h1><p>Build dashboard.html</p>")

# ── 404 Handler ──────────────────────────────────────────────────────────────

@app.exception_handler(404)
def not_found(request, exc):
    from fastapi.responses import HTMLResponse
    return HTMLResponse(
        '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
        '<title>WEFT - Not Found</title>'
        '<style>body{background:#0b1120;color:#e8edf5;font-family:sans-serif;display:flex;'
        'align-items:center;justify-content:center;height:100vh;margin:0;text-align:center}'
        '.code{font-size:3rem;font-weight:700;color:#3b82f6}.msg{color:#8892b0;margin:0.5rem 0}</style>'
        '</head><body><div>'
        '<div class="code">404</div>'
        '<div class="msg">Route not found</div>'
        '<a href="/" style="color:#3b82f6;font-size:0.85rem">Back to dashboard</a>'
        '</div></body></html>',
        status_code=404
    )

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"\n  WEFT Dashboard -> http://localhost:{port}")
    print(f"  API -> http://localhost:{port}/api/agents\n")
    uvicorn.run(app, host="0.0.0.0", port=port)
