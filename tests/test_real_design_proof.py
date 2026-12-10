"""Real-design proof consistency: proof_results.json verdicts/metrics must
match the committed real Yosys/OpenSTA/OpenROAD artifacts under
examples/real_design/runs_real/ (regenerated in WSL, see that README)."""

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

REAL = ROOT / "examples" / "real_design"
RUNS = REAL / "runs_real"


@pytest.fixture(scope="module")
def proof():
    return json.loads((REAL / "proof_results.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def metrics():
    rows = json.loads((RUNS / "real_metrics.json").read_text(encoding="utf-8"))
    return {r["side"]: r for r in rows}


def test_real_metrics_values(metrics):
    base, cand = metrics["baseline"], metrics["candidate"]
    assert base["wns"] == pytest.approx(0.35, abs=0.01)
    assert cand["wns"] == pytest.approx(-1.67, abs=0.01)
    assert cand["violated_reported"] >= 1
    assert (base["cells"], cand["cells"]) == (174, 425)
    assert cand["area_um2"] > base["area_um2"] * 2
    assert cand["total_power_mw"] > base["total_power_mw"] * 2


def test_agent_verdicts_on_real_outputs(proof):
    results = proof["agent_results"]
    assert results["synthesis"]["verdict"] == "regression_detected"
    assert results["sta"]["verdict"] == "regression_detected"
    assert results["sta"]["timing"]["wns"] == pytest.approx(-1.67, abs=0.01)
    assert results["constraint_clean"]["verdict"] == "clean"
    assert results["constraint_diff"]["verdict"] == "issues_found"
    assert results["eco"]["verdict"] == "eco_plan_ready"
    rerun_workers = {t["worker_id"] for t in results["eco"]["rerun_plan"]}
    assert {"synthesis-regression-agent", "sta-closure-agent"} <= rerun_workers
    assert results["power"]["verdict"] == "power_regression"
    assert results["pnr"]["verdict"] == "regression_detected"
    assert results["pv"]["verdict"] == "pv_clean"
    # Candidate regressed on timing/QoR: signoff must NOT be ready.
    assert results["signoff"]["verdict"] == "not_ready"


def test_real_artifacts_present():
    for side in ("baseline", "candidate"):
        d = RUNS / side
        for name in ("mapped.v", "synth.log", "timing_full.rpt", "power_opensta.rpt",
                     "manifest.json", "pnr.log", "pnr.def", "pnr.drc.rpt"):
            assert (d / name).exists(), f"missing real artifact {side}/{name}"
        # PnR completed: detailed route finished with 0 violations
        log = (d / "pnr.log").read_text(encoding="utf-8", errors="replace")
        assert "PNR_OK" in log
        assert "Number of violations = 0" in log
