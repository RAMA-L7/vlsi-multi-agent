"""WEFT ECO Revalidation Worker — wraps agents/eco-revalidation-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class ECOWorker(BaseWorker):
    """ECO blast-radius + minimum rerun planning worker."""

    worker_id = "eco-revalidation-agent"
    worker_name = "ECO Revalidation Agent"
    description = "Change blast radius and minimum rerun DAG after late changes"
    required_inputs = ["baseline_manifest", "candidate_manifest"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/eco-revalidation-agent", "ECORevalidationAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("baseline_manifest") and task.get("candidate_manifest")
                    and task.get("eco") is not None)
