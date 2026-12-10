#!/usr/bin/env python3
"""Physical Verification Agent — deterministic DRC/LVS evidence analysis.

Normalizes DRC summaries (KLayout-style ERROR lines / Rule:...Count:...
summaries, Calibre/Pegasus-style summaries via the same canonical parser)
and LVS results (Netgen-style) into one violation list with waiver
governance: a violation is only "waived" with a matching waiver carrying
justification and owner (an expired waiver date, if given, is rejected).

Task keys: drc_report, lvs_report (at least one required),
waivers: [{rule, justification, owner, expires(YYYY-MM-DD)}],
today: optional ISO date for waiver-expiry checks (defaults to date.today()).
"""

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common"))
from engine import DeterministicAgent, main_for  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tool_adapters.canonical import (  # noqa: E402
    build_result,
    make_finding,
    parse_drc_report,
    parse_lvs_report,
)


class PhysicalVerificationAgent(DeterministicAgent):
    agent_id = "physical-verification-agent"
    agent_name = "Physical Verification Agent"

    def _waiver_status(self, rule, waivers, today):
        """Return (state, waiver) where state in valid/missing/invalid:<why>."""
        for w in waivers:
            if w.get("rule") != rule:
                continue
            if not (w.get("justification") or "").strip():
                return "invalid:no_justification", w
            if not (w.get("owner") or "").strip():
                return "invalid:no_owner", w
            exp = (w.get("expires") or "").strip()
            if exp and exp < today:
                return "invalid:expired", w
            return "valid", w
        return "missing", None

    def run(self):
        drc_text, _ = self.artifact_text("drc_report", "drc_path")
        lvs_text, _ = self.artifact_text("lvs_report", "lvs_path")
        if drc_text is None and lvs_text is None:
            return self.abstain(
                "No DRC or LVS report found",
                missing=["drc_report and/or lvs_report"],
                recommendation="Provide DRC and/or LVS summary reports",
            )
        today = self.task.get("today") or date.today().isoformat()
        waivers = self.task.get("waivers") or []
        findings = []
        unwaived_total = 0
        waived_total = 0

        if drc_text is not None:
            drc = parse_drc_report(drc_text)
            for v in drc["violations"]:
                state, w = self._waiver_status(v["rule"], waivers, today)
                ev = {"rule": v["rule"], "count": v["count"], "examples": v["examples"]}
                if state == "valid":
                    waived_total += v["count"]
                    findings.append(make_finding(
                        "drc_waived", "info",
                        f"DRC rule {v['rule']}: {v['count']} violation(s) covered by valid waiver ({w.get('owner')})",
                        evidence={**ev, "waiver_owner": w.get("owner")}, confidence=0.9))
                else:
                    unwaived_total += v["count"]
                    sev = "critical" if v["count"] >= 10 else "high"
                    suffix = "" if state == "missing" else f" (waiver {state.split(':')[1]})"
                    findings.append(make_finding(
                        "drc_violation", sev,
                        f"DRC rule {v['rule']}: {v['count']} unwaived violation(s){suffix}",
                        evidence={**ev, "waiver_state": state}, confidence=0.95))

        for w in waivers:
            if not (w.get("justification") or "").strip() or not (w.get("owner") or "").strip():
                findings.append(make_finding(
                    "invalid_waiver_record", "medium",
                    f"Waiver for rule '{w.get('rule')}' lacks justification/owner and cannot cover violations",
                    evidence={"rule": w.get("rule")}, confidence=0.9))

        lvs_verdict = "UNKNOWN"
        if lvs_text is not None:
            lvs = parse_lvs_report(lvs_text)
            lvs_verdict = lvs["result"]
            if lvs["result"] == "INCORRECT":
                for mm in lvs["mismatches"][:10]:
                    findings.append(make_finding(
                        "lvs_mismatch", "critical",
                        f"LVS mismatch: {mm}",
                        evidence={"mismatch": mm}, confidence=0.95))
                if not lvs["mismatches"]:
                    findings.append(make_finding(
                        "lvs_mismatch", "critical",
                        "LVS result INCORRECT (no mismatch detail parsed)",
                        evidence={}, confidence=0.9))
            elif lvs["result"] == "UNKNOWN":
                findings.append(make_finding(
                    "lvs_unparsed", "medium",
                    "LVS report provided but no CORRECT/INCORRECT result could be parsed",
                    evidence={}, confidence=0.6))

        if lvs_verdict == "INCORRECT" or unwaived_total > 0:
            verdict = "violations_found"
        elif waived_total > 0 and unwaived_total == 0:
            verdict = "clean_with_waivers"
        elif lvs_verdict == "UNKNOWN" and lvs_text is not None:
            verdict = "inconclusive"
        else:
            verdict = "pv_clean"

        actions = [
            {"action": f["message"], "owner": "physical_design_engineer", "priority": "high"}
            for f in findings if f["severity"] in ("critical", "high")
        ]
        return build_result(
            self.task_id, verdict, findings,
            actions=actions,
            confidence_value=0.9,
            confidence_basis=f"DRC unwaived={unwaived_total} waived={waived_total}; LVS={lvs_verdict}",
            extra={"pv_summary": {
                "drc_unwaived": unwaived_total,
                "drc_waived": waived_total,
                "lvs_result": lvs_verdict,
                "waivers_evaluated": len(waivers),
            }},
        )


if __name__ == "__main__":
    raise SystemExit(main_for(PhysicalVerificationAgent))
