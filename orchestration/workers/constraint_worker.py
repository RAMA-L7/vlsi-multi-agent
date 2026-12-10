"""
WEFT Constraint Intent Worker — real implementation.

Wraps agents/constraint-intent-agent: deterministic SDC audit (clocks,
generated clocks, delays, exceptions, clock groups) + baseline diff.
(Replaces the previous stub.)
"""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class ConstraintWorker(BaseWorker):
    """Constraint Intent analysis worker (SDC semantics + coverage)."""

    worker_id = "constraint-intent-agent"
    worker_name = "Constraint Intent Agent"
    description = "SDC semantics, exception coverage, block/top consistency"
    required_inputs = ["candidate_sdc"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/constraint-intent-agent", "ConstraintIntentAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("candidate_sdc") or task.get("sdc_path"))
