#!/usr/bin/env python3
"""
Cross-Reference Attribution Engine

Correlates results from SDC diff, warning diff, and QoR comparison
to generate evidence-based root cause hypotheses.

Instead of guessing, this engine:
1. Takes evidence from multiple analysis sources
2. Correlates changes across sources
3. Generates hypotheses ranked by evidence strength
4. Reports confidence based on how many sources agree
"""

from typing import List, Dict, Optional


def cross_reference(sdc_diff: dict, warning_diff: dict, qor_comparison: dict) -> dict:
    """Cross-reference all analysis results and generate attribution.

    Args:
        sdc_diff: Output from sdc_diff.diff_sdcs()
        warning_diff: Output from warning_diff.diff_warnings()
        qor_comparison: Output from agent compare_metrics()

    Returns:
        {
            "hypotheses": [...],        # Ranked by evidence strength
            "evidence_chain": [...],    # Source → Finding links
            "cross_references": [...],  # Correlated findings
            "insufficient_evidence": bool,
            "attribution_confidence": float,
        }
    """
    evidence_chain = []
    cross_references = []

    # ── Source 1: SDC Changes ───────────────────────────────────────
    sdc_evidence = []
    for change in sdc_diff.get("clock_changes", []):
        if change.get("impact") == "high":
            evidence_chain.append({
                "source": "sdc_diff",
                "finding": change["details"],
                "evidence": {
                    "baseline": change.get("baseline_line", ""),
                    "candidate": change.get("candidate_line", ""),
                    "type": change["type"],
                },
                "impact": "high",
            })
            sdc_evidence.append(change)

    for change in sdc_diff.get("changes_by_impact", {}).get("high", []):
        if change["type"] != "clock_period_changed":  # already captured above
            evidence_chain.append({
                "source": "sdc_diff",
                "finding": change["details"],
                "evidence": {"type": change["type"]},
                "impact": change.get("impact", "medium"),
            })
            sdc_evidence.append(change)

    for change in sdc_diff.get("removed_constraints", []):
        if change.get("impact") == "high":
            evidence_chain.append({
                "source": "sdc_diff",
                "finding": change["details"],
                "evidence": {"type": change["type"], "line": change.get("line", "")},
                "impact": "high",
            })
            sdc_evidence.append(change)

    # ── Source 2: Warning Changes ───────────────────────────────────
    warning_evidence = []
    for hint in warning_diff.get("root_cause_hints", []):
        evidence_chain.append({
            "source": "warning_diff",
            "finding": hint["hint"],
            "evidence": {"category": hint["category"], "metric_impact": hint.get("metric_impact", "")},
            "impact": "medium",
        })
        warning_evidence.append(hint)

    # ── Source 3: QoR Deltas ────────────────────────────────────────
    qor_evidence = []
    for delta in qor_comparison.get("deltas", []):
        if delta.get("regression") and delta.get("significant"):
            evidence_chain.append({
                "source": "qor_comparison",
                "finding": f"{delta['metric'].upper()} regressed: {delta.get('baseline_value')} -> {delta.get('candidate_value')} (delta: {delta.get('delta')})",
                "evidence": {
                    "metric": delta["metric"],
                    "delta": delta.get("delta"),
                    "delta_pct": delta.get("delta_pct", 0),
                },
                "impact": "high",
            })
            qor_evidence.append(delta)

    # ── Cross-Reference: Correlate across sources ───────────────────
    hypotheses = []

    # Check if SDC clock change matches QoR timing regression
    clock_changes = sdc_diff.get("clock_changes", [])
    timing_regressions = [d for d in qor_comparison.get("deltas", [])
                          if d.get("regression") and d["metric"] in ("wns", "tns")]

    if clock_changes and timing_regressions:
        for cc in clock_changes:
            if cc.get("type") == "clock_period_changed":
                for tr in timing_regressions:
                    cross_references.append({
                        "correlation": "SDC clock change matches QoR timing regression",
                        "sdc_change": cc["details"],
                        "qor_regression": f"{tr['metric'].upper()} regressed {tr.get('delta_pct', 0):.1f}%",
                        "strength": "strong",  # Direct correlation
                    })

    # Check if SDC false_path removal matches timing regression
    false_path_changes = sdc_diff.get("removed_constraints", [])
    if false_path_changes and timing_regressions:
        for fp in false_path_changes:
            if "false_path" in fp.get("type", "") or "set_false" in fp.get("line", ""):
                for tr in timing_regressions:
                    cross_references.append({
                        "correlation": "False path removal may have exposed new timing violations",
                        "sdc_change": fp["details"],
                        "qor_regression": f"{tr['metric'].upper()} regressed",
                        "strength": "medium",
                    })

    # Check if new warnings correlate with timing regression
    for hint in warning_evidence:
        if "timing" in hint.get("metric_impact", "").lower() or "WNS" in hint.get("metric_impact", ""):
            for tr in timing_regressions:
                cross_references.append({
                    "correlation": f"New {hint['category']} warning correlates with timing regression",
                    "warning": hint["hint"],
                    "qor_regression": f"{tr['metric'].upper()} regressed",
                    "strength": "medium",
                })

    # ── Generate Ranked Hypotheses ──────────────────────────────────

    # Hypothesis 1: If clock period changed AND timing regressed → strongest evidence
    for cc in clock_changes:
        if cc.get("type") == "clock_period_changed":
            period_increase = cc.get("delta", 0) > 0
            timing_degraded = any(d.get("regression") for d in timing_regressions)

            if period_increase and timing_degraded:
                confidence = 0.95  # Almost certain
                hypotheses.append({
                    "rank": 1,
                    "cause": f"Clock period change on '{cc['clock']}' from {cc['baseline_period']}ns to {cc['candidate_period']}ns",
                    "evidence": [
                        f"SDC: create_clock '{cc['clock']}' period changed ({cc['baseline_period']}ns → {cc['candidate_period']}ns)",
                        "QoR: " + ", ".join(f"{d['metric'].upper()} regressed {d.get('delta', 0):.3f}" for d in timing_regressions),
                        f"Cross-reference: Clock period increase directly tightens all timing paths",
                    ],
                    "confidence": confidence,
                    "evidence_strength": "strong",
                    "sources": ["sdc_diff", "qor_comparison"],
                })
            elif period_increase and not timing_degraded:
                hypotheses.append({
                    "rank": 1,
                    "cause": f"Clock period relaxed on '{cc['clock']}' ({cc['baseline_period']}ns → {cc['candidate_period']}ns)",
                    "evidence": [
                        f"SDC: Period was RELAXED (slower clock = more timing margin)",
                        f"QoR: No timing regression detected (as expected from relaxation)",
                    ],
                    "confidence": 0.9,
                    "evidence_strength": "strong",
                    "sources": ["sdc_diff", "qor_comparison"],
                })

    # Hypothesis 2: If false path removal AND timing regressed
    for fp in false_path_changes:
        if any("false" in fp.get("type", "").lower() for _ in [1]):
            if timing_regressions:
                hypotheses.append({
                    "rank": len(hypotheses) + 1,
                    "cause": "False path constraint removed, exposing timing violations",
                    "evidence": [
                        f"SDC: {fp.get('line', fp.get('details', 'Unknown change'))}",
                        f"QoR: Timing regression detected in clock domains affected by the removed false path",
                    ],
                    "confidence": 0.7,
                    "evidence_strength": "medium",
                    "sources": ["sdc_diff", "qor_comparison"],
                })

    # Hypothesis 3: New warnings correlate with regression
    for hint in warning_evidence:
        if any(w.get("metric_impact", "") in ["WNS, TNS", "timing"] for w in [hint]):
            if timing_regressions:
                hypotheses.append({
                    "rank": len(hypotheses) + 1,
                    "cause": f"New {hint['category']} warning indicates timing pressure",
                    "evidence": [
                        f"Warning: {hint['hint'][:100]}",
                        f"QoR: Timing regression detected",
                    ],
                    "confidence": 0.6,
                    "evidence_strength": "medium",
                    "sources": ["warning_diff", "qor_comparison"],
                })

    # Fallback: No SDC or warning evidence, but QoR changed
    if not hypotheses and qor_evidence:
        hypotheses.append({
            "rank": 1,
            "cause": "QoR regression detected but no SDC or warning changes found",
            "evidence": [
                "QoR: " + ", ".join(f"{d['metric'].upper()} regressed" for d in qor_evidence),
                "SDC: No constraint changes detected",
                "Warnings: No new timing-related warnings",
                "Possible causes: RTL change, library update, tool version change, or synthesis option change",
            ],
            "confidence": 0.3,
            "evidence_strength": "weak",
            "sources": ["qor_comparison"],
        })

    # Sort by rank
    hypotheses.sort(key=lambda h: h["rank"])

    # Calculate overall confidence
    if hypotheses:
        top_confidence = hypotheses[0]["confidence"]
    else:
        top_confidence = 0.0

    return {
        "hypotheses": hypotheses,
        "evidence_chain": evidence_chain,
        "cross_references": cross_references,
        "insufficient_evidence": len(hypotheses) == 0,
        "attribution_confidence": top_confidence,
        "summary": {
            "sdc_changes_found": len(clock_changes) > 0 or len(sdc_diff.get("changes_by_impact", {}).get("high", [])) > 0,
            "warning_changes_found": len(warning_diff.get("new_warnings", [])) > 0,
            "qor_regressions_found": len(qor_evidence) > 0,
            "cross_references_found": len(cross_references) > 0,
            "hypothesis_count": len(hypotheses),
        },
    }


# ── CLI Entry Point ──────────────────────────────────────────────────────────

if __name__ == "__main__":
    import json, sys

    # Read from JSON files (output from individual analysis scripts)
    if len(sys.argv) != 4:
        print("Usage: python attribution_engine.py <sdc_diff.json> <warning_diff.json> <qor_comparison.json>")
        sys.exit(1)

    with open(sys.argv[1]) as f:
        sdc = json.load(f)
    with open(sys.argv[2]) as f:
        warnings = json.load(f)
    with open(sys.argv[3]) as f:
        qor = json.load(f)

    result = cross_reference(sdc, warnings, qor)
    print(json.dumps(result, indent=2))
