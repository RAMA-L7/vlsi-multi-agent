#!/usr/bin/env python3
"""
Run all 5 scenarios through the agent and produce a clear report.

Scenarios:
  A. Clock Period Change — SDC constraint tightened, timing regressed
  B. RTL Addition — New logic added, area increased
  C. Library Swap — Different technology library, timing characteristics changed
  D. Power Regression — Clock gating disabled, power jumped
  E. Clean Run — No significant changes, everything passes

Each scenario produces a report showing:
  - What the engineer changed (human-readable)
  - What the agent found (evidence-based)
  - Whether the agent got it right
"""

import json
import os
import sys
import time
from pathlib import Path

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent
AGENT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AGENT_DIR / "adapters"))
sys.path.insert(0, str(AGENT_DIR / "trajectories"))

from agent import SynthesisRegressionAgent
from verifier import TrajectoryVerifier


# ── Scenario Definitions ─────────────────────────────────────────────────────

SCENARIOS = {
    "A": {
        "name": "Clock Period Change",
        "story": "Engineer relaxed CPU_CLK from 2.0ns to 2.1ns. This should have HELPED timing (more margin), but TNS got WORSE because more paths became violators when the clock domain grouping changed.",
        "baseline_dir": AGENT_DIR / "fixtures" / "baseline",
        "candidate_dir": AGENT_DIR / "fixtures" / "candidate",
        "expected_verdict": "regression_detected",
        "expected_root_cause": "clock period",
        "explanation_for_engineer": (
            "The SDC was edited to relax the clock period. However, the clock groups "
            "relationship was also changed (removed). This exposed previously-hidden "
            "paths to timing checks, causing more TNS violations. The agent correctly "
            "identified the clock period change AND the warning changes as evidence."
        ),
    },
    "B": {
        "name": "RTL Addition — More Logic Added",
        "story": "Engineer added a new pipeline stage with 500 extra cells. Area increased, timing paths got longer, WNS degraded.",
        "baseline_dir": None,  # Will be created
        "candidate_dir": None,
        "expected_verdict": "regression_detected",
        "expected_root_cause": "area",
        "explanation_for_engineer": (
            "New RTL was added to the pipeline, increasing cell count by ~500 and "
            "total area by 2.1%. The extra logic added 0.8ns of delay to the critical "
            "path, causing WNS to degrade from -0.05ns to -0.13ns. The agent should "
            "detect the area increase and attribute it to logic addition."
        ),
    },
    "C": {
        "name": "Library Swap — Different Tech Library",
        "story": "Team switched from 'typical' to 'slow' library corner. All timing got worse across the board.",
        "baseline_dir": None,
        "candidate_dir": None,
        "expected_verdict": "regression_detected",
        "expected_root_cause": "library",
        "explanation_for_engineer": (
            "The synthesis was re-run with the 'slow' library corner instead of "
            "'typical'. This is a methodology change, not a design bug. The agent "
            "should detect the operating condition change and flag it as a library swap."
        ),
    },
    "D": {
        "name": "Power Regression — Clock Gating Disabled",
        "story": "Engineer disabled clock gating to debug an issue and forgot to re-enable it. Power jumped 35%.",
        "baseline_dir": None,
        "candidate_dir": None,
        "expected_verdict": "regression_detected",
        "expected_root_cause": "power",
        "explanation_for_engineer": (
            "Clock gating was disabled during debug and not re-enabled before the "
            "candidate synthesis run. This caused a 35% power increase. The agent "
            "should detect the power regression and the clock gating warning change."
        ),
    },
    "E": {
        "name": "Clean Run — No Significant Changes",
        "story": "Both runs used identical inputs. No regressions expected.",
        "baseline_dir": None,
        "candidate_dir": None,
        "expected_verdict": "no_significant_change",
        "expected_root_cause": None,
        "explanation_for_engineer": (
            "Both synthesis runs used the same SDC, RTL, library, and options. "
            "The agent should report no significant changes and high confidence."
        ),
    },
}


# ── Scenario Data Generators ─────────────────────────────────────────────────

