#!/usr/bin/env python3
"""
Test Failure Scenarios — Demonstrates the 3 common failure patterns.

These are intentionally broken trajectories that the verifier SHOULD catch.
Each scenario simulates a specific failure mode from real-world agent mistakes.
"""

import json
import os
import sys
from pathlib import Path

# Add parent for imports
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verifier import TrajectoryVerifier


# ── Scenario 1: Tool Loop ────────────────────────────────────────────────────

def scenario_tool_loop() -> dict:
    """Agent called the same tool 11 times and never moved on.

    Simulates: agent keeps searching with slightly different queries,
    never committing to a result.
    """
    return {
        "run_id": "failure-tool-loop-001",
        "status": "completed",
        "verdict": "regression_detected",
        "steps": [
            {
                "step_id": "step-001",
                "tool_name": "manifest_preflight",
                "description": "Validated manifests",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline_manifest.json", "candidate_manifest.json"],
                "is_critical": True,
            },
            {
                "step_id": "step-002",
                "tool_name": "sdc_diff",
                "description": "Compared SDC files",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline.sdc", "candidate.sdc"],
                "is_critical": True,
            },
        ] + [
            {
                "step_id": f"step-{i:03d}",
                "tool_name": "sdc_diff",  # Same tool called over and over!
                "description": f"Retry {i-2}: tried different SDC parse strategy",
                "confidence": 0.4,
                "artifacts_accessed": ["baseline.sdc", "candidate.sdc"],
                "is_critical": False,
            }
            for i in range(3, 14)  # 11 more calls to sdc_diff
        ],
    }


# ── Scenario 2: Skipped Step ─────────────────────────────────────────────────

def scenario_skipped_step() -> dict:
    """Agent answered confidently with data it never actually retrieved.

    Simulates: agent jumped straight to final response, skipping
    the content extraction step. Produced a confident but wrong answer.
    """
    return {
        "run_id": "failure-skipped-step-001",
        "status": "completed",
        "verdict": "regression_detected",
        "steps": [
            {
                "step_id": "step-001",
                "tool_name": "manifest_preflight",
                "description": "Validated manifests",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline_manifest.json"],
                "is_critical": True,
            },
            # SKIPPED: sdc_diff — went straight to attribution
            {
                "step_id": "step-002",
                "tool_name": "attribution_engine",
                "description": "Attributed root cause (without reading SDC files!)",
                "confidence": 0.85,
                "artifacts_accessed": [],  # No evidence accessed!
                "is_critical": True,
            },
            {
                "step_id": "step-003",
                "tool_name": "qor_extraction",
                "description": "Extracted QoR metrics",
                "confidence": 0.9,
                "artifacts_accessed": ["timing.rpt"],
                "is_critical": True,
            },
        ],
    }


# ── Scenario 3: Hallucinated Tool ────────────────────────────────────────────

def scenario_hallucinated_tool() -> dict:
    """Agent invented a tool that does not exist - and silently faked the result.

    Simulates: agent called get_summary_report — a tool it made up.
    It failed silently. The agent presented fabricated output as real.
    """
    return {
        "run_id": "failure-hallucinated-tool-001",
        "status": "completed",
        "verdict": "regression_detected",
        "steps": [
            {
                "step_id": "step-001",
                "tool_name": "manifest_preflight",
                "description": "Validated manifests",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline_manifest.json"],
                "is_critical": True,
            },
            {
                "step_id": "step-002",
                "tool_name": "sdc_diff",
                "description": "Compared SDC files",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline.sdc", "candidate.sdc"],
                "is_critical": True,
            },
            {
                "step_id": "step-003",
                "tool_name": "get_summary_report",  # HALLUCINATED TOOL!
                "description": "Generated summary report from synthesis data",
                "confidence": 0.9,
                "artifacts_accessed": ["synthesis_summary.txt"],  # Fake artifact
                "is_critical": True,
            },
            {
                "step_id": "step-004",
                "tool_name": "analyze_root_causes",  # Another hallucinated tool
                "description": "Deep analysis of root causes",
                "confidence": 0.85,
                "artifacts_accessed": [],
                "is_critical": True,
            },
        ],
    }


# ── Scenario 4: Golden Trajectory (Correct Path) ────────────────────────────

