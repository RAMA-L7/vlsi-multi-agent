from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, model_validator

from ..contracts.common import Identifier
from ..contracts.enums import ResultStatus
from ..contracts.result import ResultContract


class OrchestrationState(str, Enum):
    CREATED = "created"
    VALIDATED = "validated"
    ROUTED = "routed"
    DELEGATING = "delegating"
    COMPLETED = "completed"
    BLOCKED = "blocked"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    NEEDS_APPROVAL = "needs_approval"
    FAILED = "failed"
    TIMED_OUT = "timed_out"


_TERMINAL_STATES = frozenset(
    {
        OrchestrationState.COMPLETED,
        OrchestrationState.BLOCKED,
        OrchestrationState.INSUFFICIENT_EVIDENCE,
        OrchestrationState.NEEDS_APPROVAL,
        OrchestrationState.FAILED,
        OrchestrationState.TIMED_OUT,
    },
)

_ALLOWED_TRANSITIONS: dict[OrchestrationState, frozenset[OrchestrationState]] = {
    OrchestrationState.CREATED: frozenset(
        {
            OrchestrationState.VALIDATED,
            OrchestrationState.FAILED,
        },
    ),
    OrchestrationState.VALIDATED: frozenset(
        {
            OrchestrationState.ROUTED,
            OrchestrationState.BLOCKED,
            OrchestrationState.FAILED,
        },
    ),
    OrchestrationState.ROUTED: frozenset(
        {
            OrchestrationState.DELEGATING,
            OrchestrationState.FAILED,
        },
    ),
    OrchestrationState.DELEGATING: _TERMINAL_STATES,
}

_RESULT_STATES: dict[ResultStatus, OrchestrationState] = {
    ResultStatus.COMPLETED: OrchestrationState.COMPLETED,
    ResultStatus.BLOCKED: OrchestrationState.BLOCKED,
    ResultStatus.INSUFFICIENT_EVIDENCE: (
        OrchestrationState.INSUFFICIENT_EVIDENCE
    ),
    ResultStatus.NEEDS_APPROVAL: OrchestrationState.NEEDS_APPROVAL,
}


class OrchestrationRun(BaseModel):
    """Immutable snapshot of one deterministic orchestration attempt."""

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
    )

    task_id: Identifier
    state: OrchestrationState
    history: tuple[OrchestrationState, ...]
    selected_agent_id: Identifier | None = None
    result: ResultContract | None = None
    error: str | None = None

    @classmethod
    def create(cls, task_id: str) -> "OrchestrationRun":
        return cls(
            task_id=task_id,
            state=OrchestrationState.CREATED,
            history=(OrchestrationState.CREATED,),
        )

    @property
    def is_terminal(self) -> bool:
        return self.state in _TERMINAL_STATES

    def transition(
        self,
        next_state: OrchestrationState,
        *,
        selected_agent_id: str | None = None,
        result: ResultContract | None = None,
        error: str | None = None,
    ) -> "OrchestrationRun":
        allowed_states = _ALLOWED_TRANSITIONS.get(self.state, frozenset())
        if next_state not in allowed_states:
            raise ValueError(
                "invalid orchestration transition: "
                f"{self.state.value} -> {next_state.value}"
            )

        next_agent_id = selected_agent_id or self.selected_agent_id
        if result is not None:
            expected_state = _RESULT_STATES[result.status]
            if next_state is not expected_state:
                raise ValueError(
                    "result status and orchestration state do not match: "
                    f"{result.status.value} -> {next_state.value}"
                )

        if next_state in {
            OrchestrationState.COMPLETED,
            OrchestrationState.INSUFFICIENT_EVIDENCE,
            OrchestrationState.NEEDS_APPROVAL,
        } and result is None:
            raise ValueError(
                f"orchestration state {next_state.value} requires a result"
            )

        if next_state in {
            OrchestrationState.FAILED,
            OrchestrationState.TIMED_OUT,
        } and not error:
            raise ValueError(
                f"orchestration state {next_state.value} requires an error"
            )

        return OrchestrationRun(
            task_id=self.task_id,
            state=next_state,
            history=(*self.history, next_state),
            selected_agent_id=next_agent_id,
            result=result,
            error=error,
        )

    @model_validator(mode="after")
    def validate_transition_history(self) -> "OrchestrationRun":
        if not self.history or self.history[0] is not OrchestrationState.CREATED:
            raise ValueError("orchestration history must start in created state")
        if self.history[-1] is not self.state:
            raise ValueError("orchestration history must end in the current state")

        current_state = OrchestrationState.CREATED
        for index, state in enumerate(self.history):
            if index:
                allowed_states = _ALLOWED_TRANSITIONS.get(
                    current_state,
                    frozenset(),
                )
                if state not in allowed_states:
                    raise ValueError(
                        "invalid orchestration transition: "
                        f"{current_state.value} -> {state.value}"
                    )
            if state in _TERMINAL_STATES and index != len(self.history) - 1:
                raise ValueError("terminal orchestration states cannot transition")
            current_state = state

        routed = OrchestrationState.ROUTED in self.history
        if routed and self.selected_agent_id is None:
            raise ValueError("routed orchestration requires a selected agent")
        if not routed and self.selected_agent_id is not None:
            raise ValueError(
                "an orchestration run cannot select an agent before routing"
            )

        if self.result is not None:
            expected_state = _RESULT_STATES[self.result.status]
            if self.state is not expected_state:
                raise ValueError(
                    "result status and orchestration state do not match: "
                    f"{self.result.status.value} -> {self.state.value}"
                )
        elif self.state in {
            OrchestrationState.COMPLETED,
            OrchestrationState.INSUFFICIENT_EVIDENCE,
            OrchestrationState.NEEDS_APPROVAL,
        }:
            raise ValueError(
                f"orchestration state {self.state.value} requires a result"
            )

        if self.state in {
            OrchestrationState.FAILED,
            OrchestrationState.TIMED_OUT,
        } and not self.error:
            raise ValueError(
                f"orchestration state {self.state.value} requires an error"
            )

        return self


def state_for_result(result: ResultContract) -> OrchestrationState:
    """Map a validated specialist result to its orchestration terminal state."""

    return _RESULT_STATES[result.status]
