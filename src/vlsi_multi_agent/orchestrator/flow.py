from __future__ import annotations

import asyncio
import math

from ..contracts import AgentCapability, ResultContract, TaskContract
from ..contracts.enums import Caller, ExecutionMode
from ..registry import AgentRegistry
from .state import (
    OrchestrationRun,
    OrchestrationState,
    state_for_result,
)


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

    async def execute_task(
        self,
        task: TaskContract,
        *,
        agent_id: str,
        timeout_seconds: float | None = None,
    ) -> OrchestrationRun:
        run = OrchestrationRun.create(task.task_id)
        try:
            self._validate_orchestrated_authority(task)
            run = run.transition(OrchestrationState.VALIDATED)

            timeout = self._resolve_timeout(task, timeout_seconds)
            candidates = self._registry.candidate_ids(task)
            if agent_id not in candidates:
                if candidates:
                    eligible = ", ".join(candidates)
                    error = (
                        f"selected agent {agent_id} is not eligible for task "
                        f"{task.task_id}; eligible agents: {eligible}"
                    )
                else:
                    error = (
                        "no registered specialist is eligible for task "
                        f"{task.task_id}"
                    )
                return run.transition(
                    OrchestrationState.BLOCKED,
                    error=error,
                )

            run = run.transition(
                OrchestrationState.ROUTED,
                selected_agent_id=agent_id,
            )
            run = run.transition(OrchestrationState.DELEGATING)
            result = await asyncio.wait_for(
                self.delegate(task, agent_id=agent_id),
                timeout=timeout,
            )
            return run.transition(
                state_for_result(result),
                result=result,
            )
        except asyncio.TimeoutError:
            return run.transition(
                OrchestrationState.TIMED_OUT,
                error=(
                    f"delegation to {agent_id} exceeded {timeout:g} seconds "
                    f"for task {task.task_id}"
                ),
            )
        except Exception as error:
            return run.transition(
                OrchestrationState.FAILED,
                error=f"{type(error).__name__}: {error}",
            )

    async def delegate(
        self,
        task: TaskContract,
        *,
        agent_id: str,
    ) -> ResultContract:
        self._validate_orchestrated_authority(task)
        return await self._registry.delegate(agent_id, task)

    @staticmethod
    def _resolve_timeout(
        task: TaskContract,
        timeout_seconds: float | None,
    ) -> float:
        timeout = (
            float(task.resource_budget.runtime_seconds)
            if timeout_seconds is None
            else float(timeout_seconds)
        )
        if not math.isfinite(timeout) or timeout < 0:
            raise ValueError("timeout_seconds must be a finite non-negative value")
        return timeout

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