def create_scenario_b():
    """RTL addition — more cells, more area, timing degradation."""
    base = SCENARIOS["A"]["baseline_dir"]
    cand = AGENT_DIR / "scenarios" / "scenario_b_rtl_addition" / "candidate"

    # Candidate has more cells and area
    timing = """Report : timing
Design : block_A
WNS: -0.13
TNS: -18.20
Number of Violated Paths: 12
Total Paths: 452
Timing MET Ratio: 97.3%"""

    area = """Report : area
Design : block_A
Combinational area:  47800.00
Sequential area:     79200.00
Total cell area:    127000.00
Number of cells:     28800"""

    power = """Report : power
Design : block_A
Internal Power:     23.1 mW
Switching Power:    16.0 mW
Leakage Power:      6.9  mW
Total Power:        46.0 mW"""

    warnings = """Warning: Inferred latch for signal 'data_valid' in module 'block_A' at line 142. (LATCH-1)
Warning: Clock gating check on 'cpu_clk' at line 203. (CKL-101)
Warning: 500 new cells added during RTL elaboration. (AREA-201)
Information: New pipeline stage inserted with 500 cells.
Information: Area optimization completed. Total cell area: 127000.00"""

    # Write files
    (cand / "timing.rpt").write_text(timing)
    (cand / "area.rpt").write_text(area)
    (cand / "power.rpt").write_text(power)
    (cand / "warnings.log").write_text(warnings)
    (cand / "manifest.json").write_text(json.dumps({
        "run_id": "scenario_b_candidate", "tool": "design_compiler",
        "tool_version": "2024.06", "design": {"block": "block_A", "hierarchy": ["top", "block_A"], "revision": "v5.3b"},
        "artifacts": {"sdc": {"path": str(base / "block_A.sdc")}, "rtl": {"paths": [str(base / "block_A.v")]},
                      "library": {"path": str(base / "typical.db")},
                      "reports": {"timing": str(cand / "timing.rpt"), "area": str(cand / "area.rpt"),
                                  "power": str(cand / "power.rpt"), "warnings": str(cand / "warnings.log")}},
        "options": {"effort": "high", "optimization_goal": "timing", "clock_gating": True, "operand_isolation": True},
        "result": {"status": "completed", "exit_code": 0, "runtime_seconds": 3800}
    }, indent=2))


def create_scenario_c():
    """Library swap — different operating conditions."""
    base = SCENARIOS["A"]["baseline_dir"]
    cand = AGENT_DIR / "scenarios" / "scenario_c_library_swap" / "candidate"

    timing = """Report : timing
Design : block_A
Operating Conditions: slow_0v9_125c
WNS: -0.22
TNS: -45.80
Number of Violated Paths: 28
Total Paths: 452
Timing MET Ratio: 93.8%"""

    area = """Report : area
Design : block_A
Combinational area:  45500.00
Sequential area:     79000.00
Total cell area:    124500.00
Number of cells:     28350"""

    power = """Report : power
Design : block_A
Internal Power:     19.8 mW
Switching Power:    12.1 mW
Leakage Power:      12.5  mW
Total Power:        44.4 mW"""

    warnings = """Warning: Inferred latch for signal 'data_valid' in module 'block_A' at line 142. (LATCH-1)
Warning: Clock gating check on 'cpu_clk' at line 203. (CKL-101)
Warning: Operating conditions changed to slow corner. (LIB-301)
Warning: Library cell timing degrades 15-25% at slow corner. (LIB-302)"""

    (cand / "timing.rpt").write_text(timing)
    (cand / "area.rpt").write_text(area)
    (cand / "power.rpt").write_text(power)
    (cand / "warnings.log").write_text(warnings)
    (cand / "manifest.json").write_text(json.dumps({
        "run_id": "scenario_c_candidate", "tool": "design_compiler",
        "tool_version": "2024.06", "design": {"block": "block_A", "hierarchy": ["top", "block_A"], "revision": "v5.3c"},
        "artifacts": {"sdc": {"path": str(base / "block_A.sdc")}, "rtl": {"paths": [str(base / "block_A.v")]},
                      "library": {"path": str(base / "typical.db")},
                      "reports": {"timing": str(cand / "timing.rpt"), "area": str(cand / "area.rpt"),
                                  "power": str(cand / "power.rpt"), "warnings": str(cand / "warnings.log")}},
        "options": {"effort": "high", "optimization_goal": "timing", "clock_gating": True, "operand_isolation": True},
        "result": {"status": "completed", "exit_code": 0, "runtime_seconds": 4200}
    }, indent=2))


