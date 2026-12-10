#!/usr/bin/env python3
"""PnR Mission Control Agent — deterministic place-and-route run analysis.

Parses OpenROAD-style PnR logs (design area, utilization, routed wirelength,
worst slack, DRC violations) for candidate vs baseline runs and flags
congestion/utilization/timing risks with the metrics that prove them.

Task keys: candidate_log (required), baseline_log (optional).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, parse_pnr_log  # noqa: E402


class PnRMissionControlAgent(DeterministicAgent):
    agent_id = "pnr-mission-control"
    agent_name = "PnR Mission Control"

    def run(self):
        cand_text, _ = self.artifact_text("candidate_log", "pnr_log", "log_path")
        if cand_text is None:
            return self.abstain("Candidate PnR log not found",
                                missing=["candidate_log"],
                                recommendation="Provide the OpenROAD PnR log for the candidate run")
        cand = parse_pnr_log(cand_text)
        if not any(v is not None for v in cand.values()):
            return self.abstain("No PnR metrics could be parsed from the candidate log",
                                recommendation="Check log format (design area/utilization/wirelength lines)")

        findings = []
        util = cand.get("utilization_pct")
        if util is not None:
            if util > 85:
                findings.append(make_finding(
                    "utilization_critical", "high",
                    f"Design utilization {util:.1f}% exceeds 85% — congestion/DRC risk is high",
                    evidence={"utilization_pct": util}, confidence=0.9))
            elif util > 75:
                findings.append(make_finding(
                    "utilization_high", "medium",
                    f"Design utilization {util:.1f}% is above 75% — routing margin is thin",
                    evidence={"utilization_pct": util}, confidence=0.85))
        if cand.get("worst_slack") is not None and cand["worst_slack"] < 0:
            findings.append(make_finding(
                "post_route_timing_violation", "high",
                f"Post-route worst slack is {cand['worst_slack']:.3f} (negative)",
                evidence={"worst_slack": cand["worst_slack"]}, confidence=0.9))
        if cand.get("drc_violations"):
            findings.append(make_finding(
                "post_route_drc", "high",
                f"PnR log reports {int(cand['drc_violations'])} DRC violation(s) after routing",
                evidence={"drc_violations": cand["drc_violations"]}, confidence=0.9))

        regressions = 0
        base_text, _ = self.artifact_text("baseline_log")
        if base_text:
            base = parse_pnr_log(base_text)
            bw, cw = base.get("routed_wirelength"), cand.get("routed_wirelength")
            if bw and cw and cw > bw * 1.10:
                growth = (cw - bw) / bw * 100
                regressions = 1
                findings.append(make_finding(
                    "wirelength_growth", "high" if growth > 25 else "medium",
                    f"Routed wirelength grew {growth:.1f}% vs baseline ({bw:.0f} -> {cw:.0f})",
                    evidence={"baseline_wirelength": bw, "candidate_wirelength": cw,
                              "growth_pct": round(growth, 2)},
                    confidence=0.9))
            bu, cu = base.get("utilization_pct"), cand.get("utilization_pct")
            if bu is not None and cu is not None and cu > bu + 5:
                regressions = 1
                findings.append(make_finding(
                    "utilization_growth", "medium",
                    f"Utilization grew {bu:.1f}% -> {cu:.1f}% vs baseline",
                    evidence={"baseline_utilization_pct": bu, "candidate_utilization_pct": cu},
                    confidence=0.85))

        if regressions:
            verdict = "regression_detected"
        elif any(f["severity"] == "high" for f in findings):
            verdict = "issues_found"
        elif findings:
            verdict = "clean_with_warnings"
        else:
            verdict = "pnr_clean"

        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f["message"], "owner": "physical_design_engineer", "priority": "high"}
                     for f in findings if f["severity"] == "high"],
            confidence_value=0.85,
            confidence_basis="Parsed PnR log metrics (utilization/wirelength/slack/DRC)",
            regressions_detected=regressions,
            extra={"pnr_metrics": cand},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(PnRMissionControlAgent))
