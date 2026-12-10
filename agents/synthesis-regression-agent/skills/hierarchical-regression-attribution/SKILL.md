---
name: hierarchical-regression-attribution
description: >
  Link QoR regressions to the most likely root cause changes in RTL, SDC,
  library, UPF, or synthesis options. This is the reasoning core of the
  synthesis regression agent — it reads QoR deltas and correlates them with
  the diff between baseline and candidate input artifacts. Use after
  qor-delta-analysis identifies which metrics changed, and before
  bounded-experiment-planning proposes corrective actions.
---

# Hierarchical Regression Attribution

Analyzes QoR deltas from `qor-delta-analysis` and correlates them with specific input changes (RTL, SDC, library, UPF, options) to produce ranked root-cause hypotheses.

## Why this matters

Knowing *that* WNS degraded by 45ps is useful. Knowing *why* (e.g., "SDC exception scope changed" or "RTL pipeline register added") is what engineers need to fix it. This skill bridges the gap between metric deltas and actionable attribution.

## How It Works

```
QoR Deltas + Input Diffs → Correlation Engine → Ranked Hypotheses
```

1. **Normalize input diffs** — Compare baseline vs candidate for each input artifact type
2. **Correlate with metric deltas** — Map specific input changes to affected QoR metrics
3. **Generate hypotheses** — Rank by most likely causal relationship
4. **Assign confidence** — Based on evidence strength and pattern matching

## Correlation Rules

| Metric Change | Likely Causes |
|--------------|---------------|
| WNS degraded | SDC constraint change, library timing change, synthesis retiming regression |
| TNS degraded | Multiple constraints affected, clock domain change, derate change |
| Area increased | RTL addition, optimization goal changed, retiming added registers |
| Power increased | Clock gating disabled, toggle rate change, activity factor change |
| New warnings | RTL change, lint rule update, tool version change, library change |
| Congestion increased | Floorplan change, cell density increase, routing layer assignment change |

## Output

```json
{
  "hypotheses": [
    {
      "rank": 1,
      "metric": "wns",
      "cause": "SDC constraint CPU_CLK period changed from 2.0ns to 2.1ns",
      "evidence": [
        "Baseline SDC: create_clock -period 2.0 [get_clocks CPU_CLK]",
        "Candidate SDC: create_clock -period 2.1 [get_clocks CPU_CLK]",
        "All degraded paths are in CPU_CLK domain"
      ],
      "confidence": 0.9
    }
  ],
  "insufficient_evidence": false
}
```

## Safety Boundary

- ✅ Correlates evidence with known change patterns
- ✅ Ranks multiple hypotheses when ambiguity exists
- ✅ Reports confidence based on evidence strength
- ❌ Does NOT assert a single cause without sufficient evidence
- ❌ Does NOT recommend fixes — hands off to bounded-experiment-planning
- ❌ Does NOT modify any design files

## Abstention Conditions

Return `insufficient_evidence` when:
- No input diffs can be computed (missing baseline or candidate artifacts)
- Multiple equally-likely causes with no discriminating evidence
- Metric delta is within noise floor of measurement
