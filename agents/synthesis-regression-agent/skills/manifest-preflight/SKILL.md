---
name: manifest-preflight
description: >
  Validate synthesis run manifest completeness and artifact provenance before
  QoR comparison begins. Use this skill whenever a synthesis regression task
  arrives, when comparing two synthesis revisions, when checking if design
  artifacts are ready for analysis, or when validating that RTL, SDC, library,
  and report files are present and content-hashed. Always use this skill first
  — it's the gatekeeper that prevents garbage-in analysis.
---

# Manifest Preflight

The first step in any synthesis regression analysis. Validates that both baseline and candidate run manifests are complete, consistent, and contain proper content-hashed artifacts.

## Why this matters

Comparing QoR between two runs is meaningless if one run is missing files, has corrupted reports, or used different tools. This skill catches those problems before any analysis begins, preventing false conclusions and wasted compute.

## When to use

- A new synthesis regression task arrives
- Before comparing baseline vs candidate QoR
- When checking if design artifacts are ready
- After receiving synthesis reports from a new tool version

## Inputs

The skill receives:
- `baseline_manifest_path`: Path to baseline run manifest (JSON or YAML)
- `candidate_manifest_path`: Path to candidate run manifest (JSON or YAML)

## Manifest Schema

A valid synthesis run manifest must contain:

```yaml
run_id: "unique-run-identifier"          # required
tool: "design_compiler" | "genus" | "yosis"  # required
tool_version: "2024.06"                  # required
design:                                  # required
  block: "block_name"                    # required
  hierarchy: ["top", "block", "sub"]     # required
  revision: "v5.2"                       # required
artifacts:                               # required
  sdc:                                   # required
    path: "/path/to/constraints.sdc"
    content_hash: "sha256:abc123..."
  rtl:                                   # required
    paths: ["/path/to/rtl.v"]
    content_hash: "sha256:def456..."
  library:                               # required
    path: "/path/to/lib.db"
    content_hash: "sha256:ghi789..."
  reports:                               # required
    timing: "/path/to/timing.rpt"
    area: "/path/to/area.rpt"
    power: "/path/to/power.rpt"
    warnings: "/path/to/warnings.log"
  upf:                                   # optional
    path: "/path/to/power_intent.upf"
    content_hash: "sha256:jkl012..."
options:                                 # required
  effort: "high" | "medium" | "low"
  optimization_goal: "timing" | "area" | "power"
  clock_gating: true | false
  operand_isolation: true | false
result:                                  # required
  status: "completed" | "failed" | "timeout"
  exit_code: 0
  runtime_seconds: 3600
  qor_snapshot:                          # optional — summary metrics
    wns: -0.05
    tns: -12.5
    area: 125000.0
    power: 45.2
    cell_count: 28000
```

## Workflow

### Step 1: Parse both manifests

Parse the baseline and candidate manifests. If either fails to parse:
```json
{
  "status": "error",
  "error": "manifest_parse_failed",
  "details": "Could not parse manifest at <path>: <reason>",
  "recommendation": "Check file format and encoding"
}
```

### Step 2: Validate required fields

Check that both manifests contain all required fields. Missing fields are reported individually:

```json
{
  "status": "incomplete",
  "missing_fields": [
    "baseline.artifacts.library.content_hash",
    "candidate.artifacts.upf"
  ],
  "recommendation": "Ensure all required fields are present before comparison"
}
```

### Step 3: Verify content hashes

For each artifact with a `content_hash`, verify the hash matches the file on disk. Hash mismatches indicate the file was modified after the manifest was created:

```json
{
  "status": "hash_mismatch",
  "mismatches": [
    {
      "artifact": "baseline.artifacts.sdc",
      "expected": "sha256:abc123...",
      "actual": "sha256:xyz789...",
      "recommendation": "Re-hash the SDC file or regenerate the manifest"
    }
  ]
}
```

### Step 4: Check tool version compatibility

Compare tool versions between baseline and candidate. Warn if versions differ (results may not be directly comparable):

```json
{
  "status": "warning",
  "warning": "tool_version_mismatch",
  "baseline_tool_version": "2024.06",
  "candidate_tool_version": "2024.12",
  "impact": "Results may differ due to tool changes, not design changes",
  "recommendation": "Review tool release notes for known behavioral changes"
}
```

### Step 5: Check run status

Verify both runs completed successfully. If either run failed or timed out, the comparison is invalid:

```json
{
  "status": "incomplete",
  "issue": "candidate.run.result.status is 'failed' with exit_code 1",
  "recommendation": "Fix the synthesis failure before comparing QoR"
}
```

### Step 6: Return validation result

If all checks pass:
```json
{
  "status": "valid",
  "baseline_run_id": "run_2024_001",
  "candidate_run_id": "run_2024_002",
  "artifacts_validated": 6,
  "tool_version_match": true,
  "warnings": [],
  "ready_for_comparison": true
}
```

## Output Schema

See `schemas/output.schema.json` for the complete output structure.

## Safety Boundary

This skill is **read-only** and **deterministic**:
- ✅ Parses manifests and validates structure
- ✅ Verifies file existence and content hashes
- ✅ Checks field completeness
- ❌ Does NOT modify any files
- ❌ Does NOT launch any jobs
- ❌ Does NOT make comparison decisions

## Edge Cases

- **Empty manifest**: Treat as parse failure
- **Partial manifests**: Report specific missing fields, don't assume defaults
- **Missing files on disk**: Report which files cannot be verified
- **Different design blocks**: Block names must match between baseline and candidate
- **Missing optional fields** (like UPF): Warn but don't fail

## Examples

### Valid manifest
Input: Two complete manifests with matching block names and valid hashes
Output: `{"status": "valid", "ready_for_comparison": true}`

### Missing content hash
Input: Baseline manifest missing `artifacts.sdc.content_hash`
Output: `{"status": "incomplete", "missing_fields": ["baseline.artifacts.sdc.content_hash"]}`

### Tool version mismatch
Input: Baseline uses DC 2024.06, candidate uses DC 2024.12
Output: `{"status": "warning", "warning": "tool_version_mismatch", ...}`
