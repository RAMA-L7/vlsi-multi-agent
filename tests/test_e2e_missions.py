"""End-to-end mission tests: LangGraph orchestration over real workers,
the autonomous sandbox run -> STA analysis capstone loop, and the weft CLI.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from orchestration import run_mission  # noqa: E402
from orchestration.worker_registry import ensure_default_workers  # noqa: E402
from tool_adapters.base import SandboxRunner  # noqa: E402
from orchestration.workers.sta_worker import STAWorker  # noqa: E402


def _rel(p):
    return str(Path(p).relative_to(ROOT)).replace("\\", "/")


def test_multi_agent_mission_completes_with_evidence():
    ensure_default_workers()
    goal = {
        "mission_id": "e2e-multi-001",
        "objective": "Audit constraints, timing and PV for block_A candidate",
        "work_dir": str(ROOT),
        "tasks": [
            {"worker_id": "constraint-intent-agent", "task_id": "t-constraint",
             "input": {"task_id": "t-constraint",
                       "candidate_sdc": "agents/constraint-intent-agent/fixtures/bad.sdc"}},
            {"worker_id": "sta-closure-agent", "task_id": "t-sta",
             "input": {"task_id": "t-sta",
                       "baseline_report": "agents/sta-closure-agent/fixtures/baseline_loose.timing.rpt",
                       "candidate_report": "agents/sta-closure-agent/fixtures/candidate_tight.timing.rpt"},
             "depends_on": ["t-constraint"]},
            {"worker_id": "physical-verification-agent", "task_id": "t-pv",
             "input": {"task_id": "t-pv",
                       "drc_report": "agents/physical-verification-agent/fixtures/drc_sample.txt",
                       "lvs_report": "agents/physical-verification-agent/fixtures/lvs_sample.txt",
                       "today": "2026-12-10"}},
        ],
    }
    final = run_mission(goal)
    mission = final["mission"]
    assert mission["status"] == "completed"
    by_worker = {t["worker_id"]: t for t in mission["tasks"]}
    assert by_worker["constraint-intent-agent"]["result"]["summary"]["overall_verdict"] == "issues_found"
    assert by_worker["sta-closure-agent"]["result"]["summary"]["overall_verdict"] == "regression_detected"
    assert by_worker["physical-verification-agent"]["result"]["summary"]["overall_verdict"] == "violations_found"
    assert mission["evidence"]["total_findings"] >= 3


def test_single_worker_mission_via_worker_id():
    ensure_default_workers()
    final = run_mission({
        "mission_id": "e2e-single-001",
        "worker_id": "sta-closure-agent",
        "work_dir": str(ROOT),
        "task_id": "t-sta-single",
        "candidate_report": "agents/sta-closure-agent/fixtures/baseline_loose.timing.rpt",
    })
    assert final["mission"]["status"] == "completed"
    task = final["mission"]["tasks"][0]
    assert task["result"]["summary"]["overall_verdict"] == "timing_clean"


FAKE_STA_REPORT = """Startpoint: reg_a (rising edge-triggered flip-flop clocked by clk)
Endpoint: reg_b (rising edge-triggered flip-flop clocked by clk)
Path Group: clk
Path Type: max
           -0.35   slack (VIOLATED)
"""


def test_autonomous_sandbox_run_then_sta_analysis(tmp_path):
    """Phase-5 capstone loop: allowlisted tool runs in a sandbox copy,
    its report is then analyzed by the STA agent; originals untouched."""
    src = tmp_path / "design"
    src.mkdir()
    flow = (
        "report = " + repr(FAKE_STA_REPORT) + "\n"
        "open('timing.rpt', 'w').write(report)\n"
        "print('flow done')\n"
    )
    (src / "run_flow.py").write_text(flow)
    runs = tmp_path / "runs"
    runner = SandboxRunner({"python": [sys.executable]}, workspace_root=str(runs))
    result = runner.run("python", ["run_flow.py"], source_dir=str(src), mission_id="e2e-auto")
    assert result["status"] == "completed"

    workspace_report = Path(result["workspace"]) / "timing.rpt"
    assert workspace_report.exists()
    assert not (src / "timing.rpt").exists(), "agent work must not touch the original design dir"

    sta = STAWorker({"task_id": "auto-sta", "candidate_report": str(workspace_report)},
                    str(ROOT)).run()
    assert sta["status"] == "completed"
    assert sta["summary"]["overall_verdict"] == "violations_detected"
    assert sta["timing"]["wns"] == -0.35


def test_weft_cli_agents_and_tools():
    agents = subprocess.run([sys.executable, str(ROOT / "weft.py"), "agents"],
                            capture_output=True, text=True, timeout=120)
    assert agents.returncode == 0
    for wid in ("synthesis-regression-agent", "sta-closure-agent",
                "signoff-evidence-agent", "power-integrity-agent"):
        assert wid in agents.stdout
    tools = subprocess.run([sys.executable, str(ROOT / "weft.py"), "tools"],
                           capture_output=True, text=True, timeout=120)
    assert tools.returncode == 0
    assert "design_compiler" in tools.stdout and "sample_verified" in tools.stdout
