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

# Add project paths (repo root = parent of weft-dashboard/; folder-name independent)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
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
    traj_dir = PROJECT_ROOT / "agents" / "synthesis-regression-agent" / "trajectories"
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

AGENT_SCRIPT = PROJECT_ROOT / "agents" / "synthesis-regression-agent" / "adapters" / "agent.py"

@app.post("/api/run")
def run_agent():
    """Run the Synthesis Regression Agent on the default fixture task."""
    import subprocess, time, tempfile
    task_path = str(PROJECT_ROOT / "agents" / "synthesis-regression-agent" / "fixtures" / "tasks" / "task_standalone.json")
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


# ── Real-project proof + live agent runs (AES-128 showcase) ─────────────────

_REAL_AES = PROJECT_ROOT / "examples" / "aes128"
_REAL_RUNS = _REAL_AES / "runs_real"
_ALLOWED_LOG_ROOTS = [
    (PROJECT_ROOT / "examples" / "aes128" / "runs_real").resolve(),
    (PROJECT_ROOT / "examples" / "real_design" / "runs_real").resolve(),
    (PROJECT_ROOT / "agents" / "sta-closure-agent" / "fixtures").resolve(),
]


def _load_proof():
    path = _REAL_AES / "proof_results.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _rel(path: Path) -> str:
    return path.relative_to(PROJECT_ROOT).as_posix()


@app.get("/api/health")
def health():
    from orchestration.worker_registry import ensure_default_workers, get_registry
    ensure_default_workers()
    return {"status": "ok", "agents": len(get_registry().list_workers()),
            "real_project_available": _load_proof() is not None}


