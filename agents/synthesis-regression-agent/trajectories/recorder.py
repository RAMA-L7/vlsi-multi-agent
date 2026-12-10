#!/usr/bin/env python3
"""
Trajectory Recorder — Logs every decision step the agent makes.

Records: tool calls, data read, conclusions drawn, confidence levels.
This is the "flight recorder" for the agent — full replay capability.

Usage:
    recorder = TrajectoryRecorder("run-001")
    recorder.step("validate_manifest", input={...}, output={...}, confidence=0.95)
    recorder.step("extract_qor", input={...}, output={...}, confidence=0.8)
    recorder.finish(status="completed", verdict="regression_detected")
    recorder.save("trajectory.json")
"""

import json
import time
import uuid
from pathlib import Path
from typing import Any, Optional


class TrajectoryRecorder:
    """Records every decision step in the agent's execution.

    Each step captures:
    - What was decided (input)
    - What tool was called (tool_name)
    - What happened (output/result)
    - How confident the agent was (confidence)
    - How long it took (duration_ms)
    - What data was read (artifacts_accessed)
    """

    def __init__(self, run_id: Optional[str] = None):
        self.run_id = run_id or f"run-{uuid.uuid4().hex[:8]}"
        self.steps = []
        self.start_time = time.time()
        self.end_time = None
        self.status = "running"
        self._step_start = None
        self._current_step = None

    def step(self, tool_name: str, input_data: Any = None, output_data: Any = None,
             confidence: float = 0.0, artifacts_accessed: list = None,
             description: str = "", is_critical: bool = False) -> dict:
        """Record a single decision step.

        Args:
            tool_name: Name of the tool/function called
            input_data: What the agent decided to do (the inputs)
            output_data: What the tool returned (the outputs)
            confidence: How confident the agent is in this step (0-1)
            artifacts_accessed: List of files/paths the agent read
            description: Human-readable description of what happened
            is_critical: Whether this step is critical to the final result

        Returns:
            The step record that was created
        """
        now = time.time()
        duration_ms = int((now - self._step_start) * 1000) if self._step_start else 0

        # Close previous step if open
        if self._current_step:
            self._current_step["duration_ms"] = duration_ms
            self._current_step["completed_at"] = now

        step_record = {
            "step_id": f"step-{len(self.steps) + 1:03d}",
            "tool_name": tool_name,
            "description": description,
            "input": self._safe_serialize(input_data),
            "output": self._safe_serialize(output_data),
            "confidence": confidence,
            "artifacts_accessed": artifacts_accessed or [],
            "is_critical": is_critical,
            "started_at": now,
            "completed_at": None,
            "duration_ms": 0,
        }

        self.steps.append(step_record)
        self._current_step = step_record
        self._step_start = now

        return step_record

    def finish(self, status: str = "completed", verdict: str = "",
               total_confidence: float = 0.0):
        """Mark the trajectory as complete."""
        now = time.time()
        if self._current_step:
            self._current_step["duration_ms"] = int((now - self._step_start) * 1000)
            self._current_step["completed_at"] = now

        self.end_time = now
        self.status = status
        self.verdict = verdict
        self.total_confidence = total_confidence
        self.total_duration_ms = int((self.end_time - self.start_time) * 1000)

    def save(self, filepath: str):
        """Save trajectory to a JSON file."""
        trajectory = self.to_dict()
        p = Path(filepath)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(trajectory, f, indent=2, default=str)

    def to_dict(self) -> dict:
        """Export trajectory as a dictionary."""
        return {
            "run_id": self.run_id,
            "status": self.status,
            "verdict": getattr(self, "verdict", ""),
            "total_confidence": getattr(self, "total_confidence", 0.0),
            "total_duration_ms": getattr(self, "total_duration_ms", 0),
            "start_time": self.start_time,
            "end_time": self.end_time,
            "steps": self.steps,
            "step_count": len(self.steps),
            "critical_steps": sum(1 for s in self.steps if s.get("is_critical")),
            "total_artifacts_accessed": list(set(
                a for s in self.steps for a in s.get("artifacts_accessed", [])
            )),
        }

    def _safe_serialize(self, data: Any) -> Any:
        """Safely serialize data for JSON output."""
        if data is None:
            return None
        if isinstance(data, (str, int, float, bool)):
            return data
        if isinstance(data, list):
            return [self._safe_serialize(item) for item in data[:50]]  # cap at 50 items
        if isinstance(data, dict):
            result = {}
            for k, v in list(data.items())[:30]:  # cap at 30 keys
                result[str(k)] = self._safe_serialize(v)
            return result
        return str(data)[:500]  # truncate long strings

    def get_summary(self) -> dict:
        """Get a quick summary of the trajectory."""
        return {
            "run_id": self.run_id,
            "status": self.status,
            "verdict": getattr(self, "verdict", ""),
            "steps": len(self.steps),
            "critical_steps": sum(1 for s in self.steps if s.get("is_critical")),
            "artifacts_read": len(set(
                a for s in self.steps for a in s.get("artifacts_accessed", [])
            )),
            "avg_confidence": sum(s["confidence"] for s in self.steps) / max(len(self.steps), 1),
            "duration_ms": getattr(self, "total_duration_ms", 0),
        }


