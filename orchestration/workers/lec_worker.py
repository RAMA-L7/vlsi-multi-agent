"""WEFT LEC Triage Worker — wraps agents/lec-triage-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class LECWorker(BaseWorker):
    """Equivalence-failure classification worker."""

    worker_id = "lec-triage-agent"
    worker_name = "LEC Triage Agent"
    description = "Equivalence failure classification (inequivalent vs aborted points)"
    required_inputs = ["lec_report"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/lec-triage-agent", "LECTriageAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("lec_report"))
