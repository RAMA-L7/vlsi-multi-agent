"""WEFT Signoff Evidence Worker — wraps agents/signoff-evidence-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class SignoffWorker(BaseWorker):
    """Cross-stage tapeout evidence assembly (advisory ready_for_review)."""

    worker_id = "signoff-evidence-agent"
    worker_name = "Signoff Evidence Agent"
    description = "Cross-stage tapeout evidence checklist (advisory; human signs)"
    required_inputs = ["evidence_bundles"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/signoff-evidence-agent", "SignoffEvidenceAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("evidence_bundles"))