@app.get("/api/real-project")
def real_project():
    """Secworks AES-128 real-tool proof: metrics, agent verdicts, artifacts."""
    proof = _load_proof()
    if proof is None:
        return JSONResponse({"error": "real-project proof not generated "
                                       "(run examples/aes128/flow/run_proof_aes.py)"}, status_code=404)
    artifacts = []
    for label, rel_path in [
        ("Baseline timing (OpenSTA)", "runs_real/baseline/timing_full.rpt"),
        ("Candidate timing (OpenSTA)", "runs_real/candidate/timing_full.rpt"),
        ("Baseline power (OpenSTA)", "runs_real/baseline/power_opensta.rpt"),
        ("Candidate power (OpenSTA)", "runs_real/candidate/power_opensta.rpt"),
        ("Baseline synthesis log (Yosys)", "runs_real/baseline/synth.log"),
        ("Candidate synthesis log (Yosys)", "runs_real/candidate/synth.log"),
        ("Baseline PnR log, routed v3 (OpenROAD, 0 violations)", "runs_real/baseline/pnr_v3.log"),
        ("Baseline DEF routed v3 (OpenROAD)", "runs_real/baseline/pnr_v3.def"),
        ("Baseline scan-insertion log (OpenROAD DFT)", "runs_real/baseline/scan_aes.log"),
        ("Baseline mapped netlist", "runs_real/baseline/mapped.v"),
    ]:
        full = _REAL_AES / rel_path
        if full.exists():
            artifacts.append({"label": label, "path": _rel(full), "bytes": full.stat().st_size})
    pnr_summary = None
    pnr_log = _REAL_RUNS / "baseline" / "pnr_v3.log"
    if pnr_log.exists():
        try:
            from tool_adapters.canonical import parse_pnr_log
            pnr_summary = parse_pnr_log(pnr_log.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            pnr_summary = None
    return {
        "project": {"name": "secworks/aes (AES-128)", "license": "BSD (Secworks Sweden AB)",
                    "top": "aes", "pdk": "sky130hd TT (open PDK)",
                    "tools": "Yosys 0.33 · OpenSTA 2.2.0 · OpenROAD (WSL)",
                    "experiment": "Baseline @32ns clock vs ECO candidate @28ns clock-tightening"},
        "real_metrics": proof.get("real_metrics", []),
        "agent_results": proof.get("agent_results", {}),
        "pnr_summary": pnr_summary,
        "artifacts": artifacts,
    }


@app.get("/api/proof-findings")
def proof_findings():
    proof = _load_proof()
    if proof is None:
        return JSONResponse({"error": "proof not generated"}, status_code=404)
    rows = []
    for agent_key, entry in (proof.get("agent_results") or {}).items():
        for f in entry.get("findings", []):
            rows.append({"agent": agent_key,
                         "verdict": entry.get("verdict"),
                         "type": f.get("type"), "severity": f.get("severity"),
                         "message": f.get("message")})
    rows.sort(key=lambda r: ({"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}.get(r["severity"], 5), r["agent"]))
    return {"findings": rows, "total": len(rows)}


@app.get("/api/signoff")
def signoff_status():
    proof = _load_proof()
    if proof is None:
        return JSONResponse({"error": "proof not generated"}, status_code=404)
    entry = (proof.get("agent_results") or {}).get("signoff")
    if not entry:
        return JSONResponse({"error": "no signoff result in proof"}, status_code=404)
    return {"verdict": entry.get("verdict"), "status": entry.get("status"),
            "checklist": entry.get("signoff_checklist"),
            "required_checks": entry.get("required_checks"),
            "findings": entry.get("findings", [])}


@app.get("/api/logs")
def get_log(path: str = Query(..., description="repo-relative artifact path")):
    target = (PROJECT_ROOT / path).resolve()
    if not any(target == root or root in target.parents for root in _ALLOWED_LOG_ROOTS):
        return JSONResponse({"error": "path not in allowed artifact roots"}, status_code=403)
    if not target.is_file():
        return JSONResponse({"error": "artifact not found"}, status_code=404)
    text = target.read_text(encoding="utf-8", errors="replace")
    truncated = len(text) > 200_000
    return {"path": _rel(target), "bytes": target.stat().st_size,
            "truncated": truncated, "text": text[:200_000]}


def _live_presets():
    runs = _REAL_RUNS
    aes = _REAL_AES
    def R(p): return _rel(p)
    presets = {}
    if (runs / "baseline" / "manifest.json").exists():
        presets["synthesis-regression-agent"] = {"task_id": "dash-synthesis", "baseline_revision": {"manifest_path": R(runs / "baseline" / "manifest.json")}, "candidate_revision": {"manifest_path": R(runs / "candidate" / "manifest.json")}}
        presets["eco-revalidation-agent"] = {"task_id": "dash-eco", "baseline_manifest": R(runs / "baseline" / "manifest.json"), "candidate_manifest": R(runs / "candidate" / "manifest.json")}
    if (runs / "baseline" / "timing_full.rpt").exists():
        presets["sta-closure-agent"] = {"task_id": "dash-sta", "baseline_report": R(runs / "baseline" / "timing_full.rpt"), "candidate_report": R(runs / "candidate" / "timing_full.rpt")}
    presets["constraint-intent-agent"] = {"task_id": "dash-constraint", "candidate_sdc": R(aes / "constraints" / "baseline.sdc")}
    drc = runs / "baseline" / "pnr_v3.drc.rpt"
    presets["physical-verification-agent"] = (
        {"task_id": "dash-pv", "drc_report": R(drc), "today": "2026-12-14"}
        if drc.exists() else
        {"task_id": "dash-pv", "drc_report": "agents/physical-verification-agent/fixtures/drc_sample.txt",
         "lvs_report": "agents/physical-verification-agent/fixtures/lvs_sample.txt", "today": "2026-12-14"})
    if (runs / "baseline" / "pnr_v3.log").exists():
        presets["pnr-mission-control"] = {"task_id": "dash-pnr", "candidate_log": R(runs / "baseline" / "pnr_v3.log")}
    scan_log = runs / "baseline" / "scan_aes.log"
    presets["dft-handoff-agent"] = (
        {"task_id": "dash-dft", "scan_report": R(scan_log)}
        if scan_log.exists() else
        {"task_id": "dash-dft", "scan_report": "agents/dft-handoff-agent/fixtures/scan_bad.txt"})
    lec_report = PROJECT_ROOT / "examples" / "lec_dft_demo" / "out" / "lec_report.txt"
    presets["lec-triage-agent"] = (
        {"task_id": "dash-lec", "lec_report": R(lec_report)}
        if lec_report.exists() else
        {"task_id": "dash-lec", "lec_report": "agents/lec-triage-agent/fixtures/lec_bad.txt"})
    if (runs / "candidate" / "power_opensta.rpt").exists():
        presets["power-integrity-agent"] = {"task_id": "dash-power", "power_report": R(runs / "candidate" / "power_opensta.rpt"), "baseline_power_report": R(runs / "baseline" / "power_opensta.rpt")}
    proof = _load_proof()
    if proof:
        bundles = []
        mapping = {"synthesis": "synthesis-regression-agent", "sta": "sta-closure-agent",
                   "constraint_clean": "constraint-intent-agent", "pv": "physical-verification-agent"}
        for key, wid in mapping.items():
            entry = (proof.get("agent_results") or {}).get(key)
            if entry:
                bundles.append({"worker_id": wid, "status": entry.get("status"),
                                "summary": entry.get("summary", {})})
        presets["signoff-evidence-agent"] = {"task_id": "dash-signoff", "evidence_bundles": bundles}
    return presets


@app.post("/api/run-agent/{agent_id}")
def run_agent_live(agent_id: str):
    """Execute one agent live on the real-project artifacts (fast parsing agents)."""
    from orchestration.worker_registry import ensure_default_workers, get_registry
    ensure_default_workers()
    registry = get_registry()
    if not registry.has_worker(agent_id):
        return JSONResponse({"error": f"unknown agent {agent_id}"}, status_code=404)
    presets = _live_presets()
    if agent_id not in presets:
        return JSONResponse({"error": f"no live preset for {agent_id} (artifacts missing)"}, status_code=404)
    try:
        worker_cls = registry.get_worker(agent_id)
        result = worker_cls(presets[agent_id], str(PROJECT_ROOT)).run()
    except Exception as e:
        return JSONResponse({"error": str(e)[:500]}, status_code=500)
    summary = result.get("summary", {})
    return {"agent_id": agent_id, "status": result.get("status"),
            "verdict": summary.get("overall_verdict") or summary.get("verdict"),
            "findings_count": summary.get("total_findings", len(result.get("findings", []))),
            "findings": result.get("findings", [])[:20],
            "summary": summary}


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
