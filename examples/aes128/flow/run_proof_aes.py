#!/usr/bin/env python3
"""Run every agent on the REAL secworks AES-128 artifacts (baseline vs ECO).

Prerequisites (WSL): flow/run_synth_sta_aes.sh for baseline+candidate and
flow/run_pnr_aes3.sh for baseline PnR (detailed route, ~45 min, 0 violations);
then flow/make_manifests_aes.py.
Writes ../proof_results.json (consumed by the dashboard /api/real-project).

    py examples/aes128/flow/run_proof_aes.py
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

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

AES = ROOT / "examples" / "aes128"
RUNS = AES / "runs_real"
WD = str(ROOT)


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def summarize(result):
    return {
        "status": result.get("status"),
        "verdict": result.get("summary", {}).get("overall_verdict"),
        "findings": [
            {"type": f.get("type") or f.get("metric"), "severity": f.get("severity"),
             "message": f.get("message") or f.get("description")}
            for f in result.get("findings", [])
        ],
        "summary": result.get("summary", {}),
    }


def main():
    results = {}

    results["synthesis"] = summarize(SynthesisWorker({
        "task_id": "aes-synthesis",
        "baseline_revision": {"manifest_path": rel(RUNS / "baseline" / "manifest.json")},
        "candidate_revision": {"manifest_path": rel(RUNS / "candidate" / "manifest.json")},
    }, WD).run())

    sta_result = STAWorker({
        "task_id": "aes-sta",
        "baseline_report": rel(RUNS / "baseline" / "timing_full.rpt"),
        "candidate_report": rel(RUNS / "candidate" / "timing_full.rpt"),
    }, WD).run()
    results["sta"] = {**summarize(sta_result), "timing": sta_result.get("timing")}

    constraint_clean = ConstraintWorker({
        "task_id": "aes-constraint-clean",
        "candidate_sdc": rel(AES / "constraints" / "baseline.sdc"),
    }, WD).run()
    results["constraint_clean"] = summarize(constraint_clean)
    results["constraint_diff"] = summarize(ConstraintWorker({
        "task_id": "aes-constraint-diff",
        "baseline_sdc": rel(AES / "constraints" / "baseline.sdc"),
        "candidate_sdc": rel(AES / "constraints" / "tight.sdc"),
    }, WD).run())

    eco_result = ECOWorker({
        "task_id": "aes-eco",
        "baseline_manifest": rel(RUNS / "baseline" / "manifest.json"),
        "candidate_manifest": rel(RUNS / "candidate" / "manifest.json"),
    }, WD).run()
    results["eco"] = {**summarize(eco_result), "rerun_plan": eco_result.get("rerun_plan")}

    results["power"] = summarize(PowerWorker({
        "task_id": "aes-power",
        "power_report": rel(RUNS / "candidate" / "power_opensta.rpt"),
        "baseline_power_report": rel(RUNS / "baseline" / "power_opensta.rpt"),
    }, WD).run())

    # PnR: baseline routed log (candidate ECO is constraint-only, same placed
    # netlist; PnR agent analyzes the real baseline pnr_v3.log: CTS + global +
    # detailed route completed with 0 violations, see docs/AES128_PROOF.md §6).
    results["pnr"] = summarize(PnRWorker({
        "task_id": "aes-pnr",
        "candidate_log": rel(RUNS / "baseline" / "pnr_v3.log"),
    }, WD).run())

    drc = RUNS / "baseline" / "pnr_v3.drc.rpt"
    if drc.exists():
        results["pv"] = summarize(PhysVerifWorker({
            "task_id": "aes-pv",
            "drc_report": rel(drc),
            "today": "2026-12-14",
        }, WD).run())
    else:
        results["pv"] = {"status": "insufficient_evidence", "verdict": "inconclusive",
                         "findings": [], "summary": {"total_findings": 0,
                         "overall_verdict": "inconclusive", "verdict": "inconclusive",
                         "highest_severity": "none"},
                         "note": "detailed-route DRC report not produced (see docs/AES128_PROOF.md §6)"}

    # DFT: real OpenROAD scan-insertion log on AES itself (flow/run_scan_aes.sh).
    scan_log = RUNS / "baseline" / "scan_aes.log"
    if scan_log.exists():
        results["dft"] = summarize(DFTWorker({
            "task_id": "aes-dft",
            "scan_report": rel(scan_log),
        }, WD).run())
    else:
        results["dft"] = {"status": "insufficient_evidence", "verdict": "inconclusive",
                          "findings": [], "summary": {"total_findings": 0,
                          "overall_verdict": "inconclusive", "verdict": "inconclusive",
                          "highest_severity": "none"},
                          "note": "scan-insertion log not produced (see flow/run_scan_aes.sh)"}

    # LEC: real Yosys-equivalence report from the ALU demo (examples/lec_dft_demo).
    lec_report = ROOT / "examples" / "lec_dft_demo" / "out" / "lec_report.txt"
    if lec_report.exists():
        results["lec"] = summarize(LECWorker({
            "task_id": "aes-lec",
            "lec_report": rel(lec_report),
        }, WD).run())
    else:
        results["lec"] = {"status": "insufficient_evidence", "verdict": "inconclusive",
                          "findings": [], "summary": {"total_findings": 0,
                          "overall_verdict": "inconclusive", "verdict": "inconclusive",
                          "highest_severity": "none"},
                          "note": "LEC report not produced (see examples/lec_dft_demo)"}

    bundles = []
    worker_ids = {"synthesis": "synthesis-regression-agent", "sta": "sta-closure-agent",
                  "constraint_clean": "constraint-intent-agent", "pv": "physical-verification-agent"}
    for key in ("synthesis", "sta", "constraint_clean", "pv"):
        entry = results[key]
        bundles.append({"worker_id": worker_ids[key], "status": entry["status"],
                        "summary": entry["summary"]})
    signoff = SignoffWorker({"task_id": "aes-signoff", "evidence_bundles": bundles}, WD).run()
    results["signoff"] = {**summarize(signoff),
                          "signoff_checklist": signoff.get("signoff_checklist"),
                          "required_checks": signoff.get("required_checks")}

    metrics = json.loads((RUNS / "real_metrics.json").read_text(encoding="utf-8"))
    payload = {"real_metrics": metrics, "agent_results": results}
    out = AES / "proof_results.json"
    out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")

    print(f"{'agent':<18} {'status':<22} {'verdict':<24} findings")
    for name, res in results.items():
        print(f"{name:<18} {str(res['status']):<22} {str(res['verdict']):<24} {len(res['findings'])}")
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
