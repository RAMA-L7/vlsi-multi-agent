#!/usr/bin/env python3
"""Signoff Evidence Agent — deterministic cross-stage tapeout evidence pack.

Assembles evidence bundles from the other agents (inline dicts or JSON file
paths in the task) into a checklist against the required stages. Missing
or failing stages are critical findings; a fully-passed checklist yields
``ready_for_review`` — never a tapeout signoff declaration (a human signs).

Task keys: evidence_bundles (required list), required_checks (optional;
defaults to synthesis/STA/constraint/PV). Bundle stage is its worker_id /
agent_id, verdict its summary.overall_verdict, status its status.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, resolve_path  # noqa: E402

DEFAULT_REQUIRED = [
    "synthesis-regression-agent",
    "sta-closure-agent",
    "constraint-intent-agent",
    "physical-verification-agent",
]

FAILING_VERDICTS = {
    "regression_detected", "violations_detected", "violations_found",
    "issues_found", "inequivalences_found", "coverage_below_target",
    "power_regression", "not_ready", "inconclusive", "chains_broken",
    "contaminated",
}


class SignoffEvidenceAgent(DeterministicAgent):
    agent_id = "signoff-evidence-agent"
    agent_name = "Signoff Evidence Agent"

    def _load_bundles(self):
        raw = self.task.get("evidence_bundles") or []
        bundles = []
        for item in raw:
            if isinstance(item, dict):
                bundles.append(item)
            elif isinstance(item, str):
                p = resolve_path(self.work_dir, item)
                if p and p.exists():
                    try:
                        bundles.append(json.loads(p.read_text(encoding="utf-8")))
                    except Exception:
                        continue
        return bundles

    @staticmethod
    def _stage_of(bundle):
        return (bundle.get("worker_id") or bundle.get("agent_id")
                or bundle.get("orchestrated_by") or bundle.get("stage"))

    @staticmethod
    def _verdict_of(bundle):
        summary = bundle.get("summary") or {}
        return summary.get("overall_verdict") or summary.get("verdict")

    def run(self):
        bundles = self._load_bundles()
        if not bundles:
            return self.abstain(
                "No evidence bundles supplied — nothing to assemble into a signoff pack",
                missing=["evidence_bundles"],
                recommendation="Run the stage agents first and pass their result dicts/paths",
            )
        required = self.task.get("required_checks") or DEFAULT_REQUIRED
        by_stage = {}
        for b in bundles:
            stage = self._stage_of(b)
            if stage:
                by_stage[stage] = b

        findings = []
        checklist = []
        failing = 0
        for stage in required:
            bundle = by_stage.get(stage)
            if bundle is None:
                failing += 1
                checklist.append({"stage": stage, "present": False, "verdict": None})
                findings.append(make_finding(
                    "signoff_evidence_missing", "critical",
                    f"No evidence bundle present for required stage '{stage}'",
                    evidence={"stage": stage}, confidence=0.95))
                continue
            verdict = self._verdict_of(bundle)
            status = bundle.get("status")
            passed = status == "completed" and verdict not in FAILING_VERDICTS and verdict is not None
            checklist.append({"stage": stage, "present": True, "verdict": verdict,
                              "status": status, "passed": passed})
            if not passed:
                failing += 1
                findings.append(make_finding(
                    "signoff_stage_failing", "critical",
                    f"Stage '{stage}' did not pass (status={status}, verdict={verdict})",
                    evidence={"stage": stage, "status": status, "verdict": verdict},
                    confidence=0.9))

        # Extra stages present but not required are recorded, not judged.
        extra_stages = sorted(set(by_stage) - set(required))

        verdict = "ready_for_review" if failing == 0 else "not_ready"
        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f["message"], "owner": "design_lead", "priority": "high"}
                     for f in findings],
            risks=["This pack is advisory: tapeout signoff remains a human decision"]
            if verdict == "ready_for_review" else [],
            confidence_value=0.9,
            confidence_basis=f"{len(required) - failing}/{len(required)} required stages present and passing",
            regressions_detected=failing,
            extra={"signoff_checklist": checklist, "extra_stages": extra_stages,
                   "required_checks": list(required)},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(SignoffEvidenceAgent))
