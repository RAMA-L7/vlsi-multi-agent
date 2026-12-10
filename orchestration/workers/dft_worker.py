"""WEFT DFT Handoff Worker — wraps agents/dft-handoff-agent."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class DFTWorker(BaseWorker):
    """Scan-chain / fault-coverage handoff checker."""

    worker_id = "dft-handoff-agent"
    worker_name = "DFT Handoff Agent"
    description = "DFT intent consistency: scan chains intact, coverage vs target"
    required_inputs = ["scan_report"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/dft-handoff-agent", "DFTHandoffAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("scan_report") or task.get("dft_report"))
