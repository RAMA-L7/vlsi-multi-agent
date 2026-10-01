from __future__ import annotations

from collections.abc import Iterable
from enum import Enum
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from ..contracts import ResultContract, TaskContract
from ..contracts.common import Identifier, NonEmptyText
from ..contracts.enums import Caller, ExecutionMode, ResultStatus
from ..contracts.result import ResultContract as StructuredResult


class OrchestrationExecutionState(str, Enum):
    """Explicit lifecycle states for a dependency-aware orchestration plan."""

    CREATED = "created"
    VALIDATED = "validated"
    EXECUTING = "executing"
    AGGREGATING = "aggregating"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_APPROVAL = "needs_approval"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
    CONFLICTED = "conflicted"


class WorkerStatus(str, Enum):
    COMPLETED = "completed"
    BLOCKED = "blocked"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_APPROVAL = "needs_approval"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


class AttemptStatus(str, Enum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


class GovernanceModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )


class OrchestrationWorker(GovernanceModel):
    """One explicit agent assignment in a dependency graph."""

    worker_id: Identifier
    agent_id: Identifier
    task: TaskContract
    depends_on: tuple[Identifier, ...] = ()

    @field_validator("depends_on")
    @classmethod
    def dependencies_must_be_unique_and_sorted(
        cls,
        dependencies: tuple[str, ...],
    ) -> tuple[str, ...]:
        normalized = tuple(sorted(dependencies))
        if len(normalized) != len(set(normalized)):
            raise ValueError("worker dependencies must be unique")
        return normalized

    @model_validator(mode="after")
    def task_must_have_orchestrated_authority(self) -> "OrchestrationWorker":
        if (
            self.task.execution_mode is not ExecutionMode.ORCHESTRATED
            or self.task.caller is not Caller.VLSI_FLOW_ORCHESTRATOR
        ):
            raise ValueError(
                "orchestration workers require an orchestrated task called by "
                "the VLSI Flow Orchestrator"
            )
        return self


