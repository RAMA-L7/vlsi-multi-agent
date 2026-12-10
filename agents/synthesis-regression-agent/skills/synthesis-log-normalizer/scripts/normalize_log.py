#!/usr/bin/env python3
"""Synthesis log normalizer (deterministic).

Extracts warning lines from a synthesis log, classifying severity by keyword
and capturing trailing rule IDs such as (LATCH-1) / (CKL-101).
Returns {"status", "tool_type", "total_warnings", "warnings", "parse_confidence"}.
"""

import re
from pathlib import Path


def normalize_synthesis_warnings(report_path, tool_type="unknown"):
    path = Path(report_path)
    if not path.exists():
        return {"status": "error", "error": "report_not_found", "tool_type": tool_type,
                "total_warnings": 0, "warnings": [], "parse_confidence": 0.0}

    warnings = []
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        low = line.lower()
        if "warning" not in low and "warn" not in low and "error" not in low:
            continue
        if "error" in low:
            severity = "error"
        elif any(k in low for k in ("latch", "violation", "cannot find", "undefined")):
            severity = "high"
        elif "warning" in low or "warn" in low:
            severity = "medium"
        else:
            severity = "unknown"
        m = re.search(r"\(\s*([A-Z][A-Z0-9]*-\d+)\s*\)", line)
        warnings.append({
            "line": i,
            "text": line.strip()[:200],
            "severity": severity,
            "rule_id": m.group(1) if m else None,
        })

    return {
        "status": "ok",
        "tool_type": tool_type,
        "total_warnings": len(warnings),
        "warnings": warnings,
        "parse_confidence": 0.9,
    }
