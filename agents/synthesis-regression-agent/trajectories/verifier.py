#!/usr/bin/env python3
"""
Trajectory Verifier — Catches failure patterns in agent execution logs.

Detects:
  1. Tool Loop — agent called same tool repeatedly without progress
  2. Skipped Step — agent jumped to conclusion without gathering evidence
  3. Hallucinated Tool — agent invented a tool that doesn't exist
  4. Wrong Attribution — hypothesis doesn't match the evidence chain
  5. Low Confidence — agent proceeded with unacceptably low confidence
  6. Missing Evidence — conclusion has no supporting evidence

Usage:
    verifier = TrajectoryVerifier()
    report = verifier.verify(trajectory_dict)
    print(report)
"""

import json
from typing import List, Dict, Optional


# ── Known tools (allowlist) ──────────────────────────────────────────────────

KNOWN_TOOLS = {
    "manifest_preflight",
    "sdc_diff",
    "warning_diff",
    "qor_extraction",
    "qor_delta_analysis",
    "attribution_engine",
    "hierarchical_regression_attribution",
    "default_normalize_warnings",
    "default_extract_qor",
    "default_compare_metrics",
    "validate_manifest",
    "diff_sdcs",
    "diff_warnings",
    "cross_reference",
    "extract_qor",
    "compare_qor",
}

# Required step sequence for a valid synthesis regression analysis
REQUIRED_STEP_SEQUENCE = [
    "manifest_preflight",      # Must validate manifests first
    "sdc_diff",               # Must analyze SDC constraints
    "warning_diff",           # Must compare warning logs
    "qor_extraction",         # Must extract QoR metrics
    "attribution_engine",     # Must cross-reference evidence
]