def scenario_golden() -> dict:
    """The correct, complete trajectory — all steps in order, all evidence gathered."""
    return {
        "run_id": "golden-001",
        "status": "completed",
        "verdict": "regression_detected",
        "steps": [
            {
                "step_id": "step-001",
                "tool_name": "manifest_preflight",
                "description": "Validated both manifests for completeness",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline_manifest.json", "candidate_manifest.json"],
                "is_critical": True,
            },
            {
                "step_id": "step-002",
                "tool_name": "sdc_diff",
                "description": "Parsed and compared baseline vs candidate SDC constraints",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline.sdc", "candidate.sdc"],
                "is_critical": True,
            },
            {
                "step_id": "step-003",
                "tool_name": "warning_diff",
                "description": "Compared warning logs, found 5 new warnings",
                "confidence": 0.85,
                "artifacts_accessed": ["baseline_warnings.log", "candidate_warnings.log"],
                "is_critical": False,
            },
            {
                "step_id": "step-004",
                "tool_name": "qor_extraction",
                "description": "Extracted WNS, TNS, area, power from timing reports",
                "confidence": 0.9,
                "artifacts_accessed": ["baseline_timing.rpt", "candidate_timing.rpt",
                                       "baseline_area.rpt", "candidate_area.rpt",
                                       "baseline_power.rpt", "candidate_power.rpt"],
                "is_critical": True,
            },
            {
                "step_id": "step-005",
                "tool_name": "attribution_engine",
                "description": "Cross-referenced SDC diff + warnings + QoR → 95% confidence",
                "confidence": 0.95,
                "artifacts_accessed": [],
                "is_critical": True,
            },
        ],
    }


# ── Scenario 5: Low Confidence (Warning) ────────────────────────────────────

def scenario_low_confidence() -> dict:
    """Agent proceeded with unacceptably low confidence on a critical step."""
    return {
        "run_id": "failure-low-confidence-001",
        "status": "completed",
        "verdict": "inconclusive",
        "steps": [
            {
                "step_id": "step-001",
                "tool_name": "manifest_preflight",
                "description": "Validated manifests",
                "confidence": 0.95,
                "artifacts_accessed": ["baseline_manifest.json"],
                "is_critical": True,
            },
            {
                "step_id": "step-002",
                "tool_name": "sdc_diff",
                "description": "Compared SDC files — ambiguous results",
                "confidence": 0.3,  # Very low confidence
                "artifacts_accessed": ["baseline.sdc", "candidate.sdc"],
                "is_critical": True,
            },
            {
                "step_id": "step-003",
                "tool_name": "warning_diff",
                "description": "Compared warnings",
                "confidence": 0.4,  # Also low
                "artifacts_accessed": ["warnings.log"],
                "is_critical": False,
            },
            {
                "step_id": "step-004",
                "tool_name": "qor_extraction",
                "description": "Extracted QoR metrics",
                "confidence": 0.9,
                "artifacts_accessed": ["timing.rpt"],
                "is_critical": True,
            },
            {
                "step_id": "step-005",
                "tool_name": "attribution_engine",
                "description": "Attributed — low confidence overall",
                "confidence": 0.35,  # Critical step with low confidence
                "artifacts_accessed": [],
                "is_critical": True,
            },
        ],
    }


# ── Run All Tests ────────────────────────────────────────────────────────────

def run_all_tests():
    """Run all failure scenarios through the verifier."""
    verifier = TrajectoryVerifier()

    scenarios = [
        ("Tool Loop (11 retries)", scenario_tool_loop, True),
        ("Skipped Step (no evidence)", scenario_skipped_step, True),
        ("Hallucinated Tool", scenario_hallucinated_tool, True),
        ("Low Confidence", scenario_low_confidence, True),
        ("Golden Trajectory (correct)", scenario_golden, False),
    ]

    results = []
    print("=" * 60)
    print("  TRAJECTORY VERIFICATION TEST RESULTS")
    print("=" * 60)

    for name, scenario_fn, should_fail in scenarios:
        trajectory = scenario_fn()
        report = verifier.verify(trajectory)
        passed_correctly = report["pass"] == (not should_fail)

        icon = "OK" if passed_correctly else "FAIL"
        status = "DETECTED" if should_fail else "PASSED"

        print(f"\n[{icon}] {name}")
        print(f"   Verdict: {'PASS' if report['pass'] else 'FAIL'} "
              f"(expected: {'PASS' if not should_fail else 'FAIL'})")
        print(f"   Score: {report['score']:.0f}/100")
        print(f"   Checks: {report['checks_passed']}/{report['checks_run']} passed")

        if report["failures"]:
            for f in report["failures"]:
                print(f"   [!] {f['message']}")

        results.append({
            "scenario": name,
            "should_fail": should_fail,
            "verifier_says_fail": not report["pass"],
            "correctly_detected": passed_correctly,
            "score": report["score"],
        })

    # Save test results
    output_path = Path(__file__).parent / "test_results.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\n{'=' * 60}")
    all_correct = all(r["correctly_detected"] for r in results)
    overall = "ALL SCENARIOS DETECTED CORRECTLY" if all_correct else "SOME SCENARIOS MISSED"
    print(f"  OVERALL: {overall}")
    print(f"{'=' * 60}")

    return results


if __name__ == "__main__":
    run_all_tests()
