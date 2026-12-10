---
name: synthesis-log-normalizer
description: >
  Parse and normalize synthesis log files (Design Compiler, Genus, Yosys)
  to extract warnings, milestones, and tool messages in a consistent format.
  Use after manifest-preflight validates run completeness, and before
  qor-delta-analysis compares metrics. Essential for cross-tool comparison
  where different synthesis tools produce different log formats.
---

# Synthesis Log Normalizer

Deterministically parses synthesis logs and normalizes warnings, milestone metrics, and informational messages into a consistent format independent of the synthesis tool used.

## Why this matters

Design Compiler, Genus, and Yosys all produce different output formats, different warning styles, and different milestone markers. Normalizing them to a common schema allows the QoR comparison skill to compare apples to apples.

## Supported Tools

| Tool | Vendor | Status |
|------|--------|--------|
| Design Compiler | Synopsys | Supported |
| Genus | Cadence | Supported |
| Yosys | Open Source | Supported |

## Inputs

- `report_path`: Path to synthesis log/warning file
- `tool_type`: One of `design_compiler`, `genus`, `yosis`

## Output Format

```json
{
  "status": "ok" | "parse_error" | "empty",
  "tool_type": "design_compiler",
  "milestones": [
    {"phase": "elaboration", "duration_seconds": 120, "peak_memory_mb": 450},
    {"phase": "mapping", "duration_seconds": 340, "peak_memory_mb": 890}
  ],
  "total_warnings": 15,
  "warnings": [
    {
      "line": 245,
      "category": "inferred_latch",
      "severity": "warning",
      "message": "Latch inferred for signal 'data_valid'",
      "hierarchy": "top/block_a"
    }
  ],
  "parse_confidence": 0.95
}
```

## Safety Boundary

- ✅ Deterministic — same input always produces same output
- ✅ Read-only — never modifies log files
- ❌ Does NOT interpret warnings or make decisions based on them

## Edge Cases

- Binary/corrupted log: Returns `parse_error`
- Empty file: Returns `empty`
- Mixed tool formats: Detects + reports format per section
- Very long lines (>10k chars): Truncated with `[truncated]` marker
