"""
WEFT Synthesis Regression Worker.

Wraps the deterministic SynthesisRegressionAgent so it can be invoked
through the LangGraph Supervisor or standalone. The agent is loaded by
path (unique module name) so trajectories/attribution work unchanged.
"""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class SynthesisWorker(BaseWorker):
    """LangGraph-compatible wrapper around SynthesisRegressionAgent."""

    worker_id = "synthesis-regression-agent"
    worker_name = "Synthesis Regression Agent"
    description = "Compare synthesis QoR between revisions, attribute regressions"
    required_inputs = ["baseline_manifest", "candidate_manifest"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/synthesis-regression-agent", "SynthesisRegressionAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        """Return True if the task looks like a synthesis regression job."""
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        br = task.get("baseline_revision")
        cr = task.get("candidate_revision")
        if br and cr and "manifest_path" in br and "manifest_path" in cr:
            return True
        return bool(task.get("baseline_manifest") and task.get("candidate_manifest"))
