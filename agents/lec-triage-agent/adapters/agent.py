#!/usr/bin/env python3
"""LEC Triage Agent — deterministic equivalence-check result analysis.

Parses LEC reports (per-point Equivalent/Inequivalent/Abort results and
summary counts). Every inequivalent point is critical and blocks the
synthesis-vs-RTL trust chain; aborted points make the result inconclusive
rather than clean.

Task keys: lec_report (required).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, parse_lec_report  # noqa: E402


class LECTriageAgent(DeterministicAgent):
    agent_id = "lec-triage-agent"
    agent_name = "LEC Triage Agent"

    def run(self):
        text, _ = self.artifact_text("lec_report", "report_path")
        if text is None:
            return self.abstain("LEC report not found",
                                missing=["lec_report"],
                                recommendation="Provide the equivalence-check report")
        lec = parse_lec_report(text)
        if lec["equivalent"] == 0 and not lec["inequivalent"] and not lec["aborted"]:
            return self.abstain("No equivalence points could be parsed from the LEC report",
                                recommendation="Check report format (Point <name>: Equivalent|Inequivalent|Abort)")

        findings = []
        for name in lec["inequivalent"]:
            findings.append(make_finding(
                "lec_inequivalent", "critical",
                f"Point '{name}' is INEQUIVALENT between RTL and synthesized netlist",
                evidence={"point": name}, confidence=0.95))
        for name in lec["aborted"]:
            findings.append(make_finding(
                "lec_aborted", "medium",
                f"Point '{name}' aborted — equivalence not proven for this point",
                evidence={"point": name}, confidence=0.85))

        if lec["inequivalent"]:
            verdict = "inequivalences_found"
        elif lec["aborted"]:
            verdict = "inconclusive"
        else:
            verdict = "equivalent_clean"

        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f["message"], "owner": "design_engineer", "priority": "high"}
                     for f in findings if f["severity"] == "critical"],
            risks=[f"{len(lec['aborted'])} point(s) aborted — equivalence incomplete"]
                  if lec["aborted"] else [],
            confidence_value=0.9 if not lec["aborted"] else 0.6,
            confidence_basis=(f"Equivalent={lec['equivalent']} Inequivalent={len(lec['inequivalent'])} "
                              f"Aborted={len(lec['aborted'])}"),
            extra={"lec_summary": {"equivalent": lec["equivalent"],
                                   "inequivalent": lec["inequivalent"],
                                   "aborted": lec["aborted"]}},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(LECTriageAgent))
