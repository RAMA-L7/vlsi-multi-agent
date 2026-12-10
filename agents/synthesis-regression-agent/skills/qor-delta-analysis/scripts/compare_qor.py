#!/usr/bin/env python3
"""QoR comparison of two metric sets (deterministic thresholds).

Timing metrics (wns/tns): more negative candidate = regression.
Size/power metrics: larger candidate = regression.
Significance thresholds: wns 20ps abs, tns 5ns abs, area 1%, power 5%, cells 2%.
"""

THRESHOLDS = {"wns": 0.02, "tns": 5.0, "area": 0.01, "power": 0.05, "cell_count": 0.02}
TIMING = ("wns", "tns")


def compare_metric_sets(baseline, candidate):
    deltas = []
    for metric, threshold in THRESHOLDS.items():
        bv, cv = baseline.get(metric), candidate.get(metric)
        if bv is None or cv is None:
            continue
        delta_pct = 0.0 if bv == 0 else abs(cv - bv) / max(abs(bv), 1e-10)
        is_regression = (cv < bv) if metric in TIMING else (cv > bv)
        significant = delta_pct > threshold or (metric in TIMING and abs(cv - bv) > threshold)
        if significant:
            deltas.append({
                "metric": metric,
                "baseline_value": bv,
                "candidate_value": cv,
                "delta": cv - bv,
                "delta_pct": round(delta_pct * 100, 2),
                "regression": is_regression,
                "significant": True,
            })

    regressions = sum(1 for d in deltas if d["regression"])
    improvements = sum(1 for d in deltas if not d["regression"])
    if regressions > 0:
        verdict = "regression_detected"
    elif improvements > 0:
        verdict = "improvement_detected"
    elif not deltas:
        verdict = "no_significant_change"
    else:
        verdict = "inconclusive"

    return {
        "deltas": deltas,
        "overall_verdict": verdict,
        "verdict": verdict,
        "regressions_count": regressions,
        "improvements_count": improvements,
        "summary": {
            "total_findings": len(deltas),
            "regressions_detected": regressions,
            "improvements_detected": improvements,
            "no_change": 0,
            "overall_verdict": verdict,
            "verdict": verdict,
            "highest_severity": "high" if regressions else ("low" if improvements else "none"),
        },
    }
