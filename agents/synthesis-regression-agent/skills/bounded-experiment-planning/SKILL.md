---
name: bounded-experiment-planning
description: >
  Recommend one bounded synthesis experiment to validate the most likely
  root cause of a regression. Takes ranked hypotheses from
  hierarchical-regression-attribution and produces an actionable experiment
  plan with expected outcomes, resource cost, and success criteria. Use last
  — only when the attribution step has identified likely causes worth testing.
---

# Bounded Experiment Planning

Recommends small, targeted synthesis experiments to validate root-cause hypotheses. Each experiment must be bounded in scope, resource cost, and expected impact.

## Why this matters

Synthesis re-runs are expensive (compute + license + engineer time). Blind trial-and-error is wasteful. This skill ensures every experiment has a clear hypothesis, a minimal scope, and an unambiguous success criterion.

## Experiment Design Rules

1. **One hypothesis per experiment** — Never test multiple changes simultaneously
2. **Minimal scope** — Smallest change that can validate the hypothesis
3. **Deterministic success criteria** — "WNS improves by >10ps" not "timing looks better"
4. **Resource budget** — Must fit within available compute and license limits
5. **Rollback plan** — Explicit step to restore baseline if experiment fails

## Experiment Template

```json
{
  "experiment": {
    "name": "Restore CPU_CLK constraint to baseline period",
    "hypothesis": "The WNS regression is caused by CPU_CLK period change from 2.0ns to 2.1ns in SDC",
    "action": "Revert CPU_CLK constraint to baseline value and re-synthesize",
    "scope": "Block A only, one synthesis run",
    "resource_cost": {
      "compute_minutes": 60,
      "licenses": 1
    },
    "expected_outcome": "WNS improves by 30-50ps toward baseline value of -0.05ns",
    "success_criteria": "WNS >= -0.07ns (within 20ps of baseline)",
    "rollback": "Restore candidate SDC if WNS does not improve"
  }
}
```

## Output

```json
{
  "experiments": [
    {
      "name": "Experiment name",
      "hypothesis": "...",
      "action": "...",
      "success_criteria": "...",
      "resource_cost": {...}
    }
  ],
  "requires_approval": true,
  "approval_rationale": "Experiment requires one synthesis license and ~60 minutes of compute"
}
```

## Safety Boundary

- ✅ Recommends bounded experiments with clear success criteria
- ✅ Calculates resource costs for informed approval
- ✅ Includes rollback plans for failed experiments
- ❌ Does NOT execute experiments — requires human approval
- ❌ Does NOT modify design files or synthesis scripts
- ❌ Does NOT guarantee outcomes — hypothesizes expected results

## Approval Gate

All experiments require explicit human approval before execution. The `requires_approval` flag is always true. Approval gate includes:
- License cost check
- Compute budget check
- Impact on other running jobs
- Rollback plan validation
