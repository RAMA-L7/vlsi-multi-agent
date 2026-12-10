"""WEFT Physical Verification Worker — wraps agents/physical-verification-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class PhysVerifWorker(BaseWorker):
    """DRC/LVS normalization + waiver governance worker."""

    worker_id = "physical-verification-agent"
    worker_name = "Physical Verification Agent"
    description = "DRC/LVS/PERC/waiver governance across OpenROAD/KLayout/Calibre/Pegasus results"
    required_inputs = ["drc_report"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/physical-verification-agent", "PhysicalVerificationAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("drc_report") or task.get("lvs_report"))
