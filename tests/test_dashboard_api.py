"""Dashboard API tests (FastAPI TestClient over weft-dashboard/server.py).

Covers the reviewer-facing endpoints added for the AES-128 real-project demo:
health, real-project payload vs committed proof artifacts, proof findings,
signoff, allowlisted log viewer (with traversal protection), and live
agent re-runs via /api/run-agent/{id}.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "weft-dashboard"))


@pytest.fixture(scope="module")
def client():
    spec = importlib.util.spec_from_file_location(
        "weft_server", str(ROOT / "weft-dashboard" / "server.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    from fastapi.testclient import TestClient
    return TestClient(mod.app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["agents"] >= 10
    assert body["real_project_available"] is True


def test_real_project_payload(client):
    r = client.get("/api/real-project")
    assert r.status_code == 200
    body = r.json()
    metrics = {row["side"]: row for row in body["real_metrics"]}
    assert metrics["baseline"]["wns"] == pytest.approx(1.63, abs=0.01)
    assert metrics["candidate"]["wns"] == pytest.approx(-2.37, abs=0.01)
    assert metrics["candidate"]["violated_reported"] >= 1
    assert body["agent_results"]["sta"]["verdict"] == "regression_detected"
    assert body["agent_results"]["signoff"]["verdict"] == "not_ready"
    # Routed v3 artifacts: PnR log parses to 0 DRC violations, agents clean.
    assert body["agent_results"]["pnr"]["verdict"] == "pnr_clean"
    assert body["agent_results"]["pv"]["verdict"] == "pv_clean"
    assert body["pnr_summary"]["drc_violations"] == 0
    # Real-tool DFT/LEC entries (scan insertion + Yosys equivalence demos).
    assert body["agent_results"]["dft"]["verdict"] == "clean_with_warnings"
    assert body["agent_results"]["lec"]["verdict"] == "inconclusive"
    paths = {a["path"] for a in body["artifacts"]}
    assert "examples/aes128/runs_real/baseline/timing_full.rpt" in paths


def test_proof_findings_and_signoff(client):
    r = client.get("/api/proof-findings")
    assert r.status_code == 200
    assert r.json()["total"] > 10
    agents = {f["agent"] for f in r.json()["findings"]}
    assert "sta" in agents
    r = client.get("/api/signoff")
    assert r.status_code == 200
    assert r.json()["verdict"] == "not_ready"


def test_logs_allowlist(client):
    ok = client.get("/api/logs", params={"path": "examples/aes128/runs_real/baseline/worst_slack.txt"})
    assert ok.status_code == 200
    assert "worst slack" in ok.json()["text"]
    assert client.get("/api/logs", params={"path": "../weft.py"}).status_code == 403
    assert client.get("/api/logs", params={"path": "README.md"}).status_code == 403
    assert client.get("/api/logs", params={"path": "examples/aes128/runs_real/baseline/nope.txt"}).status_code == 404


@pytest.mark.parametrize("agent_id,expected", [
    ("sta-closure-agent", "regression_detected"),
    ("power-integrity-agent", "power_regression"),
    ("constraint-intent-agent", "clean"),
    ("signoff-evidence-agent", "not_ready"),
])
def test_run_agent_live(client, agent_id, expected):
    r = client.post(f"/api/run-agent/{agent_id}")
    assert r.status_code == 200
    assert r.json()["verdict"] == expected


def test_run_agent_unknown(client):
    assert client.post("/api/run-agent/nope-agent").status_code == 404


def test_dashboard_html_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "WEFT" in r.text and "AES" in r.text
    assert "Findings explorer" in r.text
