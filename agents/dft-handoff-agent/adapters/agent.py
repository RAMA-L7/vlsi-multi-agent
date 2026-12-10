#!/usr/bin/env python3
"""DFT Handoff Agent — deterministic scan/DFT report analysis.

Parses scan-chain reports (chain lengths, unconnected/broken chains) and
fault coverage, comparing coverage against the target (task
``target_coverage_pct``, default 90%). Broken chains are high severity:
they silently degrade ATPG coverage and debug visibility.

Task keys: scan_report (required), target_coverage_pct (optional).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, parse_scan_report  # noqa: E402


class DFTHandoffAgent(DeterministicAgent):
    agent_id = "dft-handoff-agent"
    agent_name = "DFT Handoff Agent"

    def run(self):
        text, _ = self.artifact_text("scan_report", "dft_report", "report_path")
        if text is None:
            return self.abstain("Scan/DFT report not found",
                                missing=["scan_report"],
                                recommendation="Provide the scan chain / fault coverage report")
        scan = parse_scan_report(text)
        if not scan["chains"] and scan["coverage_pct"] is None and not scan["unconnected"]:
            return self.abstain("No scan chains or coverage could be parsed from the report",
                                recommendation="Check report format (Chain <name>: length <n>, coverage %)")

        target = self.task.get("target_coverage_pct",
                               self.threshold("dft", "target_coverage_pct", 90))
        findings = []
        for line in scan["unconnected"]:
            findings.append(make_finding(
                "scan_chain_broken", "high",
                f"Scan chain problem: {line}",
                evidence={"line": line}, confidence=0.9))
        for ch in scan["chains"]:
            if ch["length"] <= 0:
                findings.append(make_finding(
                    "empty_scan_chain", "high",
                    f"Scan chain '{ch['name']}' has length 0",
                    evidence={"chain": ch["name"], "length": ch["length"]}, confidence=0.95))

        cov = scan["coverage_pct"]
        if cov is not None and cov < target:
            findings.append(make_finding(
                "coverage_below_target", "high",
                f"Fault coverage {cov:.1f}% is below target {target}%",
                evidence={"coverage_pct": cov, "target_pct": target}, confidence=0.95))
        elif cov is None:
            findings.append(make_finding(
                "coverage_missing", "medium",
                "No fault coverage figure could be parsed from the DFT report",
                evidence={"target_pct": target}, confidence=0.7))

        if scan["unconnected"] or any(c["length"] <= 0 for c in scan["chains"]):
            verdict = "chains_broken"
        elif cov is not None and cov < target:
            verdict = "coverage_below_target"
        elif findings:
            verdict = "clean_with_warnings"
        else:
            verdict = "dft_clean"

        return build_result(
            self.task_id, verdict, findings,
            actions=[{"action": f["message"], "owner": "dft_engineer", "priority": "high"}
                     for f in findings if f["severity"] == "high"],
            confidence_value=0.9,
            confidence_basis=f"Parsed {len(scan['chains'])} scan chain(s), coverage={cov}%",
            extra={"dft_summary": {"chains": scan["chains"], "coverage_pct": cov,
                                   "target_pct": target}},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(DFTHandoffAgent))
