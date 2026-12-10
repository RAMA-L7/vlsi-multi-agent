#!/usr/bin/env python3
"""STA Closure Agent — deterministic timing analysis.

Parses OpenSTA / PrimeTime / Tempus path reports into the canonical
TimingPaths model, clusters violating paths by (path_group, endpoint),
ranks a closure queue (worst slack x path count), and — when a baseline
report is supplied — attributes WNS/TNS movement to the change.

Task keys: candidate_report (required), baseline_report (optional),
candidate_sdc (optional, for path-group sanity annotation).
"""

import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import (  # noqa: E402
    build_result,
    make_finding,
    parse_sdc,
    parse_timing_report,
)


class STAClosureAgent(DeterministicAgent):
    agent_id = "sta-closure-agent"
    agent_name = "STA Closure Agent"

    def run(self):
        cand_text, _ = self.artifact_text("candidate_report", "timing_report", "report_path")
        if cand_text is None:
            return self.abstain(
                "Candidate timing report not found or unreadable",
                missing=["candidate_report"],
                recommendation="Provide a timing path report (OpenSTA/PrimeTime/Tempus format)",
            )
        cand = parse_timing_report(cand_text)
        if not cand["paths"] and cand["wns"] is None:
            return self.abstain(
                "No timing paths could be parsed from the candidate report",
                missing=["parsable timing paths"],
                recommendation="Check report format (Startpoint/Endpoint/Path Group/slack blocks)",
            )

        findings = []
        clusters = defaultdict(list)
        for p in cand["paths"]:
            if p["violated"]:
                clusters[(p["path_group"] or "?", p["endpoint"] or "?")].append(p)
        ranked = sorted(
            clusters.items(),
            key=lambda kv: min(p["slack"] for p in kv[1]),
        )
        for (group, endpoint), ps in ranked:
            worst = min(p["slack"] for p in ps)
            starts = sorted({p["startpoint"] for p in ps if p["startpoint"]})
            findings.append(make_finding(
                "timing_violation_cluster",
                "critical" if worst <= -0.5 else "high",
                f"{len(ps)} violating path(s) into {endpoint} [{group}], worst slack {worst:.3f}",
                evidence={"path_group": group, "endpoint": endpoint,
                          "violating_paths": len(ps), "worst_slack": worst,
                          "startpoints": starts[:5]},
                confidence=0.95,
            ))

        # Optional SDC sanity: path groups that are not defined clocks.
        sdc_text, _ = self.artifact_text("candidate_sdc", "sdc_path")
        if sdc_text:
            clock_names = {c["name"] for c in parse_sdc(sdc_text)["clocks"] if c["name"]}
            groups = {p["path_group"] for p in cand["paths"] if p["path_group"]}
            unknown = sorted(groups - clock_names)
            for g in unknown:
                findings.append(make_finding(
                    "unknown_path_group", "medium",
                    f"Path group '{g}' in timing report is not a clock defined in the SDC",
                    evidence={"path_group": g, "defined_clocks": sorted(clock_names)},
                    confidence=0.8,
                ))

        base_text, _ = self.artifact_text("baseline_report", "baseline_timing_report")
        regressions = 0
        improvements = 0
        if base_text:
            base = parse_timing_report(base_text)
            d_wns = (cand["wns"] or 0) - (base["wns"] or 0)
            if cand["wns"] is not None and base["wns"] is not None and d_wns < -0.02:
                verdict = "regression_detected"
                regressions = 1
                findings.append(make_finding(
                    "wns_regression", "high",
                    f"WNS degraded by {-d_wns:.3f} ({base['wns']:.3f} -> {cand['wns']:.3f})",
                    evidence={"baseline_wns": base["wns"], "candidate_wns": cand["wns"],
                              "wns_delta": round(d_wns, 4),
                              "baseline_violated": base["violated_count"],
                              "candidate_violated": cand["violated_count"]},
                    confidence=0.95,
                ))
            elif cand["wns"] is not None and base["wns"] is not None and d_wns > 0.02:
                verdict = "improvement_detected"
                improvements = 1
            elif cand["violated_count"] > base["violated_count"]:
                verdict = "regression_detected"
                regressions = 1
            else:
                verdict = "no_significant_change"
        else:
            verdict = "violations_detected" if cand["violated_count"] else "timing_clean"

        actions = [
            {"action": f["message"] + " — fix this cluster first",
             "owner": "timing_engineer", "priority": "high"}
            for f in findings if f["type"] == "timing_violation_cluster"
        ][:5]

        return build_result(
            self.task_id, verdict, findings,
            actions=actions,
            confidence_value=0.9,
            confidence_basis=f"Parsed {cand['total_paths']} path(s), {cand['violated_count']} violated",
            regressions_detected=regressions,
            improvements_detected=improvements,
            extra={"timing": {"wns": cand["wns"], "tns": cand["tns"],
                              "violated_count": cand["violated_count"],
                              "total_paths": cand["total_paths"],
                              "closure_queue": [
                                  {"path_group": g, "endpoint": e,
                                   "worst_slack": min(p["slack"] for p in ps),
                                   "violating_paths": len(ps)}
                                  for (g, e), ps in ranked
                              ]}},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(STAClosureAgent))
