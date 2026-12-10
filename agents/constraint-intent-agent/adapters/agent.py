#!/usr/bin/env python3
"""Constraint Intent Agent — deterministic SDC audit.

Parses SDC into the canonical ConstraintSet and checks objective rules:
clocks defined with periods, generated-clock divisors, input/output delay
coverage, exception references to undefined clocks, clock-group sanity,
multicycle sanity. With a baseline SDC it also diffs clock periods and
removed clocks. Catches problems *before* STA spends compute on them.

Task keys: sdc_path / candidate_sdc (required), baseline_sdc (optional).
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import build_result, make_finding, parse_sdc  # noqa: E402


def _group_names(raw):
    names = []
    for grp in re.findall(r"\{([^}]*)\}", raw):
        names.extend(grp.split())
    return [n for n in names if n.upper() not in ("-",)]


class ConstraintIntentAgent(DeterministicAgent):
    agent_id = "constraint-intent-agent"
    agent_name = "Constraint Intent Agent"

    def run(self):
        text, _ = self.artifact_text("candidate_sdc", "sdc_path", "sdc")
        if text is None or not text.strip():
            return self.abstain(
                "Candidate SDC not found or empty",
                missing=["candidate_sdc"],
                recommendation="Provide the SDC file to audit",
            )
        cs = parse_sdc(text)
        findings = []

        clocks = cs["clocks"]
        names = [c["name"] for c in clocks if c["name"]]
        if not clocks:
            findings.append(make_finding(
                "missing_clocks", "critical",
                "No create_clock commands found in SDC — STA has nothing to analyze against",
                evidence={"other_commands": len(cs["other_commands"])}, confidence=0.95))
        for c in clocks:
            if c["period"] is None:
                findings.append(make_finding(
                    "clock_without_period", "high",
                    f"Clock '{c['name']}' has no -period (unconstrained)",
                    evidence={"clock": c["name"]}, confidence=0.9))
            if not c["source"]:
                findings.append(make_finding(
                    "clock_without_source", "medium",
                    f"Clock '{c['name']}' has no [get_ports]/[get_pins] source",
                    evidence={"clock": c["name"]}, confidence=0.8))
        dupes = sorted({n for n in names if names.count(n) > 1})
        for n in dupes:
            findings.append(make_finding(
                "duplicate_clock", "medium",
                f"Clock '{n}' is defined more than once",
                evidence={"clock": n}, confidence=0.85))

        defined = set(names) | {g["name"] for g in cs["generated_clocks"] if g["name"]}
        for g in cs["generated_clocks"]:
            if g["divide_by"] is None and g["multiply_by"] is None:
                findings.append(make_finding(
                    "generated_clock_no_divider", "medium",
                    f"Generated clock '{g['name']}' has neither -divide_by nor -multiply_by",
                    evidence={"generated_clock": g["name"]}, confidence=0.8))

        if clocks and not cs["input_delays"]:
            findings.append(make_finding(
                "no_input_delays", "medium",
                "Clocks are defined but there are no set_input_delay commands — input timing is unconstrained",
                evidence={"clocks": sorted(defined)}, confidence=0.85))
        if clocks and not cs["output_delays"]:
            findings.append(make_finding(
                "no_output_delays", "medium",
                "Clocks are defined but there are no set_output_delay commands — output timing is unconstrained",
                evidence={"clocks": sorted(defined)}, confidence=0.85))

        for fp in cs["false_paths"]:
            refs = [r for r in (fp.get("from"), fp.get("to")) if r and r in defined]
            # A false path naming a *clock* that does not exist is suspicious;
            # naming pins/instances is normal, so only flag bare clock-like refs.
            for ref in (fp.get("from"), fp.get("to")):
                if ref and ref not in defined and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", ref) \
                        and any(ref.lower() in d.lower() for d in defined):
                    findings.append(make_finding(
                        "false_path_unknown_clock", "high",
                        f"False path references undefined clock-like name '{ref}'",
                        evidence={"reference": ref, "defined_clocks": sorted(defined)},
                        confidence=0.7))

        for grp in cs["clock_groups"]:
            unknown = [n for n in _group_names(grp["raw"]) if n not in defined]
            for n in unknown:
                findings.append(make_finding(
                    "clock_group_unknown", "high",
                    f"set_clock_groups references undefined clock '{n}'",
                    evidence={"reference": n, "defined_clocks": sorted(defined)},
                    confidence=0.85))

        for mc in cs["multicycle_paths"]:
            if mc["value"] is None:
                findings.append(make_finding(
                    "multicycle_no_value", "medium",
                    "set_multicycle_path without a numeric value could not be verified",
                    evidence={"raw_from": mc.get("from"), "raw_to": mc.get("to")},
                    confidence=0.7))

        # Baseline diff: period changes and removed clocks.
        base_text, _ = self.artifact_text("baseline_sdc")
        if base_text:
            base_cs = parse_sdc(base_text)
            base_periods = {c["name"]: c["period"] for c in base_cs["clocks"] if c["name"]}
            cand_periods = {c["name"]: c["period"] for c in clocks if c["name"]}
            for name, newp in cand_periods.items():
                oldp = base_periods.get(name)
                if oldp is not None and newp is not None and abs(newp - oldp) > 1e-9:
                    findings.append(make_finding(
                        "clock_period_changed", "high",
                        f"Clock '{name}' period changed {oldp} -> {newp} ns vs baseline",
                        evidence={"clock": name, "baseline_period": oldp, "candidate_period": newp},
                        confidence=0.95))
            for name in sorted(set(base_periods) - set(cand_periods)):
                findings.append(make_finding(
                    "clock_removed", "critical",
                    f"Clock '{name}' present in baseline SDC is missing in candidate",
                    evidence={"clock": name}, confidence=0.95))

        severities = {f["severity"] for f in findings}
        if severities & {"critical", "high"}:
            verdict = "issues_found"
        elif findings:
            verdict = "clean_with_warnings"
        else:
            verdict = "clean"

        actions = [
            {"action": f["message"], "owner": "design_engineer", "priority": "high"}
            for f in findings if f["severity"] in ("critical", "high")
        ]
        return build_result(
            self.task_id, verdict, findings,
            actions=actions,
            confidence_value=0.9,
            confidence_basis=(f"Parsed {len(clocks)} clock(s), {len(cs['false_paths'])} false path(s), "
                              f"{len(cs['multicycle_paths'])} multicycle(s) from SDC"),
            extra={"constraint_set_summary": {
                "clocks": names,
                "generated_clocks": [g["name"] for g in cs["generated_clocks"] if g["name"]],
                "input_delays": len(cs["input_delays"]),
                "output_delays": len(cs["output_delays"]),
                "false_paths": len(cs["false_paths"]),
                "multicycle_paths": len(cs["multicycle_paths"]),
            }},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(ConstraintIntentAgent))
