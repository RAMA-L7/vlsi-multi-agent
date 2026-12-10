"""WEFT Power Integrity Worker — wraps agents/power-reliability-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class PowerWorker(BaseWorker):
    """Power/IR/EM analysis worker."""

    worker_id = "power-integrity-agent"
    worker_name = "Power Integrity & Reliability Agent"
    description = "IR/EM/thermal/aging coverage: power growth, leakage share, IR drop, EM violations"
    required_inputs = ["power_report"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/power-reliability-agent", "PowerIntegrityAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("power_report") or task.get("ir_report"))