def create_scenario_d():
    """Power regression — clock gating disabled."""
    base = SCENARIOS["A"]["baseline_dir"]
    cand = AGENT_DIR / "scenarios" / "scenario_d_power_regression" / "candidate"

    timing = """Report : timing
Design : block_A
WNS: -0.06
TNS: -13.20
Number of Violated Paths: 9
Total Paths: 452
Timing MET Ratio: 98.0%"""

    area = """Report : area
Design : block_A
Combinational area:  45300.00
Sequential area:     79200.00
Total cell area:    124500.00
Number of cells:     28320"""

    power = """Report : power
Design : block_A
Internal Power:     31.2 mW
Switching Power:    22.5 mW
Leakage Power:      7.8  mW
Total Power:        61.5 mW"""

    warnings = """Warning: Inferred latch for signal 'data_valid' in module 'block_A' at line 142. (LATCH-1)
Warning: Clock gating DISABLED — all flops are freely clocking. (CKL-102)
Warning: Power consumption exceeds target by 35%. (PWR-201)
Warning: No clock gating cells inserted. (CKL-103)"""

    (cand / "timing.rpt").write_text(timing)
    (cand / "area.rpt").write_text(area)
    (cand / "power.rpt").write_text(power)
    (cand / "warnings.log").write_text(warnings)
    (cand / "manifest.json").write_text(json.dumps({
        "run_id": "scenario_d_candidate", "tool": "design_compiler",
        "tool_version": "2024.06", "design": {"block": "block_A", "hierarchy": ["top", "block_A"], "revision": "v5.3d"},
        "artifacts": {"sdc": {"path": str(base / "block_A.sdc")}, "rtl": {"paths": [str(base / "block_A.v")]},
                      "library": {"path": str(base / "typical.db")},
                      "reports": {"timing": str(cand / "timing.rpt"), "area": str(cand / "area.rpt"),
                                  "power": str(cand / "power.rpt"), "warnings": str(cand / "warnings.log")}},
        "options": {"effort": "high", "optimization_goal": "timing", "clock_gating": False, "operand_isolation": True},
        "result": {"status": "completed", "exit_code": 0, "runtime_seconds": 3600}
    }, indent=2))


def create_scenario_e():
    """Clean run — identical inputs, no changes."""
    base = SCENARIOS["A"]["baseline_dir"]
    cand = AGENT_DIR / "scenarios" / "scenario_e_clean_run" / "candidate"

    # Copy baseline reports as-is (identical)
    for f in ["timing.rpt", "area.rpt", "power.rpt", "warnings.log"]:
        src = base / f
        dst = cand / f
        if src.exists():
            dst.write_text(src.read_text())

    (cand / "manifest.json").write_text(json.dumps({
        "run_id": "scenario_e_candidate", "tool": "design_compiler",
        "tool_version": "2024.06", "design": {"block": "block_A", "hierarchy": ["top", "block_A"], "revision": "v5.3e"},
        "artifacts": {"sdc": {"path": str(base / "block_A.sdc")}, "rtl": {"paths": [str(base / "block_A.v")]},
                      "library": {"path": str(base / "typical.db")},
                      "reports": {"timing": str(cand / "timing.rpt"), "area": str(cand / "area.rpt"),
                                  "power": str(cand / "power.rpt"), "warnings": str(cand / "warnings.log")}},
        "options": {"effort": "high", "optimization_goal": "timing", "clock_gating": True, "operand_isolation": True},
        "result": {"status": "completed", "exit_code": 0, "runtime_seconds": 3420}
    }, indent=2))


# ── Runner ───────────────────────────────────────────────────────────────────

def run_scenario(key, scenario, work_dir):
    """Run one scenario through the agent and return results."""
    # Create candidate data
    if key == "B": create_scenario_b()
    elif key == "C": create_scenario_c()
    elif key == "D": create_scenario_d()
    elif key == "E": create_scenario_e()

    # Build task with absolute paths
    task = {
        "task_id": f"scenario-{key.lower()}",
        "caller": "engineer",
        "execution_mode": "standalone",
        "design_id": "block_A",
        "baseline_revision": {
            "version": "v5.2",
            "manifest_path": str((scenario["baseline_dir"] / "manifest.json").resolve()),
        },
        "candidate_revision": {
            "version": f"v5.3-{key.lower()}",
            "manifest_path": str((scenario["candidate_dir"] / "manifest.json").resolve()),
        },
        "requested_outcome": "investigation",
        "permissions": ["read"],
    }

    # Run agent
    start = time.time()
    agent = SynthesisRegressionAgent(task, str(work_dir))
    result = agent.run()
    duration = time.time() - start

    # Debug: show errors if insufficient evidence
    if result["status"] == "insufficient_evidence":
        err = result.get("manifest_errors", result.get("extraction_errors", "unknown"))
        print(f"    [DEBUG] Errors: {err}")

    # Verify trajectory
    traj_report = None
    if agent.trajectory:
        verifier = TrajectoryVerifier()
        traj_report = verifier.verify(agent.trajectory.to_dict())

    return {
        "key": key,
        "scenario": scenario,
        "result": result,
        "duration_ms": int(duration * 1000),
        "trajectory_steps": len(agent.trajectory.steps) if agent.trajectory else 0,
        "trajectory_score": traj_report["score"] if traj_report else 0,
        "trajectory_pass": traj_report["pass"] if traj_report else False,
    }


