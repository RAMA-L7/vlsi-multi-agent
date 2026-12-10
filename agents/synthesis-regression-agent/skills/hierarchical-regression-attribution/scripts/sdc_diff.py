#!/usr/bin/env python3
"""
SDC Constraint Diff Engine — Parses real SDC files and finds actual changes.

Compares baseline vs candidate SDC constraints line-by-line and command-by-command.
Identifies what changed and maps each change to potential timing impact.
"""

import re
from pathlib import Path
from typing import Optional


# ── SDC command patterns ─────────────────────────────────────────────────────

SDC_COMMANDS = {
    "create_clock": {
        "pattern": r"create_clock\s+(-name\s+)?(\S+)\s+(-period\s+)?([\d.]+)",
        "description": "Clock definition",
        "captures": ["name", "period"],
        "impact": "clock_period_change",
    },
    "create_generated_clock": {
        "pattern": r"create_generated_clock\s+(-name\s+)?(\S+)",
        "description": "Generated clock definition",
        "impact": "generated_clock_change",
    },
    "set_clock_groups": {
        "pattern": r"set_clock_groups\s+(-asynchronous\s+)?(.+)",
        "description": "Clock domain relationships",
        "impact": "clock_group_change",
    },
    "set_false_path": {
        "pattern": r"set_false_path\s+(.+)",
        "description": "Timing exception — false path",
        "impact": "false_path_change",
    },
    "set_multicycle_path": {
        "pattern": r"set_multicycle_path\s+(-setup\s+)?(-?\d+)\s+(.+)",
        "description": "Timing exception — multicycle path",
        "impact": "multicycle_change",
    },
    "set_input_delay": {
        "pattern": r"set_input_delay\s+(-clock\s+)?(\S+)\s+(-max\s+)?[\d.]+\s+(-min\s+)?[\d.]*\s*\[get_ports\s+(\S+)\]",
        "description": "Input timing constraint",
        "impact": "input_delay_change",
    },
    "set_output_delay": {
        "pattern": r"set_output_delay\s+(-clock\s+)?(\S+)\s+(-max\s+)?[\d.]+\s+(-min\s+)?[\d.]*\s*\[get_ports\s+(\S+)\]",
        "description": "Output timing constraint",
        "impact": "output_delay_change",
    },
    "set_max_delay": {
        "pattern": r"set_max_delay\s+(.+)",
        "description": "Max delay constraint",
        "impact": "max_delay_change",
    },
    "group_path": {
        "pattern": r"group_path\s+(-name\s+)?(\S+)\s+(-weight\s+)?([\d.]+)",
        "description": "Path grouping/weighting",
        "impact": "path_group_change",
    },
    "set_case_analysis": {
        "pattern": r"set_case_analysis\s+(\S+)\s+\[get_ports\s+(\S+)\]",
        "description": "Case analysis constant",
        "impact": "case_analysis_change",
    },
    "set_operating_conditions": {
        "pattern": r"set_operating_conditions\s+(.+)",
        "description": "Operating conditions",
        "impact": "operating_condition_change",
    },
}


# ── SDC Parser ──────────────────────────────────────────────────────────────

def parse_sdc_file(filepath: str) -> dict:
    """Parse an SDC file and extract structured constraint data.

    Returns:
        {
            "file": str,
            "raw_lines": list,
            "clocks": {name: {period, ...}},
            "clock_groups": list,
            "false_paths": list,
            "multicycle_paths": list,
            "input_delays": list,
            "output_delays": list,
            "max_delays": list,
            "path_groups": list,
            "case_analysis": list,
            "operating_conditions": list,
            "commented_out": list,    # lines that are commented out (disabled)
            "unrecognized": list
        }
    """
    p = Path(filepath)
    if not p.exists():
        return {"error": f"File not found: {filepath}"}

    content = p.read_text(encoding="utf-8", errors="replace")
    lines = content.split("\n")

    result = {
        "file": str(p),
        "raw_lines": lines,
        "clocks": {},
        "clock_groups": [],
        "false_paths": [],
        "multicycle_paths": [],
        "input_delays": [],
        "output_delays": [],
        "max_delays": [],
        "path_groups": [],
        "case_analysis": [],
        "operating_conditions": [],
        "commented_out": [],
        "unrecognized": [],
    }

    # Track multiline commands (SDC lines ending with \)
    in_continuation = False
    continuation_buf = []

    for line in lines:
        stripped = line.strip()

        # Skip empty lines
        if not stripped:
            continue

        # Track commented-out commands (lines starting with #)
        if stripped.startswith("#"):
            result["commented_out"].append(stripped)
            continue

        # Join continuation lines
        if in_continuation:
            continuation_buf.append(stripped)
            if stripped.endswith("\\"):
                continue
            else:
                stripped = " ".join(continuation_buf)
                in_continuation = False
                continuation_buf = []

        if stripped.endswith("\\"):
            in_continuation = True
            continuation_buf = [stripped[:-1].strip()]
            continue

        # Parse each SDC command
        _parse_sdc_line(stripped, result)

    return result


