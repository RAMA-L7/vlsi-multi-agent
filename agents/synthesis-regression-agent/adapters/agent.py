#!/usr/bin/env python3
"""
Synthesis Regression Agent — Main Entry Point.

Compares synthesis QoR between two design revisions, attributes regressions,
and recommends bounded experiments.

Usage:
    # Standalone mode
    python agent.py \
        --mode standalone \
        --task task.json \
        --output result.json

    # Orchestrated mode
    python agent.py \
        --mode orchestrated \
        --task task.json \
        --output result.json
"""

import argparse
import importlib.util
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

# Trajectory recording
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "trajectories"))
try:
    from recorder import TrajectoryRecorder
    _HAS_TRAJECTORY = True
except ImportError:
    _HAS_TRAJECTORY = False

# ---------------------------------------------------------------------------
# Skill imports — use importlib to handle hyphenated directory names
# ---------------------------------------------------------------------------

_SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"

def _load_skill_script(skill_name: str, script_module: str):
    """Load a Python script from a skill directory using importlib.
    Handles hyphens in directory names (e.g. 'manifest-preflight')."""
    script_path = _SKILLS_DIR / skill_name / "scripts" / f"{script_module}.py"
    if not script_path.exists():
        return None
    spec = importlib.util.spec_from_file_location(
        f"{skill_name}.{script_module}", str(script_path)
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_manifest_preflight(baseline_manifest, candidate_manifest, work_dir):
    """Load and run the manifest-preflight deterministic skill."""
    mod = _load_skill_script("manifest-preflight", "validate_manifest")
    if mod:
        return mod.validate_manifests(baseline_manifest, candidate_manifest, work_dir)
    return {"status": "error", "ready_for_comparison": False,
            "findings": [{"severity": "error", "type": "import_failed",
                          "message": "manifest-preflight skill not found"}]}

def load_normalize_warnings(report_path, tool_type):
    """Normalize synthesis warnings from log file (falls back to default)."""
    try:
        mod = _load_skill_script("synthesis-log-normalizer", "normalize_log")
        if mod:
            return mod.normalize_synthesis_warnings(report_path, tool_type)
    except Exception:
        pass
    return default_normalize_warnings(report_path)

def extract_qor_metrics(report_dir, tool_type):
    """Extract QoR metrics from synthesis reports (falls back to default)."""
    try:
        mod = _load_skill_script("qor-delta-analysis", "extract_qor")
        if mod:
            return mod.extract_metrics(report_dir, tool_type)
    except Exception:
        pass
    return default_extract_qor(report_dir)

def compare_metrics(baseline_metrics, candidate_metrics):
    """Compare baseline vs candidate QoR metrics (falls back to default)."""
    try:
        mod = _load_skill_script("qor-delta-analysis", "compare_qor")
        if mod:
            return mod.compare_metric_sets(baseline_metrics, candidate_metrics)
    except Exception:
        pass
    return default_compare_metrics(baseline_metrics, candidate_metrics)


# ---------------------------------------------------------------------------
# Default implementations (used when skill-specific scripts aren't installed)
# ---------------------------------------------------------------------------


def default_normalize_warnings(report_path):
    """Basic warning extraction fallback."""
    import re
    warnings = []
    path = Path(report_path)
    if not path.exists():
        return {"status": "error", "error": "report_not_found", "warnings": []}

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for i, line in enumerate(f, 1):
            if re.search(r"warning|warn", line.lower()):
                warnings.append({
                    "line": i,
                    "text": line.strip()[:200],
                    "severity": "unknown"
                })

    return {
        "status": "ok",
        "tool_type": "unknown",
        "total_warnings": len(warnings),
        "warnings": warnings,
        "parse_confidence": 0.7,
        "note": "Used fallback parser — install synthesis-log-normalizer for better results"
    }


def default_extract_qor(report_dir):
    """Basic QoR extraction fallback."""
    import re
    metrics = {
        "wns": None, "tns": None, "area": None, "power": None,
        "cell_count": None, "congestion_score": None, "timing_met_ratio": None
    }
    report_dir = Path(report_dir)

    # Try to extract from timing report
    timing_report = report_dir / "timing.rpt"
    if timing_report.exists():
        with open(timing_report, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        for m in re.finditer(r"(WNS|TNS|Total\s+Negative\s+Slack)\s*[:=]\s*([-\d.]+)", content):
            label = m.group(1).lower()
            val = float(m.group(2))
            if "wns" in label or label == "wns":
                metrics["wns"] = val
            elif "tns" in label or label == "tns":
                metrics["tns"] = val

    # Try to extract from area report
    area_report = report_dir / "area.rpt"
    if area_report.exists():
        with open(area_report, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        for m in re.finditer(r"(Combinational|Sequential|Total cell area)\s*[:=]\s*([\d.]+)", content):
            val = float(m.group(2))
            if "total" in m.group(1).lower():
                metrics["area"] = val
        for m in re.finditer(r"Number\s+of\s+cells\s*[:=]\s*(\d+)", content):
            metrics["cell_count"] = int(m.group(1))

    # Try power report
    power_report = report_dir / "power.rpt"
    if power_report.exists():
        with open(power_report, "r", encoding="utf-8", errors="replace") as f:
            content = f.read()
        for m in re.finditer(r"(Total Power|Total\s+power)\s*[:=]\s*([\d.]+)\s*mW", content):
            metrics["power"] = float(m.group(2))

    return {
        "status": "ok" if any(v is not None for v in metrics.values()) else "empty",
        "metrics": metrics,
        "report_dir": str(report_dir),
        "note": "Used fallback parser — install qor-delta-analysis for better results"
    }


def default_compare_metrics(baseline, candidate):
    """Basic metrics comparison fallback."""
    deltas = []
    thresholds = {
        "wns": 0.02,       # 20ps
        "tns": 5.0,         # 5ns
        "area": 0.01,       # 1%
        "power": 0.05,      # 5%
        "cell_count": 0.02  # 2%
    }

    for metric, threshold in thresholds.items():
        bv = baseline.get(metric)
        cv = candidate.get(metric)
        if bv is None or cv is None:
            continue

        if bv == 0:
            delta_pct = 0
        else:
            delta_pct = abs(cv - bv) / max(abs(bv), 1e-10)

        is_regression = False
        if metric in ("wns", "tns"):
            is_regression = cv < bv  # More negative = worse
        else:
            is_regression = cv > bv  # Larger area/power/cells = worse

        significant = delta_pct > threshold or (metric in ("wns", "tns") and abs(cv - bv) > threshold)

        if significant:
            deltas.append({
                "metric": metric,
                "baseline_value": bv,
                "candidate_value": cv,
                "delta": cv - bv,
                "delta_pct": round(delta_pct * 100, 2),
                "regression": is_regression,
                "significant": True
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
        "regressions_count": regressions,
        "improvements_count": improvements
    }


# ---------------------------------------------------------------------------
# Agent Core
# ---------------------------------------------------------------------------


class SynthesisRegressionAgent:
    """Core agent that compares synthesis QoR between revisions."""

    def __init__(self, task: dict, work_dir: str = "."):
        self.task = task
        self.work_dir = work_dir
        self.findings = []
        self.stale_artifacts = []
        self.trajectory = TrajectoryRecorder(task.get("task_id", "unknown")) if _HAS_TRAJECTORY else None

    def run(self) -> dict:
        """Execute the full analysis pipeline."""
        traj = self.trajectory

        # Step 1: Validate manifests
        if traj: traj.step("manifest_preflight",
            input_data={"baseline": self.task["baseline_revision"].get("manifest_path"),
                       "candidate": self.task["candidate_revision"].get("manifest_path")},
            description="Validated run manifests for completeness",
            artifacts_accessed=["baseline_manifest", "candidate_manifest"],
            is_critical=True)

        manifest_result = self._step_validate_manifests()

        if traj: traj.step("manifest_preflight",
            output_data={"status": manifest_result.get("status"),
                        "ready": manifest_result.get("ready_for_comparison")},
            confidence=0.95 if manifest_result.get("ready_for_comparison") else 0.0)

        if not manifest_result["ready_for_comparison"]:
            if traj: traj.finish(status="blocked", verdict="manifest_validation_failed")
            return self._build_incomplete_result(manifest_result)

        # Step 2: SDC diff
        if traj: traj.step("sdc_diff",
            description="Comparing baseline vs candidate SDC constraint files",
            artifacts_accessed=["baseline.sdc", "candidate.sdc"],
            is_critical=True)

        # Step 3: Warning diff
        if traj: traj.step("warning_diff",
            description="Comparing baseline vs candidate warning logs",
            artifacts_accessed=["baseline_warnings.log", "candidate_warnings.log"],
            is_critical=False)

        self._step_extract_warnings()

        # Step 4: Extract QoR metrics
        if traj: traj.step("qor_extraction",
            description="Extracting timing, area, and power metrics from reports",
            artifacts_accessed=["baseline_timing.rpt", "candidate_timing.rpt",
                               "baseline_area.rpt", "candidate_area.rpt",
                               "baseline_power.rpt", "candidate_power.rpt"],
            is_critical=True)

        qor_result = self._step_extract_qor()

        if traj: traj.step("qor_extraction",
            output_data={"baseline": qor_result.get("baseline"),
                        "candidate": qor_result.get("candidate"),
                        "status": qor_result.get("status")},
            confidence=0.9 if qor_result.get("status") == "ok" else 0.0)

        if qor_result["status"] == "error":
            if traj: traj.finish(status="insufficient_evidence", verdict="qor_extraction_failed")
            return self._build_insufficient_result(qor_result)

        # Step 5: Compare + Attribute
        if traj: traj.step("attribution_engine",
            description="Cross-referencing SDC diff + warnings + QoR for root cause attribution",
            artifacts_accessed=[],
            is_critical=True)

        comparison = self._step_compare_and_attribute(qor_result)

        # Record attribution result
        attr = comparison.get("attribution", {})
        if traj and attr.get("hypotheses"):
            best = attr["hypotheses"][0]
            traj.step("attribution_engine",
                input_data={"hypotheses": len(attr["hypotheses"]),
                           "evidence": len(attr.get("evidence_chain", [])),
                           "cross_refs": len(attr.get("cross_references", []))},
                output_data={"top_hypothesis": best.get("cause", ""),
                            "confidence": best.get("confidence", 0)},
                confidence=best.get("confidence", 0.7))

        # Step 6: Build final result
        return self._build_completed_result(comparison)

    def _resolve(self, path: str) -> str:
        """Resolve a relative path against work_dir."""
        if os.path.isabs(path):
            return path
        return os.path.normpath(os.path.join(self.work_dir, path))

    def _step_validate_manifests(self) -> dict:
        """Step 1: Pre-flight manifest validation."""
        baseline_path = self._resolve(self.task["baseline_revision"].get("manifest_path", ""))
        candidate_path = self._resolve(self.task["candidate_revision"].get("manifest_path", ""))
        return load_manifest_preflight(baseline_path, candidate_path, self.work_dir)

    def _step_extract_warnings(self):
        """Step 2: Extract and normalize synthesis warnings."""
        bl_manifest = self._resolve(self.task["baseline_revision"].get("manifest_path", ""))
        ca_manifest = self._resolve(self.task["candidate_revision"].get("manifest_path", ""))
        warnings_baseline = load_normalize_warnings(
            str(Path(bl_manifest).parent / "warnings.log"), "unknown"
        )
        warnings_candidate = load_normalize_warnings(
            str(Path(ca_manifest).parent / "warnings.log"), "unknown"
        )

        if warnings_baseline.get("status") == "error":
            self.findings.append({
                "severity": "warning",
                "detail": "Could not parse baseline warnings log"
            })

        self.warnings = {
            "baseline": warnings_baseline,
            "candidate": warnings_candidate
        }

    def _step_extract_qor(self) -> dict:
        """Step 3: Extract QoR metrics from both runs."""
        bl_manifest = self._resolve(self.task["baseline_revision"].get("manifest_path", ""))
        ca_manifest = self._resolve(self.task["candidate_revision"].get("manifest_path", ""))
        baseline_dir = str(Path(bl_manifest).parent)
        candidate_dir = str(Path(ca_manifest).parent)

        tool = self.task.get("tool_type", "unknown")
        baseline_metrics = extract_qor_metrics(baseline_dir, tool)
        candidate_metrics = extract_qor_metrics(candidate_dir, tool)

        if baseline_metrics["status"] == "empty":
            return {
                "status": "error",
                "error": "Could not extract QoR metrics from baseline reports",
                "detail": "Check that timing.rpt, area.rpt, and power.rpt exist"
            }

        if candidate_metrics["status"] == "empty":
            return {
                "status": "error",
                "error": "Could not extract QoR metrics from candidate reports",
                "detail": "Check that timing.rpt, area.rpt, and power.rpt exist"
            }

        return {
            "status": "ok",
            "baseline": baseline_metrics["metrics"],
            "candidate": candidate_metrics["metrics"],
            "baseline_parser_note": baseline_metrics.get("note"),
            "candidate_parser_note": candidate_metrics.get("note"),
        }

    def _step_compare_and_attribute(self, qor_result: dict) -> dict:
        """Steps 4-5: Compare metrics and attribute root causes using real file analysis."""
        comparison = compare_metrics(qor_result["baseline"], qor_result["candidate"])

        # Run SDC diff — real constraint file analysis
        sdc_diff_result = self._step_sdc_diff()

        # Run warning diff — real warning log comparison
        warning_diff_result = self._step_warning_diff()

        # Cross-reference all evidence
        attribution = self._step_cross_reference(
            sdc_diff_result, warning_diff_result, comparison
        )

        # Convert deltas to findings with evidence-based attribution
        findings = []
        for d in comparison["deltas"]:
            finding_id = f"F{len(findings) + 1:03d}"
            # Match this delta to the best hypothesis from the attribution engine
            best_hypothesis = self._match_hypothesis_to_metric(d["metric"], attribution["hypotheses"])
            # Gather evidence specific to this metric
            evidence_for_metric = self._gather_evidence_for_metric(d["metric"], attribution["evidence_chain"])

            findings.append({
                "id": finding_id,
                "severity": "high" if (d["regression"] and d["delta_pct"] > 10) else
                            "medium" if d["regression"] else
                            "low",
                "domain": "timing" if d["metric"] in ("wns", "tns") else
                          "area" if d["metric"] == "area" else
                          "power" if d["metric"] == "power" else
                          "general",
                "description": f"{d['metric'].upper()} {'degraded' if d['regression'] else 'improved'} "
                               f"by {abs(d['delta']):.3f} ({d['delta_pct']:.1f}%)",
                "metric": d["metric"],
                "baseline_value": d["baseline_value"],
                "candidate_value": d["candidate_value"],
                "delta": d["delta"],
                "confidence": best_hypothesis.get("confidence", 0.7) if best_hypothesis else 0.7,
                "evidence": evidence_for_metric,
                "root_cause_hypothesis": best_hypothesis["cause"] if best_hypothesis else "No evidence found for this regression",
                "owner": "design_engineer"
            })

        return {
            "findings": findings,
            "attribution": attribution,
            "summary": {
                "total_findings": len(findings),
                "regressions_detected": comparison["regressions_count"],
                "improvements_detected": comparison["improvements_count"],
                "no_change": 0,
                "overall_verdict": comparison["overall_verdict"],
                "verdict": comparison["overall_verdict"],
                "highest_severity": "high" if any(f["severity"] == "high" for f in findings) else
                                    "medium" if any(f["severity"] == "medium" for f in findings) else
                                    "low" if findings else "none"
            }
        }

    def _step_sdc_diff(self) -> dict:
        """Run SDC constraint diff — compares baseline vs candidate SDC files."""
        bl_manifest = self._resolve(self.task["baseline_revision"].get("manifest_path", ""))
        ca_manifest = self._resolve(self.task["candidate_revision"].get("manifest_path", ""))

        # Find SDC files from the manifest directories
        bl_sdc_dir = str(Path(bl_manifest).parent)
        ca_sdc_dir = str(Path(ca_manifest).parent)

        # Look for SDC files in the directories
        bl_sdc = self._find_sdc_file(bl_sdc_dir)
        ca_sdc = self._find_sdc_file(ca_sdc_dir)

        if not bl_sdc or not ca_sdc:
            return {"clock_changes": [], "changes_by_impact": {"high":[],"medium":[],"low":[]},
                    "removed_constraints": [], "warning_changes": [],
                    "note": f"SDC files not found (baseline={bl_sdc}, candidate={ca_sdc})"}

        mod = _load_skill_script("hierarchical-regression-attribution", "sdc_diff")
        if mod:
            return mod.diff_sdcs(bl_sdc, ca_sdc)
        return {"clock_changes": [], "changes_by_impact": {"high":[],"medium":[],"low":[]},
                "removed_constraints": [], "warning_changes": [], "note": "SDC diff script not found"}

    def _find_sdc_file(self, directory: str) -> str:
        """Find a .sdc file in the given directory."""
        import glob
        patterns = [os.path.join(directory, "*.sdc"), os.path.join(directory, "*.SDC")]
        for p in patterns:
            matches = glob.glob(p)
            if matches:
                return matches[0]
        return None

    def _step_warning_diff(self) -> dict:
        """Run warning log diff — compares baseline vs candidate warning files."""
        bl_manifest = self._resolve(self.task["baseline_revision"].get("manifest_path", ""))
        ca_manifest = self._resolve(self.task["candidate_revision"].get("manifest_path", ""))

        bl_warn = str(Path(bl_manifest).parent / "warnings.log")
        ca_warn = str(Path(ca_manifest).parent / "warnings.log")

        mod = _load_skill_script("hierarchical-regression-attribution", "warning_diff")
        if mod:
            return mod.diff_warnings(bl_warn, ca_warn)
        return {"new_warnings": [], "root_cause_hints": [], "note": "Warning diff script not found"}

    def _step_cross_reference(self, sdc_diff: dict, warning_diff: dict, qor_comparison: dict) -> dict:
        """Cross-reference all analysis results to generate evidence-based attribution."""
        mod = _load_skill_script("hierarchical-regression-attribution", "attribution_engine")
        if mod:
            return mod.cross_reference(sdc_diff, warning_diff, qor_comparison)
        return {"hypotheses": [], "evidence_chain": [], "insufficient_evidence": True,
                "attribution_confidence": 0.0}

    def _match_hypothesis_to_metric(self, metric: str, hypotheses: list) -> dict:
        """Find the best hypothesis for a specific metric regression."""
        timing_metrics = ("wns", "tns", "timing_met_ratio")
        area_metrics = ("area", "cell_count")
        power_metrics = ("power",)

        if metric in timing_metrics:
            # Look for clock-related or timing-related hypotheses
            for h in hypotheses:
                cause_lower = h.get("cause", "").lower()
                if any(kw in cause_lower for kw in ["clock", "sdc", "timing", "constraint"]):
                    return h
        elif metric in area_metrics:
            for h in hypotheses:
                cause_lower = h.get("cause", "").lower()
                if any(kw in cause_lower for kw in ["area", "cell", "rtl", "optimization"]):
                    return h
        elif metric in power_metrics:
            for h in hypotheses:
                cause_lower = h.get("cause", "").lower()
                if any(kw in cause_lower for kw in ["power", "clock gating", "activity"]):
                    return h

        # Fallback: return highest-confidence hypothesis
        if hypotheses:
            return max(hypotheses, key=lambda h: h.get("confidence", 0))
        return None

    def _gather_evidence_for_metric(self, metric: str, evidence_chain: list) -> list:
        """Gather evidence items relevant to a specific metric."""
        relevant = []
        for ev in evidence_chain:
            ev_text = (ev.get("finding", "") + " " + str(ev.get("evidence", {}))).lower()
            if metric in ev_text or metric.upper() in ev_text:
                relevant.append(f"[{ev['source']}] {ev['finding'][:120]}")
            elif any(kw in ev_text for kw in ["clock", "sdc", "timing"]):
                if metric in ("wns", "tns", "timing_met_ratio"):
                    relevant.append(f"[{ev['source']}] {ev['finding'][:120]}")
        return relevant

    def _build_incomplete_result(self, manifest_result: dict) -> dict:
        """Build result when manifest validation fails."""
        return {
            "status": "insufficient_evidence",
            "task_id": self.task.get("task_id", "unknown"),
            "findings": [],
            "summary": {
                "total_findings": 0,
                "regressions_detected": 0,
                "improvements_detected": 0,
                "no_change": 0,
                "overall_verdict": "inconclusive",
                "verdict": "inconclusive",
                "highest_severity": "none"
            },
            "stale_artifacts": self.stale_artifacts,
            "recommended_actions": [
                {"action": f, "owner": "design_engineer", "priority": "high"}
                for f in manifest_result.get("missing_fields", [])
            ],
            "confidence": {"value": 0.0, "basis": "Manifest validation failed"},
            "manifest_errors": manifest_result.get("findings", [])
        }

    def _build_insufficient_result(self, qor_result: dict) -> dict:
        """Build result when QoR extraction fails."""
        return {
            "status": "insufficient_evidence",
            "task_id": self.task.get("task_id", "unknown"),
            "findings": [],
            "summary": {
                "total_findings": 0,
                "regressions_detected": 0,
                "improvements_detected": 0,
                "no_change": 0,
                "overall_verdict": "inconclusive",
                "verdict": "inconclusive",
                "highest_severity": "none"
            },
            "recommended_actions": [
                {"action": qor_result.get("error", "Unknown error"), "owner": "design_engineer", "priority": "high"}
            ],
            "confidence": {"value": 0.0, "basis": f"QoR extraction failed: {qor_result.get('error', '')}"},
            "extraction_errors": [qor_result.get("detail", "")]
        }

    def _build_completed_result(self, comparison: dict) -> dict:
        """Build final result after successful analysis. Saves trajectory."""
        attribution = comparison.get("attribution", {})

        # Finish and save trajectory
        traj = self.trajectory
        if traj:
            best_conf = attribution.get("attribution_confidence", 0.85)
            traj.finish(
                status="completed",
                verdict=comparison["summary"]["overall_verdict"],
                total_confidence=best_conf,
            )
            # Trajectories live beside this adapter, regardless of work_dir
            # (previously hardcoded work_dir/"vlsi-multi-agent-system"/...,
            # which created a nested duplicate tree when work_dir was the repo root).
            traj_path = Path(__file__).resolve().parent.parent / "trajectories" / f"{traj.run_id}.json"
            traj.save(str(traj_path))
        recommended_actions = []
        for finding in comparison["findings"]:
            if finding["severity"] in ("high", "medium"):
                recommended_actions.append({
                    "action": f"Investigate {finding['metric'].upper()} regression: {finding['root_cause_hypothesis']}",
                    "owner": finding.get("owner", "design_engineer"),
                    "priority": finding["severity"]
                })

        # Dynamic confidence from attribution engine
        attr_confidence = attribution.get("attribution_confidence", 0)
        findings_count = comparison["summary"]["total_findings"]
        overall_confidence = attr_confidence if attr_confidence > 0 else (0.85 if findings_count > 0 else 0.95)
        confidence_basis = f"Based on {attribution.get('summary', {}).get('hypothesis_count', 0)} hypotheses from {len(attribution.get('evidence_chain', []))} evidence items across SDC diff, warning diff, and QoR comparison"

        return {
            "status": "completed",
            "task_id": self.task.get("task_id", "unknown"),
            "findings": comparison["findings"],
            "summary": comparison["summary"],
            "attribution": attribution,
            "stale_artifacts": self.stale_artifacts,
            "recommended_actions": recommended_actions,
            "required_reruns": [],
            "required_approvals": [],
            "confidence": {
                "value": overall_confidence,
                "basis": confidence_basis
            },
            "unresolved_risks": [
                f"{comparison['summary']['regressions_detected']} metrics show regression requiring investigation"
            ] if comparison["summary"]["regressions_detected"] > 0 else []
        }


# ---------------------------------------------------------------------------
# CLI Entry Point
# ---------------------------------------------------------------------------


def main():
    parser = argparse.ArgumentParser(description="Synthesis Regression Agent")
    parser.add_argument("--mode", choices=["standalone", "orchestrated"],
                        default="standalone", help="Execution mode")
    parser.add_argument("--task", required=True, help="Path to task JSON file")
    parser.add_argument("--output", default="result.json", help="Path to write result JSON")
    parser.add_argument("--work-dir", default=".", help="Working directory")
    parser.add_argument("--pretty", action="store_true", default=True)

    args = parser.parse_args()

    # Load task
    with open(args.task, "r", encoding="utf-8") as f:
        task = json.load(f)

    # Set execution mode
    task["execution_mode"] = args.mode

    # Run agent
    agent = SynthesisRegressionAgent(task, args.work_dir)
    result = agent.run()

    # Add metadata
    result["agent_version"] = "0.1.0"
    result["execution_mode"] = args.mode
    result["caller"] = task.get("caller", "cli")

    # Write output
    indent = 2 if args.pretty else None
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=indent)

    print(f"Agent completed. Results written to {args.output}")
    print(f"Status: {result['status']}")
    print(f"Findings: {result['summary']['total_findings']}")
    print(f"Verdict: {result['summary']['overall_verdict']}")

    # Exit code
    status_map = {"completed": 0, "needs_approval": 0,
                   "blocked": 1, "insufficient_evidence": 1}
    sys.exit(status_map.get(result["status"], 1))


if __name__ == "__main__":
    main()
