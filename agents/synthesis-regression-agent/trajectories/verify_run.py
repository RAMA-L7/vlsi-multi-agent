#!/usr/bin/env python3
"""Verify the latest agent trajectory."""
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verifier import TrajectoryVerifier

traj_path = Path(__file__).resolve().parent / "test-syn-reg-001.json"
with open(traj_path) as f:
    traj = json.load(f)

verifier = TrajectoryVerifier()
report = verifier.verify(traj)

print("=== TRAJECTORY VERIFICATION ===")
print(f"Run ID: {traj['run_id']}")
print(f"Status: {traj['status']}")
print(f"Verdict: {traj['verdict']}")
print(f"Steps: {traj['step_count']}")
print(f"Critical steps: {traj['critical_steps']}")
print()
print(f"Verification: {'PASS' if report['pass'] else 'FAIL'}")
print(f"Score: {report['score']}/100")
print(f"Checks: {report['checks_passed']}/{report['checks_run']} passed")
print()
if report["failures"]:
    for f in report["failures"]:
        print(f"  FAIL: {f['message']}")
else:
    print("  All checks passed!")
print()
print("Step sequence:")
for s in traj["steps"]:
    crit = " [CRITICAL]" if s.get("is_critical") else ""
    print(f"  {s['step_id']}: {s['tool_name']} - conf: {s['confidence']:.0%}{crit}")
