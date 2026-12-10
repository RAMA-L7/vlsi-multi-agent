"""
WEFT STA Closure Worker — real implementation.

Wraps agents/sta-closure-agent: parses OpenSTA/PrimeTime/Tempus timing
reports, clusters violations, ranks the closure queue, diffs vs baseline.
(Replaces the previous stub.)
"""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class STAWorker(BaseWorker):
    """STA Closure analysis worker (timing path clustering + closure queue)."""

    worker_id = "sta-closure-agent"
    worker_name = "STA Closure Agent"
    description = "Timing path clustering, scenario deltas, closure queue"
    required_inputs = ["candidate_report"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/sta-closure-agent", "STAClosureAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("candidate_report") or task.get("timing_report"))
