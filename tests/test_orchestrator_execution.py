import asyncio

import pytest

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovalRequirement,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DesignRevision,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
)
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.orchestrator import (
    OrchestrationRun,
    OrchestrationState,
    VlsiFlowOrchestrator,
)
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry

AGENT_ID = "test-specialist"


def make_task(
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
    *,
    caller: Caller = Caller.VLSI_FLOW_ORCHESTRATOR,
    execution_mode: ExecutionMode = ExecutionMode.ORCHESTRATED,
) -> TaskContract:
    artifact = ArtifactReference(
        artifact_id="artifact-1",
        artifact_type="netlist",
        content_hash="a" * 64,
        revision_id="revision-1",
    )
    revision = DesignRevision(
        revision_id="revision-1",
        artifacts=(artifact,),
    )
    return TaskContract(
        task_id="task-1",
        caller=caller,
        execution_mode=execution_mode,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(artifact,),
        permissions=permissions,
    )


def make_capability() -> AgentCapability:
    return AgentCapability(
        agent_id=AGENT_ID,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=("netlist",),
        permissions=frozenset({Permission.READ}),
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(),
    )


def make_registry(handler) -> AgentRegistry:
    return AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=handler,
            ),
        ],
    )


def make_result(
    task: TaskContract,
    status: ResultStatus,
) -> ResultContract:
    approvals: tuple[ApprovalRequirement, ...] = ()
    if status is ResultStatus.NEEDS_APPROVAL:
        approvals = (
            ApprovalRequirement(
                approval_id="approval-1",
                owner="test-owner",
                action="Approve bounded test action",
                reason="Explicit approval boundary test",
            ),
        )

    return ResultContract(
        result_id="result-1",
        task_id=task.task_id,
        agent_id=AGENT_ID,
        agent_version="1.0.0",
        status=status,
        findings=(),
        confidence=ConfidenceAssessment(
            value=0.5,
            basis="Contract-only orchestrator test",
        ),
        evidence=(),
        required_approvals=approvals,
    )


def test_execute_task_returns_completed_structured_run() -> None:
    async def handler(task: TaskContract) -> ResultContract:
        return make_result(task, ResultStatus.COMPLETED)

    orchestrator = VlsiFlowOrchestrator(make_registry(handler))
    run = asyncio.run(
        orchestrator.execute_task(
            make_task(),
            agent_id=AGENT_ID,
        ),
    )

    assert run.state is OrchestrationState.COMPLETED
    assert run.history == (
        OrchestrationState.CREATED,
        OrchestrationState.VALIDATED,
        OrchestrationState.ROUTED,
        OrchestrationState.DELEGATING,
        OrchestrationState.COMPLETED,
    )
    assert run.selected_agent_id == AGENT_ID
    assert run.result is not None
    assert run.result.status is ResultStatus.COMPLETED
    assert run.model_dump(mode="json")["state"] == "completed"


def test_execute_task_blocks_when_no_capability_is_eligible() -> None:
    handler_called = False

    async def handler(task: TaskContract) -> ResultContract:
        nonlocal handler_called
        handler_called = True
        return make_result(task, ResultStatus.COMPLETED)

    task = make_task(
        frozenset(
            {
                Permission.READ,
                Permission.SUBMIT_JOB,
            },
        ),
    )
    orchestrator = VlsiFlowOrchestrator(make_registry(handler))

    run = asyncio.run(
        orchestrator.execute_task(
            task,
            agent_id=AGENT_ID,
        ),
    )

    assert handler_called is False
    assert run.state is OrchestrationState.BLOCKED
    assert run.result is None
    assert run.error == "no registered specialist is eligible for task task-1"


def test_execute_task_blocks_an_ineligible_explicit_selection() -> None:
    async def handler(task: TaskContract) -> ResultContract:
        return make_result(task, ResultStatus.COMPLETED)

    registry = make_registry(handler)
    second_registration = registry.registrations[0]
    second_capability = second_registration.capability.model_copy(
        update={
            "agent_id": "alternate-specialist",
            "supported_tasks": frozenset({RequestedOutcome.PREFLIGHT}),
        },
    )
    registry.register(
        AgentRegistration(
            capability=second_capability,
            handler=handler,
        ),
    )
    orchestrator = VlsiFlowOrchestrator(registry)

    run = asyncio.run(
        orchestrator.execute_task(
            make_task(),
            agent_id="alternate-specialist",
        ),
    )

    assert run.state is OrchestrationState.BLOCKED
    assert run.selected_agent_id is None
    assert "is not eligible" in run.error


def test_execute_task_handles_specialist_failure() -> None:
    async def handler(task: TaskContract) -> ResultContract:
        raise RuntimeError("specialist unavailable")

    orchestrator = VlsiFlowOrchestrator(make_registry(handler))

    run = asyncio.run(
        orchestrator.execute_task(
            make_task(),
            agent_id=AGENT_ID,
        ),
    )

    assert run.state is OrchestrationState.FAILED
    assert run.result is None
    assert run.error == "RuntimeError: specialist unavailable"


def test_execute_task_handles_timeout() -> None:
    async def handler(task: TaskContract) -> ResultContract:
        await asyncio.Event().wait()
        raise AssertionError("the handler should have been cancelled")

    orchestrator = VlsiFlowOrchestrator(make_registry(handler))

    run = asyncio.run(
        orchestrator.execute_task(
            make_task(),
            agent_id=AGENT_ID,
            timeout_seconds=0.01,
        ),
    )

    assert run.state is OrchestrationState.TIMED_OUT
    assert run.result is None
    assert "exceeded 0.01 seconds" in run.error


@pytest.mark.parametrize(
    ("result_status", "expected_state"),
    [
        (
            ResultStatus.INSUFFICIENT_EVIDENCE,
            OrchestrationState.INSUFFICIENT_EVIDENCE,
        ),
        (
            ResultStatus.NEEDS_APPROVAL,
            OrchestrationState.NEEDS_APPROVAL,
        ),
    ],
)
def test_execute_task_preserves_specialist_terminal_status(
    result_status: ResultStatus,
    expected_state: OrchestrationState,
) -> None:
    async def handler(task: TaskContract) -> ResultContract:
        return make_result(task, result_status)

    orchestrator = VlsiFlowOrchestrator(make_registry(handler))

    run = asyncio.run(
        orchestrator.execute_task(
            make_task(),
            agent_id=AGENT_ID,
        ),
    )

    assert run.state is expected_state
    assert run.result is not None
    assert run.result.status is result_status
    if result_status is ResultStatus.NEEDS_APPROVAL:
        assert run.result.required_approvals
    else:
        assert not run.result.required_approvals


def test_execute_task_returns_failed_run_for_standalone_authority() -> None:
    async def handler(task: TaskContract) -> ResultContract:
        raise AssertionError("the handler must not be called")

    orchestrator = VlsiFlowOrchestrator(make_registry(handler))
    task = make_task(
        caller=Caller.ENGINEER,
        execution_mode=ExecutionMode.STANDALONE,
    )

    run = asyncio.run(
        orchestrator.execute_task(
            task,
            agent_id=AGENT_ID,
        ),
    )

    assert run.state is OrchestrationState.FAILED
    assert run.history == (
        OrchestrationState.CREATED,
        OrchestrationState.FAILED,
    )
    assert "DelegationBoundaryError" in run.error


def test_orchestration_transition_rejects_invalid_jump() -> None:
    run = OrchestrationRun.create("task-1")

    with pytest.raises(ValueError, match="invalid orchestration transition"):
        run.transition(OrchestrationState.COMPLETED)
