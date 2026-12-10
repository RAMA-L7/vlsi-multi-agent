---
name: qor-delta-analysis
description: >
  Compare synthesis QoR metrics (timing, area, power, cells, congestion)
  between baseline and candidate runs. Identifies significant regressions
  and improvements with quantified deltas. Use after manifest-preflight and
  synthesis-log-normalizer produce validated, normalized data. Always run
  before hierarchical-regression-attribution to identify which metrics changed.
---

# QoR Delta Analysis

Compares synthesis QoR metrics between two revisions, identifies significant changes, and produces structured deltas that feed into root-cause attribution.

## Why this matters

Synthesis runs produce dozens of metrics. Manual comparison is error-prone and time-consuming. This skill automates the comparison, flags significant deltas, and provides the attribution skill with focused data.

## Metrics Tracked

| Metric | Unit | Regression Direction |
|--------|------|---------------------|
| WNS (Worst Negative Slack) | ns | More negative = worse |
| TNS (Total Negative Slack) | ns | More negative = worse |
| Total Area | µm² | Larger = worse |
| Total Power | mW | Larger = worse |
| Cell Count | count | Larger = worse |
| Timing Met Ratio | % | Lower = worse |
| Congestion Score | 0-1 | Higher = worse |

## Significance Thresholds

| Metric | Significant If | Default Threshold |
|--------|---------------|-------------------|
| WNS | delta > threshold | 0.02 ns (20ps) |
| TNS | delta > threshold | 5.0 ns |
| Area | delta_pct > threshold | 1% |
| Power | delta_pct > threshold | 5% |
| Cell Count | delta_pct > threshold | 2% |
| Timing Met Ratio | delta_pct > threshold | 1% |
| Congestion | delta > threshold | 0.05 |

## Output

```json
{
  "deltas": [
    {
      "metric": "wns",
      "baseline_value": -0.05,
      "candidate_value": -0.12,
      "delta": -0.07,
      "delta_pct": 140.0,
      "regression": true,
      "significant": true
    }
  ],
  "overall_verdict": "regression_detected"
}
```

## Safety Boundary

- ✅ Deterministic mathematics — same inputs, same deltas
- ✅ Configurable thresholds — methodology teams set significance bars
- ❌ Does NOT attribute causes — hands off to hierarchical-regression-attribution
- ❌ Does NOT declare accept/reject — only reports changes

## Edge Cases

- WNS = 0 constraint (met): Treat as perfect baseline; any positive WNS = regression
- Missing metrics: Report as data gap, don't assume zero
- Different tool versions: Flag tool change as possible confound