def _parse_sdc_line(line: str, result: dict):
    """Parse a single SDC line and add to result."""

    # create_clock
    m = re.search(r"create_clock\s+.*-name\s+(\S+)\s+.*-period\s+([\d.]+)", line)
    if m:
        name = m.group(1)
        period = float(m.group(2))
        result["clocks"][name] = {"period": period, "name": name, "line": line}
        return

    # create_generated_clock
    m = re.search(r"create_generated_clock\s+.*-name\s+(\S+)", line)
    if m:
        result["clocks"][m.group(1)] = {"period": None, "name": m.group(1), "generated": True, "line": line}
        return

    # set_clock_groups
    if "set_clock_groups" in line:
        result["clock_groups"].append(line)
        return

    # set_false_path
    if "set_false_path" in line:
        result["false_paths"].append(line)
        return

    # set_multicycle_path
    if "set_multicycle_path" in line:
        result["multicycle_paths"].append(line)
        return

    # set_input_delay
    if "set_input_delay" in line:
        result["input_delays"].append(line)
        return

    # set_output_delay
    if "set_output_delay" in line:
        result["output_delays"].append(line)
        return

    # set_max_delay
    if "set_max_delay" in line:
        result["max_delays"].append(line)
        return

    # group_path
    if "group_path" in line:
        result["path_groups"].append(line)
        return

    # set_case_analysis
    if "set_case_analysis" in line:
        result["case_analysis"].append(line)
        return

    # set_operating_conditions
    if "set_operating_conditions" in line:
        result["operating_conditions"].append(line)
        return


# ── SDC Diff Engine ─────────────────────────────────────────────────────────

def diff_sdcs(baseline_path: str, candidate_path: str) -> dict:
    """Compare two SDC files and identify all changes.

    Returns:
        {
            "clock_changes": [...],       # clock periods, new/removed clocks
            "removed_clock_groups": [...], # constraints that were removed
            "added_constraints": [...],    # new constraints added
            "removed_constraints": [...],  # constraints removed
            "unchanged_constraints": [...],# constraints that didn't change
            "warning_changes": [...],      # implications for timing
            "changes_by_impact": {
                "high": [...],   # things likely to cause WNS/TNS changes
                "medium": [...], # things possibly affecting timing
                "low": [...]     # minor or cosmetic changes
            }
        }
    """
    baseline = parse_sdc_file(baseline_path)
    candidate = parse_sdc_file(candidate_path)

    if "error" in baseline:
        return {"error": baseline["error"], "diff": []}
    if "error" in candidate:
        return {"error": candidate["error"], "diff": []}

    diff = {
        "clock_changes": [],
        "removed_clock_groups": [],
        "added_constraints": [],
        "removed_constraints": [],
        "unchanged_constraints": [],
        "changes_by_impact": {"high": [], "medium": [], "low": []},
    }

    # Compare clocks
    _diff_clocks(baseline["clocks"], candidate["clocks"], diff)

    # Compare commented-out commands
    _diff_commented(baseline, candidate, diff)

    # Compare commands by type
    for cmd_type in ["false_paths", "multicycle_paths", "input_delays",
                     "output_delays", "max_delays", "path_groups",
                     "case_analysis", "operating_conditions"]:
        _diff_command_list(
            baseline.get(cmd_type, []),
            candidate.get(cmd_type, []),
            cmd_type, diff
        )

    # Classify impacts
    _classify_impacts(diff)

    return diff


def _diff_clocks(baseline_clocks: dict, candidate_clocks: dict, diff: dict):
    """Compare clock definitions between baseline and candidate."""
    all_clock_names = set(baseline_clocks.keys()) | set(candidate_clocks.keys())

    for name in all_clock_names:
        bl = baseline_clocks.get(name)
        ca = candidate_clocks.get(name)

        if bl is None:
            change = {
                "type": "clock_added",
                "clock": name,
                "details": f"New clock '{name}' added",
                "impact": "high",
                "candidate_line": ca["line"],
            }
            diff["clock_changes"].append(change)
            diff["changes_by_impact"]["high"].append(change)
        elif ca is None:
            change = {
                "type": "clock_removed",
                "clock": name,
                "details": f"Clock '{name}' was removed",
                "impact": "high",
                "baseline_line": bl["line"],
            }
            diff["clock_changes"].append(change)
            diff["changes_by_impact"]["high"].append(change)
        elif bl.get("period") != ca.get("period") and bl.get("period") is not None:
            delta = ca["period"] - bl["period"]
            pct = (delta / bl["period"]) * 100
            change = {
                "type": "clock_period_changed",
                "clock": name,
                "baseline_period": bl["period"],
                "candidate_period": ca["period"],
                "delta": delta,
                "delta_pct": round(pct, 1),
                "details": f"Clock '{name}' period changed: {bl['period']}ns -> {ca['period']}ns (+{delta:.3f}ns, {pct:.1f}%)",
                "impact": "high",
                "baseline_line": bl["line"],
                "candidate_line": ca["line"],
            }
            diff["clock_changes"].append(change)
            diff["changes_by_impact"]["high"].append(change)


