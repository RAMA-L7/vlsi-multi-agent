"""WEFT PnR Mission Control Worker — wraps agents/pnr-mission-control."""

from orchestration.workers.agent_runner import load_agent_result
from orchestration.workers.base_worker import BaseWorker


class PnRWorker(BaseWorker):
    """Place-and-route run analysis worker (utilization/wirelength/slack/DRC)."""

    worker_id = "pnr-mission-control"
    worker_name = "PnR Mission Control"
    description = "Floorplan-through-routing run ops: congestion, utilization, wirelength growth"
    required_inputs = ["candidate_log"]

    def run(self) -> dict:
        return load_agent_result(
            "agents/pnr-mission-control", "PnRMissionControlAgent",
            self.task, self.work_dir, self.worker_id)

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        if task.get("worker_id") == cls.worker_id or task.get("agent_id") == cls.worker_id:
            return True
        return bool(task.get("candidate_log") or task.get("pnr_log"))
