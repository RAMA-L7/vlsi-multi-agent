from __future__ import annotations

from ..contracts import AgentCapability, ResultContract, TaskContract
from ..contracts.enums import Caller, ExecutionMode
from ..registry import AgentRegistry


class DelegationBoundaryError(ValueError):
    """Raised when a caller attempts to bypass orchestration authority."""


class VlsiFlowOrchestrator:
    def __init__(self, registry: AgentRegistry) -> None:
        self._registry = registry

    @property
    def capabilities(self) -> tuple[AgentCapability, ...]:
        return self._registry.capabilities

    def candidates(self, task: TaskContract) -> tuple[str, ...]:
        self._validate_orchestrated_authority(task)
        return self._registry.candidate_ids(task)

    async def delegate(
        self,
        task: TaskContract,
        *,
        agent_id: str,
    ) -> ResultContract:
        self._validate_orchestrated_authority(task)
        return await self._registry.delegate(agent_id, task)

    @staticmethod
    def _validate_orchestrated_authority(task: TaskContract) -> None:
        if (
            task.execution_mode is not ExecutionMode.ORCHESTRATED
            or task.caller is not Caller.VLSI_FLOW_ORCHESTRATOR
        ):
            raise DelegationBoundaryError(
                "the VLSI Flow Orchestrator only accepts orchestrated tasks "
                "called by the orchestrator"
            )