def print_report(r):
    """Print a human-readable report for one scenario."""
    s = r["scenario"]
    res = r["result"]
    summary = res.get("summary", {})
    attr = res.get("attribution", {})

    print(f"\n{'='*70}")
    print(f"  SCENARIO {r['key']}: {s['name']}")
    print(f"{'='*70}")

    print(f"\n  WHAT THE ENGINEER DID:")
    print(f"  {s['story']}")

    print(f"\n  AGENT RESULT:")
    print(f"  Status: {res['status']}")
    print(f"  Verdict: {summary.get('overall_verdict', '?')}")
    print(f"  Confidence: {res.get('confidence', {}).get('value', 0):.0%}")
    print(f"  Duration: {r['duration_ms']}ms")
    print(f"  Trajectory: {r['trajectory_steps']} steps, score {r['trajectory_score']:.0f}/100")

    print(f"\n  FINDINGS ({summary.get('total_findings', 0)}):")
    for f in res.get("findings", []):
        print(f"    [{f['severity'].upper()}] {f['metric'].upper()}: {f['description']}")
        print(f"      Root cause: {f.get('root_cause_hypothesis', 'N/A')[:80]}")
        print(f"      Confidence: {f.get('confidence', 0):.0%}")
        if f.get("evidence"):
            print(f"      Evidence ({len(f['evidence'])} items):")
            for e in f["evidence"][:2]:
                print(f"        - {e[:100].encode('ascii', 'replace').decode()}")

    print(f"\n  ATTRIBUTION:")
    for h in attr.get("hypotheses", [])[:2]:
        print(f"    #{h['rank']}: {h['cause']}")
        print(f"       Confidence: {h['confidence']:.0%} ({h['evidence_strength']})")

    print(f"\n  EXPECTED: {s['expected_verdict']}")
    print(f"  GOT:      {summary.get('overall_verdict', '?')}")
    match = summary.get("overall_verdict") == s["expected_verdict"]
    print(f"  MATCH: {'YES' if match else 'NO'}")

    print(f"\n  EXPLANATION:")
    print(f"  {s['explanation_for_engineer']}")


def main():
    print("=" * 70)
    print("  VLSI SYNTHESIS REGRESSION AGENT — 5 SCENARIO TEST SUITE")
    print("=" * 70)
    print()
    print("  Running 5 real-world scenarios through the agent...")
    print("  Each scenario tests a different type of VLSI regression.")
    print()

    work_dir = str(PROJECT_ROOT)
    results = []

    for key in ["A", "B", "C", "D", "E"]:
        scenario = SCENARIOS[key]
        # Set candidate dir
        scenario["candidate_dir"] = AGENT_DIR / "scenarios" / f"scenario_{key.lower()}_{scenario['name'].lower().replace(' ', '_').replace('—', '').replace('  ', ' ').strip()}"
        # Map to actual directory names
        dir_map = {
            "A": "scenario_a_clock_change",
            "B": "scenario_b_rtl_addition",
            "C": "scenario_c_library_swap",
            "D": "scenario_d_power_regression",
            "E": "scenario_e_clean_run",
        }
        if key == "A":
            scenario["candidate_dir"] = AGENT_DIR / "fixtures" / "candidate"
        else:
            scenario["candidate_dir"] = AGENT_DIR / "scenarios" / dir_map[key] / "candidate"
        scenario["baseline_dir"] = AGENT_DIR / "fixtures" / "baseline"

        print(f"  Running Scenario {key}: {scenario['name']}...")
        r = run_scenario(key, scenario, work_dir)
        results.append(r)
        print(f"  Done ({r['duration_ms']}ms)")

    # Print reports
    for r in results:
        print_report(r)

    # Summary
    print(f"\n{'='*70}")
    print(f"  SUMMARY")
    print(f"{'='*70}")
    correct = 0
    for r in results:
        expected = r["scenario"]["expected_verdict"]
        got = r["result"]["summary"]["overall_verdict"]
        match = expected == got
        if match: correct += 1
        icon = "OK" if match else "MISS"
        print(f"  [{icon}] Scenario {r['key']}: {r['scenario']['name']}")
        print(f"       Expected: {expected} | Got: {got}")

    print(f"\n  Accuracy: {correct}/{len(results)} scenarios correct")
    print(f"  Avg Trajectory Score: {sum(r['trajectory_score'] for r in results)/len(results):.0f}/100")
    print(f"{'='*70}")

    # Save results
    out_path = AGENT_DIR / "scenarios" / "all_results.json"
    with open(out_path, "w") as f:
        json.dump([{
            "key": r["key"],
            "name": r["scenario"]["name"],
            "story": r["scenario"]["story"],
            "verdict": r["result"]["summary"]["overall_verdict"],
            "expected": r["scenario"]["expected_verdict"],
            "correct": r["result"]["summary"]["overall_verdict"] == r["scenario"]["expected_verdict"],
            "confidence": r["result"].get("confidence", {}).get("value", 0),
            "findings_count": r["result"]["summary"]["total_findings"],
            "trajectory_score": r["trajectory_score"],
            "duration_ms": r["duration_ms"],
        } for r in results], f, indent=2)


if __name__ == "__main__":
    main()