def _diff_commented(baseline: dict, candidate: dict, diff: dict):
    """Find constraints that were commented out (disabled) in candidate.

    Only flags actual SDC commands that got commented out, not regular comments.
    Comments like '# CPU_CLK: 2.0ns period' are regular comments (descriptions).
    Comments like '# set_clock_groups -asynchronous ...' are commented-out commands.
    """
    CMD_PREFIXES = ["set_", "create_", "group_path"]
    # Filter to only lines that look like commented-out SDC commands
    bl_cmds = [l for l in baseline["commented_out"]
               if any(l.lstrip("#").lstrip().startswith(p) for p in CMD_PREFIXES)]
    ca_cmds = [l for l in candidate["commented_out"]
               if any(l.lstrip("#").lstrip().startswith(p) for p in CMD_PREFIXES)]

    bl_set = set(bl_cmds)
    ca_set = set(ca_cmds)

    for line in bl_set:
        clean = line.lstrip("#").strip()
        # If it was a command in baseline and is now commented out in candidate
        if line not in ca_set:
            continue  # was always commented out, skip
        # Check if clean version exists uncommented in candidate raw lines
        candidate_lines = [l.strip() for l in candidate["raw_lines"]]
        if clean not in candidate_lines:
            change = {
                "type": "constraint_commented_out",
                "details": f"SDC command was commented out: {clean}",
                "impact": "high",
                "line": clean,
            }
            diff["removed_constraints"].append(change)
            diff["changes_by_impact"]["high"].append(change)


def _diff_command_list(bl_list: list, ca_list: list, cmd_type: str, diff: dict):
    """Compare lists of SDC commands of the same type."""
    bl_set = set(bl_list)
    ca_set = set(ca_list)

    removed = bl_set - ca_set
    added = ca_set - bl_set

    for line in removed:
        change = {
            "type": f"{cmd_type}_removed",
            "details": f"Constraint removed: {line.strip()[:100]}",
            "impact": "medium",
            "line": line.strip()[:100],
        }
        diff["removed_constraints"].append(change)
        diff["changes_by_impact"]["medium"].append(change)

    for line in added:
        change = {
            "type": f"{cmd_type}_added",
            "details": f"New constraint added: {line.strip()[:100]}",
            "impact": "medium",
            "line": line.strip()[:100],
        }
        diff["added_constraints"].append(change)
        diff["changes_by_impact"]["medium"].append(change)

    unchanged = bl_set & ca_set
    diff["unchanged_constraints"].extend(list(unchanged)[:5])  # sample


def _classify_impacts(diff: dict):
    """Generate warning messages based on the diff."""
    warnings = []

    for change in diff["changes_by_impact"]["high"]:
        if change.get("type") == "clock_period_changed":
            name = change["clock"]
            new_period = change["candidate_period"]
            warnings.append(
                f"CRITICAL: Clock '{name}' period changed to {new_period}ns. "
                f"This directly affects timing for ALL paths in that clock domain. "
                f"Expected impact: WNS and TNS will change proportionally."
            )
        elif change.get("type") == "clock_removed":
            warnings.append(
                f"WARNING: Clock '{change['clock']}' was removed. "
                f"Previously timed paths in this domain are now unconstrained."
            )
        elif change.get("type") == "clock_added":
            warnings.append(
                f"INFO: New clock '{change['clock']}' added. "
                f"New paths in this domain will now be timed."
            )
        elif "commented_out" in change.get("type", ""):
            warnings.append(
                f"WARNING: A constraint was commented out: {change['details'][:80]}. "
                f"This may allow previously-blocked paths to become critical."
            )

    for change in diff["changes_by_impact"]["medium"]:
        if "clock_groups" in change.get("type", ""):
            warnings.append(
                "WARNING: Clock group relationship changed. "
                "False path crossings between domains may now be checked."
            )
        elif "multicycle" in change.get("type", ""):
            warnings.append("INFO: Multicycle path exception changed. Setup/hold timing relaxed differently.")

    diff["warning_changes"] = warnings


# ── CLI Entry Point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json, sys
    if len(sys.argv) != 3:
        print("Usage: python sdc_diff.py <baseline.sdc> <candidate.sdc>")
        sys.exit(1)
    result = diff_sdcs(sys.argv[1], sys.argv[2])
    print(json.dumps(result, indent=2))