# ── Convenience: Record an agent run ────────────────────────────────────────

def record_from_agent_result(result: dict, run_id: Optional[str] = None) -> TrajectoryRecorder:
    """Create a trajectory from a completed agent result (for testing/analysis).

    This reconstructs the trajectory from the structured result —
    useful when you want to analyze a completed run.
    """
    rec = TrajectoryRecorder(run_id or result.get("task_id", "unknown"))
    rec.status = result.get("status", "unknown")

    # Step 1: Manifest validation
    rec.step(
        tool_name="manifest_preflight",
        description="Validated run manifests for completeness",
        confidence=0.95,
        artifacts_accessed=["baseline_manifest", "candidate_manifest"],
        is_critical=True,
    )

    # Step 2: SDC diff (if attribution exists)
    attribution = result.get("attribution", {})
    if attribution.get("summary", {}).get("sdc_changes_found"):
        rec.step(
            tool_name="sdc_diff",
            description="Compared baseline vs candidate SDC constraint files",
            confidence=0.95,
            artifacts_accessed=["baseline.sdc", "candidate.sdc"],
            is_critical=True,
        )

    # Step 3: Warning diff
    if attribution.get("summary", {}).get("warning_changes_found"):
        rec.step(
            tool_name="warning_diff",
            description="Compared baseline vs candidate warning logs",
            confidence=0.85,
            artifacts_accessed=["baseline_warnings.log", "candidate_warnings.log"],
            is_critical=False,
        )

    # Step 4: QoR extraction + comparison
    rec.step(
        tool_name="qor_extraction",
        description="Extracted timing, area, and power metrics from reports",
        confidence=0.9,
        artifacts_accessed=["baseline_timing.rpt", "candidate_timing.rpt",
                           "baseline_area.rpt", "candidate_area.rpt",
                           "baseline_power.rpt", "candidate_power.rpt"],
        is_critical=True,
    )

    # Step 5: Cross-reference attribution
    if attribution.get("hypotheses"):
        best = attribution["hypotheses"][0]
        rec.step(
            tool_name="attribution_engine",
            description=f"Cross-referenced evidence → {best['cause']}",
            input_data={"hypotheses": len(attribution["hypotheses"]),
                       "evidence_items": len(attribution.get("evidence_chain", [])),
                       "cross_refs": len(attribution.get("cross_references", []))},
            output_data={"top_hypothesis": best["cause"],
                        "confidence": best["confidence"]},
            confidence=best["confidence"],
            is_critical=True,
        )

    rec.finish(
        status=result.get("status", "unknown"),
        verdict=result.get("summary", {}).get("overall_verdict", ""),
        total_confidence=result.get("confidence", {}).get("value", 0.0),
    )

    return rec
