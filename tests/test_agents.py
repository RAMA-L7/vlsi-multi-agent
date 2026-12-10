"""All 10 specialist agents via their orchestration workers.

Each agent is exercised on deterministic fixtures (including genuine
OpenSTA tool output for STA) for its clean, failing, and abstention paths
where applicable.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from orchestration.worker_registry import ensure_default_workers, get_registry  # noqa: E402
from orchestration.workers.constraint_worker import ConstraintWorker  # noqa: E402
from orchestration.workers.dft_worker import DFTWorker  # noqa: E402
from orchestration.workers.eco_worker import ECOWorker  # noqa: E402
from orchestration.workers.lec_worker import LECWorker  # noqa: E402
from orchestration.workers.physverif_worker import PhysVerifWorker  # noqa: E402
from orchestration.workers.pnr_worker import PnRWorker  # noqa: E402
from orchestration.workers.power_worker import PowerWorker  # noqa: E402
from orchestration.workers.signoff_worker import SignoffWorker  # noqa: E402
from orchestration.workers.sta_worker import STAWorker  # noqa: E402
from orchestration.workers.synthesis_worker import SynthesisWorker  # noqa: E402

AGENTS = ROOT / "agents"
PARENT = ROOT.parent  # fixture manifest paths are relative to the folder above the repo


def verdict(result):
    return result["summary"]["overall_verdict"]


def types(result):
    return {f["type"] for f in result["findings"]}


# --- registry ---------------------------------------------------------------

def test_all_ten_workers_registered():
    ensure_default_workers()
    ids = {w["worker_id"] for w in get_registry().list_workers()}
    assert ids == {
        "synthesis-regression-agent", "sta-closure-agent", "constraint-intent-agent",
        "physical-verification-agent", "eco-revalidation-agent", "pnr-mission-control",
        "dft-handoff-agent", "lec-triage-agent", "power-integrity-agent",
        "signoff-evidence-agent",
    }


# --- STA (real OpenSTA fixtures) ---------------------------------------------

def test_sta_regression_on_real_opensta_reports():
    result = STAWorker({
        "task_id": "sta-1",
        "baseline_report": "agents/sta-closure-agent/fixtures/baseline_loose.timing.rpt",
        "candidate_report": "agents/sta-closure-agent/fixtures/candidate_tight.timing.rpt",
    }, str(ROOT)).run()
    assert result["status"] == "completed"
    assert verdict(result) == "regression_detected"
    assert result["timing"]["wns"] == -0.22
    assert result["timing"]["closure_queue"][0]["endpoint"] == "flop_mid"
    assert "wns_regression" in types(result)


def test_sta_clean_and_abstain():
    clean = STAWorker({
        "task_id": "sta-2",
        "candidate_report": "agents/sta-closure-agent/fixtures/baseline_loose.timing.rpt",
    }, str(ROOT)).run()
    assert verdict(clean) == "timing_clean"
    missing = STAWorker({"task_id": "sta-3"}, str(ROOT)).run()
    assert missing["status"] == "insufficient_evidence"


# --- Constraint ---------------------------------------------------------------

def test_constraint_good_bad_and_diff():
    good = ConstraintWorker({
        "task_id": "c-1",
        "sdc_path": "agents/constraint-intent-agent/fixtures/good.sdc"}, str(ROOT)).run()
    assert verdict(good) == "clean"

    bad = ConstraintWorker({
        "task_id": "c-2",
        "sdc_path": "agents/constraint-intent-agent/fixtures/bad.sdc"}, str(ROOT)).run()
    assert verdict(bad) == "issues_found"
    assert "clock_without_period" in types(bad)
    assert "clock_group_unknown" in types(bad)

    diff = ConstraintWorker({
        "task_id": "c-3",
        "baseline_sdc": "agents/constraint-intent-agent/fixtures/good.sdc",
        "candidate_sdc": ("create_clock -name CPU_CLK -period 2.5 [get_ports cpu_clk]\n"
                          "set_input_delay -clock CPU_CLK -max 0.5 [get_ports data_in]\n"
                          "set_output_delay -clock CPU_CLK -max 0.5 [get_ports data_out]\n"),
    }, str(ROOT)).run()
    # candidate changed CPU_CLK period 2.0 -> 2.5 and dropped BUS_CLK vs baseline
    assert "clock_period_changed" in types(diff)
    assert "clock_removed" in types(diff)


# --- Physical verification ----------------------------------------------------

def test_pv_waivers():
    base = {
        "task_id": "pv-1",
        "drc_report": "agents/physical-verification-agent/fixtures/drc_sample.txt",
        "lvs_report": "agents/physical-verification-agent/fixtures/lvs_sample.txt",
        "today": "2026-12-10",
    }
    result = PhysVerifWorker(dict(base), str(ROOT)).run()
    assert verdict(result) == "violations_found"
    assert result["pv_summary"]["drc_unwaived"] == 3

    waived = PhysVerifWorker({**base, "waivers": [
        {"rule": "METAL1.VIA.GAP", "justification": "known false DRC", "owner": "pd_lead", "expires": "2027-06-01"},
        {"rule": "ANTENNA.METAL2", "justification": "diode protected", "owner": "pd_lead", "expires": "2027-06-01"},
    ]}, str(ROOT)).run()
    assert verdict(waived) == "clean_with_waivers"
    assert waived["pv_summary"]["drc_waived"] == 3

    expired = PhysVerifWorker({**base, "waivers": [
        {"rule": "METAL1.VIA.GAP", "justification": "old", "owner": "pd_lead", "expires": "2020-01-01"},
    ]}, str(ROOT)).run()
    assert verdict(expired) == "violations_found"


# --- ECO ----------------------------------------------------------------------

def test_eco_rerun_plan_from_synthesis_manifests():
    result = ECOWorker({
        "task_id": "eco-1",
        "baseline_manifest": "vlsi-multi-agent-system/agents/synthesis-regression-agent/fixtures/baseline/manifest.json",
        "candidate_manifest": "vlsi-multi-agent-system/agents/synthesis-regression-agent/fixtures/candidate/manifest.json",
    }, str(PARENT)).run()
    assert verdict(result) == "eco_plan_ready"
    workers = {t["worker_id"] for t in result["rerun_plan"]}
    assert "sta-closure-agent" in workers
    assert "constraint-intent-agent" in workers  # SDC changed
    assert result["rerun_plan"], "changed artifacts must produce a rerun plan"

    same = ECOWorker({
        "task_id": "eco-2",
        "baseline_manifest": "vlsi-multi-agent-system/agents/synthesis-regression-agent/fixtures/baseline/manifest.json",
        "candidate_manifest": "vlsi-multi-agent-system/agents/synthesis-regression-agent/fixtures/baseline/manifest.json",
    }, str(PARENT)).run()
    assert verdict(same) == "no_eco_needed"
    assert same["rerun_plan"] == []


# --- PnR / DFT / LEC / Power ---------------------------------------------------

def test_pnr_regression():
    result = PnRWorker({
        "task_id": "pnr-1",
        "baseline_log": "agents/pnr-mission-control/fixtures/baseline.log",
        "candidate_log": "agents/pnr-mission-control/fixtures/candidate.log",
    }, str(ROOT)).run()
    assert verdict(result) == "regression_detected"
    assert "wirelength_growth" in types(result)
    assert "utilization_critical" in types(result)


def test_dft_broken_and_clean():
    bad = DFTWorker({"task_id": "dft-1",
                     "scan_report": "agents/dft-handoff-agent/fixtures/scan_bad.txt"}, str(ROOT)).run()
    assert verdict(bad) == "chains_broken"
    good = DFTWorker({"task_id": "dft-2",
                      "scan_report": "agents/dft-handoff-agent/fixtures/scan_good.txt"}, str(ROOT)).run()
    assert verdict(good) == "dft_clean"


def test_lec_bad_and_clean():
    bad = LECWorker({"task_id": "lec-1",
                     "lec_report": "agents/lec-triage-agent/fixtures/lec_bad.txt"}, str(ROOT)).run()
    assert verdict(bad) == "inequivalences_found"
    assert "lec_inequivalent" in types(bad)
    good = LECWorker({"task_id": "lec-2",
                      "lec_report": "agents/lec-triage-agent/fixtures/lec_good.txt"}, str(ROOT)).run()
    assert verdict(good) == "equivalent_clean"


def test_power_regression_and_ir():
    result = PowerWorker({
        "task_id": "pow-1",
        "power_report": "agents/power-reliability-agent/fixtures/power_bad.rpt",
        "baseline_power_report": "agents/power-reliability-agent/fixtures/power_baseline.rpt",
        "ir_report": "agents/power-reliability-agent/fixtures/ir_bad.txt",
    }, str(ROOT)).run()
    assert verdict(result) == "power_regression"
    assert {"power_regression", "leakage_dominant", "ir_drop_excessive", "em_violations"} <= types(result)


# --- Synthesis (via worker, fixture task) -------------------------------------

def test_synthesis_worker_on_fixtures():
    task = json.loads((AGENTS / "synthesis-regression-agent" / "fixtures"
                       / "tasks" / "task_standalone.json").read_text())
    result = SynthesisWorker(task, str(PARENT)).run()
    assert result["status"] == "completed"
    assert verdict(result) == "regression_detected"
    assert result["orchestrated_by"] == "weft-supervisor"


# --- Signoff --------------------------------------------------------------------

def _bundle(stage, verdict_value, status="completed"):
    return {"worker_id": stage, "status": status,
            "summary": {"overall_verdict": verdict_value, "verdict": verdict_value}}


def test_signoff_ready_and_not_ready():
    bundles = [
        _bundle("synthesis-regression-agent", "no_significant_change"),
        _bundle("sta-closure-agent", "timing_clean"),
        _bundle("constraint-intent-agent", "clean"),
        _bundle("physical-verification-agent", "pv_clean"),
    ]
    ready = SignoffWorker({"task_id": "so-1", "evidence_bundles": bundles}, str(ROOT)).run()
    assert verdict(ready) == "ready_for_review"
    assert all(c["passed"] for c in ready["signoff_checklist"])

    missing = SignoffWorker({"task_id": "so-2", "evidence_bundles": bundles[:3]}, str(ROOT)).run()
    assert verdict(missing) == "not_ready"
    assert "signoff_evidence_missing" in types(missing)

    failing = SignoffWorker({"task_id": "so-3", "evidence_bundles":
                             bundles[:2] + [_bundle("constraint-intent-agent", "issues_found"), bundles[3]]},
                            str(ROOT)).run()
    assert verdict(failing) == "not_ready"
    assert "signoff_stage_failing" in types(failing)