class OrchestrationPlan(GovernanceModel):
    """Validated worker graph with deterministic dependency ordering."""

    plan_id: Identifier
    workers: tuple[OrchestrationWorker, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_graph(self) -> "OrchestrationPlan":
        worker_ids = [worker.worker_id for worker in self.workers]
        if len(worker_ids) != len(set(worker_ids)):
            raise ValueError("worker IDs must be unique within an orchestration plan")

        task_ids = [worker.task.task_id for worker in self.workers]
        if len(task_ids) != len(set(task_ids)):
            raise ValueError("task IDs must be unique within an orchestration plan")

        workers_by_id = {worker.worker_id: worker for worker in self.workers}
        for worker in self.workers:
            if worker.worker_id in worker.depends_on:
                raise ValueError(f"worker cannot depend on itself: {worker.worker_id}")
            unknown_dependencies = set(worker.depends_on) - set(workers_by_id)
            if unknown_dependencies:
                names = ", ".join(sorted(unknown_dependencies))
                raise ValueError(
                    f"worker {worker.worker_id} has unknown dependencies: {names}"
                )

        self._validate_acyclic(workers_by_id)
        return self

    def topological_layers(self) -> tuple[tuple[OrchestrationWorker, ...], ...]:
        """Return stable Kahn layers for dependency-aware scheduling."""

        workers_by_id = {worker.worker_id: worker for worker in self.workers}
        remaining = set(workers_by_id)
        completed: set[str] = set()
        layers: list[tuple[OrchestrationWorker, ...]] = []

        while remaining:
            ready_ids = tuple(
                sorted(
                    worker_id
                    for worker_id in remaining
                    if set(workers_by_id[worker_id].depends_on) <= completed
                ),
            )
            if not ready_ids:
                raise ValueError("orchestration plan contains a dependency cycle")

            layer = tuple(workers_by_id[worker_id] for worker_id in ready_ids)
            layers.append(layer)
            remaining.difference_update(ready_ids)
            completed.update(ready_ids)

        return tuple(layers)

    @staticmethod
    def _validate_acyclic(
        workers_by_id: dict[str, OrchestrationWorker],
    ) -> None:
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(worker_id: str) -> None:
            if worker_id in visiting:
                raise ValueError(
                    "orchestration plan contains a dependency cycle involving "
                    f"{worker_id}"
                )
            if worker_id in visited:
                return

            visiting.add(worker_id)
            for dependency_id in workers_by_id[worker_id].depends_on:
                visit(dependency_id)
            visiting.remove(worker_id)
            visited.add(worker_id)

        for worker_id in sorted(workers_by_id):
            visit(worker_id)


class WorkerAttempt(GovernanceModel):
    """Immutable record of one invocation attempt."""

    worker_id: Identifier
    attempt_number: int = Field(ge=1)
    status: AttemptStatus
    result: StructuredResult | None = None
    error: str | None = None

    @model_validator(mode="after")
    def validate_attempt(self) -> "WorkerAttempt":
        if self.status is AttemptStatus.SUCCEEDED:
            if self.result is None:
                raise ValueError("a successful attempt requires a result")
            if self.error is not None:
                raise ValueError("a successful attempt cannot contain an error")
        elif self.result is not None or not self.error:
            raise ValueError(
                "a failed or timed-out attempt requires an error and cannot "
                "contain a result"
            )
        return self


class WorkerExecution(GovernanceModel):
    """Final worker outcome while retaining every retry attempt."""

    worker_id: Identifier
    agent_id: Identifier
    task_id: Identifier
    depends_on: tuple[Identifier, ...]
    status: WorkerStatus
    attempts: tuple[WorkerAttempt, ...] = ()
    result: StructuredResult | None = None
    error: str | None = None

    @property
    def attempt_count(self) -> int:
        return len(self.attempts)

    @classmethod
    def blocked(
        cls,
        worker: OrchestrationWorker,
        error: str,
    ) -> "WorkerExecution":
        return cls(
            worker_id=worker.worker_id,
            agent_id=worker.agent_id,
            task_id=worker.task.task_id,
            depends_on=worker.depends_on,
            status=WorkerStatus.BLOCKED,
            error=error,
        )

    @model_validator(mode="after")
    def validate_execution(self) -> "WorkerExecution":
        expected_attempt_numbers = tuple(
            range(1,
            len(self.attempts) + 1,
        )
        )
        actual_attempt_numbers = tuple(
            attempt.attempt_number for attempt in self.attempts
        )
        if actual_attempt_numbers != expected_attempt_numbers:
            raise ValueError("worker attempt numbers must be consecutive from one")

        if self.result is not None:
            if self.result.task_id != self.task_id:
                raise ValueError("worker result has a mismatched task ID")
            if self.result.agent_id != self.agent_id:
                raise ValueError("worker result has a mismatched agent ID")

            expected_status = worker_status_for_result(self.result)
            if self.status is not expected_status:
                raise ValueError(
                    "worker status and returned result status do not match"
                )

            if not self.attempts:
                raise ValueError("a result-bearing worker must record its attempt")
            final_attempt = self.attempts[-1]
            if (
                final_attempt.status is not AttemptStatus.SUCCEEDED
                or final_attempt.result != self.result
            ):
                raise ValueError(
                    "the final attempt must contain the returned worker result"
                )
        elif self.status in {
            WorkerStatus.COMPLETED,
            WorkerStatus.INSUFFICIENT_EVIDENCE,
            WorkerStatus.NEEDS_APPROVAL,
        }:
            raise ValueError(f"{self.status.value} worker status requires a result")

        if self.status in {
            WorkerStatus.BLOCKED,
            WorkerStatus.FAILED,
            WorkerStatus.TIMED_OUT,
        } and not self.error:
            raise ValueError(f"{self.status.value} worker status requires an error")

        if self.status in {
            WorkerStatus.FAILED,
            WorkerStatus.TIMED_OUT,
        }:
            if not self.attempts:
                raise ValueError("a failed or timed-out worker must record attempts")
            final_status = self.attempts[-1].status.value
            if final_status != self.status.value:
                raise ValueError(
                    "the final attempt status must match the worker status"
                )

        return self


class ResultConflict(GovernanceModel):
    """Domain-neutral conflict between differently asserted finding identities."""

    finding_id: Identifier
    worker_ids: tuple[Identifier, ...]
    summaries: tuple[NonEmptyText, ...]

    @field_validator("worker_ids", "summaries")
    @classmethod
    def values_must_be_unique_and_sorted(
        cls,
        values: tuple[str, ...],
    ) -> tuple[str, ...]:
        normalized = tuple(sorted(set(values)))
        if not normalized:
            raise ValueError("conflict values cannot be empty")
        return normalized


class OrchestrationBatchRun(GovernanceModel):
    """Immutable, deterministic aggregate for a dependency-aware plan."""

    _ALLOWED_TRANSITIONS: ClassVar[
        dict[OrchestrationExecutionState, frozenset[OrchestrationExecutionState]]
    ] = {
        OrchestrationExecutionState.CREATED: frozenset(
            {
                OrchestrationExecutionState.VALIDATED,
                OrchestrationExecutionState.FAILED,
            },
        ),
        OrchestrationExecutionState.VALIDATED: frozenset(
            {
                OrchestrationExecutionState.EXECUTING,
                OrchestrationExecutionState.BLOCKED,
                OrchestrationExecutionState.FAILED,
            },
        ),
        OrchestrationExecutionState.EXECUTING: frozenset(
            {
                OrchestrationExecutionState.AGGREGATING,
                OrchestrationExecutionState.FAILED,
            },
        ),
        OrchestrationExecutionState.AGGREGATING: frozenset(
            {
                OrchestrationExecutionState.COMPLETED,
                OrchestrationExecutionState.BLOCKED,
                OrchestrationExecutionState.INSUFFICIENT_EVIDENCE,
                OrchestrationExecutionState.NEEDS_APPROVAL,
                OrchestrationExecutionState.FAILED,
                OrchestrationExecutionState.TIMED_OUT,
                OrchestrationExecutionState.CONFLICTED,
            },
        ),
    }
    _TERMINAL_STATES: ClassVar[frozenset[OrchestrationExecutionState]] = (
        frozenset(
            {
                OrchestrationExecutionState.COMPLETED,
                OrchestrationExecutionState.BLOCKED,
                OrchestrationExecutionState.INSUFFICIENT_EVIDENCE,
                OrchestrationExecutionState.NEEDS_APPROVAL,
                OrchestrationExecutionState.FAILED,
                OrchestrationExecutionState.TIMED_OUT,
                OrchestrationExecutionState.CONFLICTED,
            },
        )
    )

    plan_id: Identifier
    state: OrchestrationExecutionState
    history: tuple[OrchestrationExecutionState, ...]
    worker_runs: tuple[WorkerExecution, ...] = ()
    conflicts: tuple[ResultConflict, ...] = ()
    error: str | None = None

    @classmethod
    def create(cls, plan_id: str) -> "OrchestrationBatchRun":
        return cls(
            plan_id=plan_id,
            state=OrchestrationExecutionState.CREATED,
            history=(OrchestrationExecutionState.CREATED,),
        )

    @property
    def is_terminal(self) -> bool:
        return self.state in self._TERMINAL_STATES

    @property
    def results(self) -> tuple[StructuredResult, ...]:
        """Retain every structured result, including partial branch results."""

        return tuple(
            worker_run.result
            for worker_run in self.worker_runs
            if worker_run.result is not None
        )

    @property
    def completed_results(self) -> tuple[StructuredResult, ...]:
        return tuple(
            worker_run.result
            for worker_run in self.worker_runs
            if worker_run.status is WorkerStatus.COMPLETED
            and worker_run.result is not None
        )

    def transition(
        self,
        next_state: OrchestrationExecutionState,
        *,
        worker_runs: tuple[WorkerExecution, ...] = (),
        conflicts: tuple[ResultConflict, ...] = (),
        error: str | None = None,
    ) -> "OrchestrationBatchRun":
        allowed_states = self._ALLOWED_TRANSITIONS.get(
            self.state,
            frozenset(),
        )
        if next_state not in allowed_states:
            raise ValueError(
                "invalid orchestration transition: "
                f"{self.state.value} -> {next_state.value}"
            )

        return OrchestrationBatchRun(
            plan_id=self.plan_id,
            state=next_state,
            history=(*self.history, next_state),
            worker_runs=worker_runs,
            conflicts=conflicts,
            error=error,
        )

    @model_validator(mode="after")
    def validate_run(self) -> "OrchestrationBatchRun":
        if (
            not self.history
            or self.history[0] is not OrchestrationExecutionState.CREATED
            or self.history[-1] is not self.state
        ):
            raise ValueError(
                "orchestration history must start in created and end in the "
                "current state"
            )

        current_state = self.history[0]
        for next_state in self.history[1:]:
            if next_state not in self._ALLOWED_TRANSITIONS.get(
                current_state,
                frozenset(),
            ):
                raise ValueError(
                    "invalid orchestration transition: "
                    f"{current_state.value} -> {next_state.value}"
                )
            if current_state in self._TERMINAL_STATES:
                raise ValueError("terminal orchestration states cannot transition")
            current_state = next_state

        worker_ids = [worker_run.worker_id for worker_run in self.worker_runs]
        if len(worker_ids) != len(set(worker_ids)):
            raise ValueError("an orchestration run cannot contain a worker twice")

        conflict_ids = [conflict.finding_id for conflict in self.conflicts]
        if len(conflict_ids) != len(set(conflict_ids)):
            raise ValueError("an orchestration run cannot contain a conflict twice")

        if self.state is OrchestrationExecutionState.COMPLETED:
            if not self.worker_runs:
                raise ValueError("a completed orchestration run requires worker runs")
            if any(
                worker_run.status is not WorkerStatus.COMPLETED
                for worker_run in self.worker_runs
            ):
                raise ValueError(
                    "a completed orchestration run requires every worker to "
                    "complete successfully"
                )
            if self.conflicts:
                raise ValueError("a completed orchestration run cannot have conflicts")
        elif self.state is OrchestrationExecutionState.CONFLICTED:
            if not self.conflicts:
                raise ValueError(
                    "a conflicted orchestration run requires structured conflicts"
                )
        elif self.state in self._TERMINAL_STATES:
            expected_status = WorkerStatus(self.state.value)
            matching_workers = [
                worker_run
                for worker_run in self.worker_runs
                if worker_run.status is expected_status
            ]
            if not matching_workers and not (
                self.state is OrchestrationExecutionState.FAILED and self.error
            ):
                raise ValueError(
                    f"{self.state.value} orchestration state requires matching "
                    "worker outcomes"
                )

        if self.state in {
            OrchestrationExecutionState.VALIDATED,
            OrchestrationExecutionState.EXECUTING,
            OrchestrationExecutionState.AGGREGATING,
        } and (self.worker_runs or self.conflicts or self.error):
            raise ValueError(
                "nonterminal orchestration states cannot contain final outcomes"
            )

        return self


_WORKER_STATUS_BY_RESULT: dict[ResultStatus, WorkerStatus] = {
    ResultStatus.COMPLETED: WorkerStatus.COMPLETED,
    ResultStatus.BLOCKED: WorkerStatus.BLOCKED,
    ResultStatus.INSUFFICIENT_EVIDENCE: (
        WorkerStatus.INSUFFICIENT_EVIDENCE
    ),
    ResultStatus.NEEDS_APPROVAL: WorkerStatus.NEEDS_APPROVAL,
}


def worker_status_for_result(result: StructuredResult) -> WorkerStatus:
    return _WORKER_STATUS_BY_RESULT[result.status]


def detect_result_conflicts(
    results: Iterable[tuple[str, StructuredResult]],
) -> tuple[ResultConflict, ...]:
    """Detect contradictory assertions without applying domain semantics."""

    claims: dict[str, dict[str, set[str]]] = {}
    for worker_id, result in sorted(results, key=lambda item: item[0]):
        if result.status is not ResultStatus.COMPLETED:
            continue

        for finding in result.findings:
            finding_key = finding.finding_id.strip().casefold()
            normalized_summary = " ".join(finding.summary.split())
            finding_claims = claims.setdefault(
                finding_key,
                {"worker_ids": set(), "summaries": set()},
            )
            finding_claims["worker_ids"].add(worker_id)
            finding_claims["summaries"].add(normalized_summary)

    conflicts: list[ResultConflict] = []
    for finding_id, finding_claims in claims.items():
        summaries = finding_claims["summaries"]
        if len(summaries) > 1:
            conflicts.append(
                ResultConflict(
                    finding_id=finding_id,
                    worker_ids=tuple(finding_claims["worker_ids"]),
                    summaries=tuple(summaries),
                ),
            )

    return tuple(sorted(conflicts, key=lambda conflict: conflict.finding_id))


def final_execution_state(
    worker_runs: tuple[WorkerExecution, ...],
    conflicts: tuple[ResultConflict, ...],
) -> OrchestrationExecutionState:
    """Select one non-success terminal state whenever evidence is unsafe."""

    if conflicts:
        return OrchestrationExecutionState.CONFLICTED

    for worker_status in (
        WorkerStatus.TIMED_OUT,
        WorkerStatus.FAILED,
        WorkerStatus.INSUFFICIENT_EVIDENCE,
        WorkerStatus.NEEDS_APPROVAL,
        WorkerStatus.BLOCKED,
    ):
        if any(worker_run.status is worker_status for worker_run in worker_runs):
            return OrchestrationExecutionState(worker_status.value)

    if worker_runs and all(
        worker_run.status is WorkerStatus.COMPLETED
        for worker_run in worker_runs
    ):
        return OrchestrationExecutionState.COMPLETED

    return OrchestrationExecutionState.BLOCKED