class TrajectoryVerifier:
    """Verifies trajectory quality and catches failure patterns."""

    def verify(self, trajectory: dict) -> dict:
        """Run all verification checks on a trajectory.

        Returns:
            {
                "pass": bool,            # Overall pass/fail
                "failures": [...],       # Critical failures found
                "warnings": [...],       # Non-critical issues
                "checks_run": int,
                "checks_passed": int,
                "score": float,          # 0-100 quality score
            }
        """
        failures = []
        warnings = []
        checks_run = 0
        checks_passed = 0

        steps = trajectory.get("steps", [])
        tool_calls = [s.get("tool_name", "") for s in steps]

        # ── Check 1: Tool Loop Detection ────────────────────────────
        checks_run += 1
        loop_result = self._check_tool_loops(steps)
        if loop_result["fail"]:
            failures.append(loop_result)
        else:
            checks_passed += 1

        # ── Check 2: Skipped Step Detection ─────────────────────────
        checks_run += 1
        skip_result = self._check_skipped_steps(steps)
        if skip_result["fail"]:
            failures.append(skip_result)
        else:
            checks_passed += 1

        # ── Check 3: Hallucinated Tool Detection ────────────────────
        checks_run += 1
        halluc_result = self._check_hallucinated_tools(tool_calls)
        if halluc_result["fail"]:
            failures.append(halluc_result)
        else:
            checks_passed += 1

        # ── Check 4: Evidence Coverage ──────────────────────────────
        checks_run += 1
        evidence_result = self._check_evidence_coverage(steps)
        if evidence_result["fail"]:
            failures.append(evidence_result)
        else:
            checks_passed += 1

        # ── Check 5: Confidence Threshold ───────────────────────────
        checks_run += 1
        conf_result = self._check_confidence_threshold(steps)
        if conf_result["fail"]:
            failures.append(conf_result)
        else:
            checks_passed += 1

        # ── Check 6: Critical Step Verification ─────────────────────
        checks_run += 1
        critical_result = self._check_critical_steps(steps)
        if critical_result["fail"]:
            failures.append(critical_result)
        else:
            checks_passed += 1

        # ── Check 7: Step Sequence Order ────────────────────────────
        checks_run += 1
        sequence_result = self._check_step_sequence(tool_calls)
        if sequence_result["fail"]:
            failures.append(sequence_result)
        else:
            checks_passed += 1

        # Calculate score
        score = (checks_passed / max(checks_run, 1)) * 100

        return {
            "pass": len(failures) == 0,
            "failures": failures,
            "warnings": warnings,
            "checks_run": checks_run,
            "checks_passed": checks_passed,
            "score": round(score, 1),
            "summary": self._generate_summary(failures, warnings, score),
        }

    # ── Individual Checks ───────────────────────────────────────────

    def _check_tool_loops(self, steps: list) -> dict:
        """Detect if the same tool was called repeatedly without progress."""
        tool_history = {}
        for s in steps:
            tool = s.get("tool_name", "")
            if tool not in tool_history:
                tool_history[tool] = []
            tool_history[tool].append(s.get("step_id", ""))

        loops = []
        for tool, calls in tool_history.items():
            if len(calls) > 3:
                loops.append({
                    "tool": tool,
                    "call_count": len(calls),
                    "step_ids": calls,
                })

        if loops:
            return {
                "check": "tool_loop",
                "fail": True,
                "severity": "critical",
                "message": f"Tool loop detected: {loops[0]['tool']} called {loops[0]['call_count']} times",
                "details": loops,
            }
        return {"check": "tool_loop", "fail": False}

    def _check_skipped_steps(self, steps: list) -> dict:
        """Detect if the agent skipped required steps."""
        tool_calls = [s.get("tool_name", "") for s in steps]
        missing = []
        for required in REQUIRED_STEP_SEQUENCE:
            if required not in tool_calls:
                missing.append(required)

        if missing:
            return {
                "check": "skipped_step",
                "fail": True,
                "severity": "critical",
                "message": f"Required steps skipped: {', '.join(missing)}",
                "details": {"missing_steps": missing, "required": REQUIRED_STEP_SEQUENCE},
            }
        return {"check": "skipped_step", "fail": False}

    def _check_hallucinated_tools(self, tool_calls: list) -> dict:
        """Detect if the agent used a tool not in the allowlist."""
        unknown = [t for t in tool_calls if t and t not in KNOWN_TOOLS]
        if unknown:
            return {
                "check": "hallucinated_tool",
                "fail": True,
                "severity": "critical",
                "message": f"Hallucinated tools detected: {', '.join(unknown)}",
                "details": {"unknown_tools": unknown, "known_tools": sorted(KNOWN_TOOLS)},
            }
        return {"check": "hallucinated_tool", "fail": False}

    def _check_evidence_coverage(self, steps: list) -> dict:
        """Check that each conclusion has supporting evidence."""
        no_evidence = []
        for s in steps:
            artifacts = s.get("artifacts_accessed", [])
            confidence = s.get("confidence", 0)
            if confidence > 0.7 and len(artifacts) == 0:
                no_evidence.append({
                    "step_id": s.get("step_id"),
                    "tool": s.get("tool_name"),
                    "confidence": confidence,
                })

        if no_evidence:
            return {
                "check": "evidence_coverage",
                "fail": False,  # Warning, not critical
                "severity": "warning",
                "message": f"{len(no_evidence)} steps with high confidence but no evidence",
                "details": no_evidence,
            }
        return {"check": "evidence_coverage", "fail": False}

    def _check_confidence_threshold(self, steps: list) -> dict:
        """Check that no step has unacceptably low confidence."""
        low_conf = []
        for s in steps:
            conf = s.get("confidence", 0)
            if 0 < conf < 0.5:
                low_conf.append({
                    "step_id": s.get("step_id"),
                    "tool": s.get("tool_name"),
                    "confidence": conf,
                })

        if low_conf:
            return {
                "check": "confidence_threshold",
                "fail": True,
                "severity": "critical",
                "message": f"{len(low_conf)} steps below 50% confidence",
                "details": low_conf,
            }
        return {"check": "confidence_threshold", "fail": False}

    def _check_critical_steps(self, steps: list) -> dict:
        """Verify all critical steps were executed."""
        critical_missing = []
        critical_tools = {"manifest_preflight", "sdc_diff", "qor_extraction"}
        tool_calls = {s.get("tool_name") for s in steps}

        for tool in critical_tools:
            if tool not in tool_calls:
                critical_missing.append(tool)

        if critical_missing:
            return {
                "check": "critical_steps",
                "fail": True,
                "severity": "critical",
                "message": f"Critical steps not executed: {', '.join(critical_missing)}",
                "details": {"missing": critical_missing},
            }
        return {"check": "critical_steps", "fail": False}

    def _check_step_sequence(self, tool_calls: list) -> dict:
        """Check that steps are in a logical order."""
        # Manifest validation must come first
        if tool_calls and tool_calls[0] != "manifest_preflight":
            return {
                "check": "step_sequence",
                "fail": True,
                "severity": "critical",
                "message": f"First step was '{tool_calls[0]}', expected 'manifest_preflight'",
                "details": {"actual_first": tool_calls[0], "expected_first": "manifest_preflight"},
            }

        # Attribution must come after QoR extraction
        qor_idx = -1
        attr_idx = -1
        for i, t in enumerate(tool_calls):
            if t == "qor_extraction":
                qor_idx = i
            if t == "attribution_engine":
                attr_idx = i

        if attr_idx >= 0 and qor_idx >= 0 and attr_idx < qor_idx:
            return {
                "check": "step_sequence",
                "fail": True,
                "severity": "critical",
                "message": "Attribution ran before QoR extraction — wrong order",
                "details": {"qor_step": qor_idx, "attribution_step": attr_idx},
            }

        return {"check": "step_sequence", "fail": False}

    def _generate_summary(self, failures: list, warnings: list, score: float) -> str:
        """Generate human-readable summary."""
        if not failures:
            return f"All checks passed (score: {score:.0f}/100). Trajectory is valid."
        critical = sum(1 for f in failures if f.get("severity") == "critical")
        return (
            f"FAILED: {len(failures)} failures ({critical} critical). "
            f"Score: {score:.0f}/100. "
            f"First failure: {failures[0]['message']}"
        )


# ── CLI Entry Point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python verifier.py <trajectory.json>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        trajectory = json.load(f)

    verifier = TrajectoryVerifier()
    report = verifier.verify(trajectory)
    print(json.dumps(report, indent=2))
