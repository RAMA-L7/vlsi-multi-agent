from __future__ import annotations

import asyncio
import math

from ..contracts.capability import AgentCapability
from ..contracts.enums import Caller, ExecutionMode, ResultStatus
from ..contracts.result import ResultContract
from ..contracts.task import TaskContract
from ..registry import AgentRegistry
from .governance import (
    AttemptStatus,
    OrchestrationBatchRun,
    OrchestrationExecutionState,
    OrchestrationPlan,
    OrchestrationWorker,
    WorkerAttempt,
    WorkerExecution,
    WorkerStatus,
    detect_result_conflicts,
    final_execution_state,
)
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
            worker = OrchestrationWorker(
                worker_id=task.task_id,
                agent_id=agent_id,
                task=task,
            )
            worker_execution = await self._execute_worker(
                worker,
                timeout_seconds=timeout_seconds,
            )

            if worker_execution.result is not None:
                return run.transition(
                    state_for_result(worker_execution.result),
                    result=worker_execution.result,
                )
            if worker_execution.status is WorkerStatus.TIMED_OUT:
                return run.transition(
                    OrchestrationState.TIMED_OUT,
                    error=worker_execution.error,
                )
            return run.transition(
                OrchestrationState.FAILED,
                error=worker_execution.error,
            )
        except Exception as error:
            return run.transition(
                OrchestrationState.FAILED,
                error=f"{type(error).__name__}: {error}",
            )

    async def execute_plan(
        self,
        plan: OrchestrationPlan,
        *,
        timeout_seconds: float | None = None,
    ) -> OrchestrationBatchRun:
        """Execute a validated dependency graph with bounded worker governance."""

        run = OrchestrationBatchRun.create(plan.plan_id)
        run = run.transition(OrchestrationExecutionState.VALIDATED)

        try:
            for worker in plan.workers:
                self._resolve_timeout(worker.task, timeout_seconds)
        except Exception as error:
            return run.transition(
                OrchestrationExecutionState.FAILED,
                error=f"{type(error).__name__}: {error}",
            )

        preflight_errors: list[str] = []
        for worker in plan.workers:
            try:
                self._validate_orchestrated_authority(worker.task)
                candidates = self._registry.candidate_ids(worker.task)
                if worker.agent_id not in candidates:
                    preflight_errors.append(
                        f"{worker.worker_id}: agent {worker.agent_id} is not eligible "
                        f"for task {worker.task.task_id}"
                    )
            except Exception as error:
                preflight_errors.append(
                    f"{worker.worker_id}: {type(error).__name__}: {error}"
                )

        if preflight_errors:
            blocked_runs = tuple(
                WorkerExecution.blocked(worker, error)
                for worker, error in sorted(
                    zip(plan.workers, preflight_errors, strict=True),
                    key=lambda item: item[0].worker_id,
                )
            )
            return run.transition(
                OrchestrationExecutionState.BLOCKED,
                worker_runs=blocked_runs,
                error="; ".join(preflight_errors),
            )

        run = run.transition(OrchestrationExecutionState.EXECUTING)
        worker_runs: dict[str, WorkerExecution] = {}
        completed_results: dict[str, ResultContract] = {}

        try:
            for layer in plan.topological_layers():
                ready_workers: list[OrchestrationWorker] = []

                for worker in layer:
                    unmet_dependencies = [
                        worker_runs[dependency_id]
                        for dependency_id in worker.depends_on
                        if (
                            dependency_id not in worker_runs
                            or worker_runs[dependency_id].status
                            is not WorkerStatus.COMPLETED
                        )
                    ]
                    if unmet_dependencies:
                        dependency_errors = ", ".join(
                            f"{dependency.worker_id}={dependency.status.value}"
                            for dependency in unmet_dependencies
                        )
                        worker_runs[worker.worker_id] = WorkerExecution.blocked(
                            worker,
                            "dependencies did not complete successfully: "
                            f"{dependency_errors}",
                        )
                    else:
                        ready_workers.append(worker)

                if ready_workers:
                    layer_runs = await asyncio.gather(
                        *(
                            self._execute_worker(
                                worker,
                                timeout_seconds=timeout_seconds,
                            )
                            for worker in ready_workers
                        ),
                    )
                    for worker_execution in layer_runs:
                        worker_runs[worker_execution.worker_id] = worker_execution
                        if (
                            worker_execution.status is WorkerStatus.COMPLETED
                            and worker_execution.result is not None
                        ):
                            completed_results[worker_execution.worker_id] = (
                                worker_execution.result
                            )

                conflicts = detect_result_conflicts(tuple(completed_results.items()))
                if conflicts:
                    conflict_ids = ", ".join(
                        conflict.finding_id for conflict in conflicts
                    )
                    for worker in plan.workers:
                        if worker.worker_id not in worker_runs:
                            worker_runs[worker.worker_id] = WorkerExecution.blocked(
                                worker,
                                "execution halted after conflicting results: "
                                f"{conflict_ids}",
                            )
                    break

            ordered_worker_runs = tuple(
                worker_runs[worker.worker_id]
                for worker in sorted(
                    plan.workers,
                    key=lambda item: item.worker_id,
                )
            )
            conflicts = detect_result_conflicts(tuple(completed_results.items()))
            run = run.transition(OrchestrationExecutionState.AGGREGATING)
            return run.transition(
                final_execution_state(ordered_worker_runs, conflicts),
                worker_runs=ordered_worker_runs,
                conflicts=conflicts,
            )
        except Exception as error:
            partial_runs = tuple(
                worker_runs[worker_id]
                for worker_id in sorted(worker_runs)
            )
            return run.transition(
                OrchestrationExecutionState.FAILED,
                worker_runs=partial_runs,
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

    async def _execute_worker(
        self,
        worker: OrchestrationWorker,
        *,
        timeout_seconds: float | None,
    ) -> WorkerExecution:
        timeout = self._resolve_timeout(worker.task, timeout_seconds)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        attempts: list[WorkerAttempt] = []
        max_attempts = worker.task.resource_budget.max_retries + 1
        last_error = ""
        last_status = WorkerStatus.FAILED

        for attempt_number in range(1, max_attempts + 1):
            remaining = deadline - loop.time()
            if remaining <= 0:
                status = AttemptStatus.TIMED_OUT
                last_status = WorkerStatus.TIMED_OUT
                last_error = (
                    f"delegation to {worker.agent_id} exceeded {timeout:g} seconds "
                    f"for task {worker.task.task_id}"
                )
            else:
                try:
                    result = await asyncio.wait_for(
                        self.delegate(
                            worker.task,
                            agent_id=worker.agent_id,
                        ),
                        timeout=remaining,
                    )
                except asyncio.TimeoutError:
                    status = AttemptStatus.TIMED_OUT
                    last_status = WorkerStatus.TIMED_OUT
                    last_error = (
                        f"delegation to {worker.agent_id} exceeded {timeout:g} "
                        f"seconds for task {worker.task.task_id}"
                    )
                except Exception as error:
                    status = AttemptStatus.FAILED
                    last_status = WorkerStatus.FAILED
                    last_error = f"{type(error).__name__}: {error}"
                else:
                    attempts.append(
                        WorkerAttempt(
                            worker_id=worker.worker_id,
                            attempt_number=attempt_number,
                            status=AttemptStatus.SUCCEEDED,
                            result=result,
                        ),
                    )
                    return WorkerExecution(
                        worker_id=worker.worker_id,
                        agent_id=worker.agent_id,
                        task_id=worker.task.task_id,
                        depends_on=worker.depends_on,
                        status=(
                            WorkerStatus.COMPLETED
                            if result.status is ResultStatus.COMPLETED
                            else (
                                WorkerStatus.INSUFFICIENT_EVIDENCE
                                if result.status
                                is ResultStatus.INSUFFICIENT_EVIDENCE
                                else (
                                    WorkerStatus.NEEDS_APPROVAL
                                    if result.status is ResultStatus.NEEDS_APPROVAL
                                    else WorkerStatus.BLOCKED
                                )
                            )
                        ),
                        attempts=tuple(attempts),
                        result=result,
                    )

            attempts.append(
                WorkerAttempt(
                    worker_id=worker.worker_id,
                    attempt_number=attempt_number,
                    status=status,
                    error=last_error,
                ),
            )

        return WorkerExecution(
            worker_id=worker.worker_id,
            agent_id=worker.agent_id,
            task_id=worker.task.task_id,
            depends_on=worker.depends_on,
            status=last_status,
            attempts=tuple(attempts),
            error=last_error,
        )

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
