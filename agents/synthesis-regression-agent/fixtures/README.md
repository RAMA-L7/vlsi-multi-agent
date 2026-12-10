# Synthesis Regression Agent — Test Fixtures

> **Sanitized sample data for testing.** Not from real designs.
> Replace with actual design data when available.

## Structure

```
fixtures/
├── baseline/              ← Baseline revision (v5.2)
│   ├── manifest.json
│   ├── timing.rpt
│   ├── area.rpt
│   ├── power.rpt
│   └── warnings.log
├── candidate/             ← Candidate revision (v5.3) with intentional regression
│   ├── manifest.json
│   ├── timing.rpt
│   ├── area.rpt
│   ├── power.rpt
│   └── warnings.log
├── regression.yaml        ← Ground truth: what regressions exist
└── tasks/
    ├── task_standalone.json   ← Valid standalone task
    ├── task_orchestrated.json ← Valid orchestrated task
    └── task_invalid.json      ← Invalid task (missing fields)
```

## Scenario: SDC Constraint Change

Baseline block_A v5.2 → Candidate block_A v5.3

The candidate has an intentional regression: clock constraint period changed from 2.0ns to 2.1ns, causing WNS to degrade from -0.05ns to -0.12ns.

Expected agent findings:
- 🔴 WNS degraded by 70ps (140%) — HIGH severity
- 🟡 TNS degraded (multiple paths in CPU_CLK domain)
- 🟢 Area and power unchanged
- 🟢 No new critical warnings
