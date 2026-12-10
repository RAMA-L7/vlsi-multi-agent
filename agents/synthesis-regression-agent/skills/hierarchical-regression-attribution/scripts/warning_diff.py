#!/usr/bin/env python3
"""
Warning Diff Analyzer — Compares synthesis warning logs between revisions.

Identifies new warnings, removed warnings, and count changes.
Maps warning patterns to likely root causes.
"""

import re
from pathlib import Path


# ── Warning patterns with known root causes ──────────────────────────────────

KNOWN_WARNING_CAUSES = {
    "LATCH": {
        "pattern": r"inferred?\s*latch|latch\s+inferred",
        "category": "inferred_latch",
        "likely_causes": ["missing else branch in case/when", "incomplete conditional logic", "RTL change"],
        "metric_impact": "area, timing",
    },
    "CLKL": {
        "pattern": r"clock.*gating|clock.*check|CKL-",
        "category": "clock_gating",
        "likely_causes": ["clock gating change", "library cell change", "optimization goal change"],
        "metric_impact": "power, timing",
    },
    "TIM": {
        "pattern": r"timing.*violation|TIM-\d+",
        "category": "timing_violation",
        "likely_causes": ["constraint tightening", "clock period change", "logic depth increase"],
        "metric_impact": "WNS, TNS",
    },
    "CLK": {
        "pattern": r"clock.*domain|undefined.*clock|CLK-\d+",
        "category": "clock_domain",
        "likely_causes": ["SDC clock definition change", "missing clock constraint"],
        "metric_impact": "timing",
    },
    "LIB": {
        "pattern": r"don't-use|library.*cell|LIB-\d+",
        "category": "library",
        "likely_causes": ["library swap", "cell replacement", "optimization restriction"],
        "metric_impact": "area, timing",
    },
    "SDC": {
        "pattern": r"SDC.*deprecated|SDC-\d+|constraint.*warning",
        "category": "sdc_warning",
        "likely_causes": ["SDC syntax change", "deprecated constraint", "constraint update"],
        "metric_impact": "timing",
    },
    "CNSTR": {
        "pattern": r"constraint.*exceed|CNSTR-\d+",
        "category": "constraint_exceeded",
        "likely_causes": ["constraint violation", "period too tight", "frequency too high"],
        "metric_impact": "WNS, TNS",
    },
    "AREA": {
        "pattern": r"area.*exceed|area.*full|AREA-",
        "category": "area_warning",
        "likely_causes": ["utilization too high", "floorplan too small", "logic bloat"],
        "metric_impact": "area, congestion",
    },
}


def parse_warning_line(line: str) -> dict:
    """Parse a single warning line and categorize it."""
    stripped = line.strip()
    if not stripped:
        return None

    # Check if it's a warning (not info)
    is_warning = bool(re.search(r"warning|warn", stripped, re.IGNORECASE))
    is_info = bool(re.search(r"^\s*information:", stripped, re.IGNORECASE))

    if not is_warning and not is_info:
        return None

    # Extract line number if present
    line_num = None
    ln_match = re.search(r"at\s+line\s+(\d+)", stripped, re.IGNORECASE)
    if ln_match:
        line_num = int(ln_match.group(1))

    # Extract warning ID
    warn_id = None
    id_match = re.search(r"\(([A-Z]+-\d+)\)", stripped)
    if id_match:
        warn_id = id_match.group(1)

    # Match against known patterns
    category = "unknown"
    likely_causes = ["Unknown cause - requires manual investigation"]
    for key, info in KNOWN_WARNING_CAUSES.items():
        if re.search(info["pattern"], stripped, re.IGNORECASE):
            category = info["category"]
            likely_causes = info["likely_causes"]
            break

    # Extract hierarchy if present
    hierarchy = None
    hier_match = re.search(r"in\s+module\s+'([^']+)'", stripped, re.IGNORECASE)
    if hier_match:
        hierarchy = hier_match.group(1)

    return {
        "raw": stripped[:200],
        "line": line_num,
        "warning_id": warn_id,
        "category": category,
        "hierarchy": hierarchy,
        "likely_causes": likely_causes,
        "is_warning": is_warning,
        "is_info": is_info,
    }


def diff_warnings(baseline_path: str, candidate_path: str) -> dict:
    """Compare warning logs between baseline and candidate.

    Returns:
        {
            "baseline_warnings": [...],
            "candidate_warnings": [...],
            "new_warnings": [...],       # in candidate but not baseline
            "removed_warnings": [...],    # in baseline but not candidate
            "count_change": {"baseline": N, "candidate": M, "delta": M-N},
            "new_categories": [...],      # new warning categories
            "severity_summary": {...},
            "root_cause_hints": [...]     # text hints for attribution engine
        }
    """
    bl_warnings = _load_warnings(baseline_path)
    ca_warnings = _load_warnings(candidate_path)

    bl_raw = [w["raw"] for w in bl_warnings]
    ca_raw = [w["raw"] for w in ca_warnings]

    bl_set = set(bl_raw)
    ca_set = set(ca_raw)

    new_raw = ca_set - bl_set
    removed_raw = bl_set - ca_set

    new_warnings = [w for w in ca_warnings if w["raw"] in new_raw]
    removed_warnings = [w for w in bl_warnings if w["raw"] in removed_raw]

    # Find new categories
    bl_categories = {w["category"] for w in bl_warnings if w["is_warning"]}
    ca_categories = {w["category"] for w in ca_warnings if w["is_warning"]}
    new_categories = ca_categories - bl_categories
    removed_categories = bl_categories - ca_categories

    # Generate root cause hints based on new warnings
    hints = []
    for w in new_warnings:
        if w["category"] != "unknown":
            hints.append({
                "category": w["category"],
                "hint": f"New {w['category']} warning: '{w['raw'][:80]}'. Possible causes: {', '.join(w['likely_causes'])}",
                "metric_impact": KNOWN_WARNING_CAUSES.get(
                    next((k for k, v in KNOWN_WARNING_CAUSES.items() if v["category"] == w["category"]), None),
                    {}
                ).get("metric_impact", "unknown"),
            })

    return {
        "baseline_warnings": bl_warnings,
        "candidate_warnings": ca_warnings,
        "new_warnings": new_warnings,
        "removed_warnings": removed_warnings,
        "count_change": {
            "baseline": len(bl_warnings),
            "candidate": len(ca_warnings),
            "delta": len(ca_warnings) - len(bl_warnings),
        },
        "new_categories": list(new_categories),
        "removed_categories": list(removed_categories),
        "severity_summary": {
            "new_warnings": len(new_warnings),
            "removed_warnings": len(removed_warnings),
            "total_new": len(new_warnings),
        },
        "root_cause_hints": hints,
    }


def _load_warnings(filepath: str) -> list:
    """Load and parse a warnings log file."""
    p = Path(filepath)
    if not p.exists():
        return []

    warnings = []
    content = p.read_text(encoding="utf-8", errors="replace")
    for line in content.split("\n"):
        parsed = parse_warning_line(line)
        if parsed:
            warnings.append(parsed)
    return warnings


# ── CLI Entry Point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json, sys
    if len(sys.argv) != 3:
        print("Usage: python warning_diff.py <baseline_warnings.log> <candidate_warnings.log>")
        sys.exit(1)
    result = diff_warnings(sys.argv[1], sys.argv[2])
    print(json.dumps(result, indent=2))
