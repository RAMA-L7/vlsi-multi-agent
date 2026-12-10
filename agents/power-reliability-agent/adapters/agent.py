#!/usr/bin/env python3
"""Power Integrity & Reliability Agent — deterministic power/IR/EM analysis.

Parses synthesis-style power reports (internal/switching/leakage/total) and
optional IR-drop/EM summaries. Flags power growth vs baseline, leakage
dominance, IR drop beyond the budgeted % of Vdd, and EM violations.

Task keys: power_report (required), baseline_power_report (optional),
ir_report (optional), max_ir_drop_pct (optional, default 10).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import (  # noqa: E402
    build_result,
    make_finding,
    parse_ir_report,
    parse_power_report,
)


class PowerIntegrityAgent(DeterministicAgent):
    agent_id = "power-integrity-agent"
    agent_name = "Power Integrity Agent"

    def run(self):
        text, _ = self.artifact_text("power_report", "report_path")
        ir_text, _ = self.artifact_text("ir_report")
        if text is None and ir_text is None:
            return self.abstain("No power or IR report found",
                                missing=["power_report and/or ir_report"],
                                recommendation="Provide the power report (and IR/EM summary if available)")
        power = parse_power_report(text) if text else {}
        ir = parse_ir_report(ir_text) if ir_text else {"max_drop_mv": None, "max_drop_pct": None, "em_violations": 0}
        if power.get("total_power_mw") is None and ir.get("max_drop_pct") is None and not ir.get("em_violations"):
            return self.abstain("No power/IR metrics could be parsed",
                                recommendation="Check report format (Total Power: X mW lines)")

        findings = []
        regressions = 0
        total = power.get("total_power_mw")
        leak = power.get("leakage")
        if total and leak is not None and total > 0 and leak / total > 0.30:
            findings.append(make_finding(
                "leakage_dominant", "medium",
                f"Leakage is {leak/total*100:.1f}% of total power ({leak} of {total} mW)",
                evidence={"leakage_mw": leak, "total_mw": total,
                          "leakage_share_pct": round(leak/total*100, 2)},
                confidence=0.9))

        base_text, _ = self.artifact_text("baseline_power_report")
        if base_text and total:
            base_total = parse_power_report(base_text).get("total_power_mw")
            if base_total:
                growth = (total - base_total) / base_total * 100
                if growth > 10:
                    regressions = 1
                    findings.append(make_finding(
                        "power_regression", "high",
                        f"Total power grew {growth:.1f}% vs baseline ({base_total} -> {total} mW)",
                        evidence={"baseline_total_mw": base_total, "candidate_total_mw": total,
                                  "growth_pct": round(growth, 2)},
                        confidence=0.95))
                elif growth > 5:
                    findings.append(make_finding(
                        "power_growth", "medium",
                        f"Total power grew {growth:.1f}% vs baseline ({base_total} -> {total} mW)",
                        evidence={"baseline_total_mw": base_total, "candidate_total_mw": total,
                                  "growth_pct": round(growth, 2)},
                        confidence=0.9))

        max_drop_pct = self.task.get("max_ir_drop_pct",
                                     self.threshold("power", "max_ir_drop_pct_of_vdd", 10))
        if ir.get("max_drop_pct") is not None and ir["max_drop_pct"] > max_drop_pct:
            regressions = 1
            findings.append(make_finding(
                "ir_drop_excessive", "high",
                f"Max IR drop {ir['max_drop_pct']}% of Vdd exceeds budget {max_drop_pct}%",
                evidence={"max_drop_pct": ir["max_drop_pct"], "budget_pct": max_drop_pct,
                          "max_drop_mv": ir.get("max_drop_mv")},
                confidence=0.9))
        if ir.get("em_violations"):
            regressions = 1
            findings.append(make_finding(
                "em_violations", "high",
                f"{ir['em_violations']} EM violation(s) reported",
                evidence={"em_violations": ir["em_violations"]}, confidence=0.9))

        if regressions:
            verdict = "power_regression"
        elif findings:
            verdict = "clean_with_warnings"
        else:
            verdict = "power_clean"

        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f["message"], "owner": "power_engineer", "priority": "high"}
                     for f in findings if f["severity"] == "high"],
            confidence_value=0.9,
            confidence_basis="Parsed power/IR/EM report metrics deterministically",
            regressions_detected=regressions,
            extra={"power_summary": {**power, "ir": ir}},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(PowerIntegrityAgent))
