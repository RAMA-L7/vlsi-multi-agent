import asyncio
from datetime import datetime, timezone

import pytest

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovalRequirement,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResourceBudget,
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
    AttemptStatus,
    OrchestrationBatchRun,
    OrchestrationExecutionState,
    OrchestrationPlan,
    OrchestrationWorker,
    VlsiFlowOrchestrator,
    WorkerStatus,
)
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry
from vlsi_multi_agent.runtime import create_execute_plan_tool

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_task(
    task_id: str = "task-1",
    *,
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
    max_retries: int = 0,
    runtime_seconds: int = 1,
) -> TaskContract:
    revision = DesignRevision(revision_id="revision-1")
    return TaskContract(
        task_id=task_id,
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        permissions=permissions,
        resource_budget=ResourceBudget(
            runtime_seconds=runtime_seconds,
            max_retries=max_retries,
        ),
    )


def make_capability(agent_id: str) -> AgentCapability:
    return AgentCapability(
        agent_id=agent_id,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        permissions=frozenset({Permission.READ}),
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(),
    )


def make_registry(handlers: dict[str, object]) -> AgentRegistry:
    return AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(agent_id),
                handler=handler,
            )
            for agent_id, handler in sorted(handlers.items())
        ],
        clock=lambda: RECORDED_AT,
    )


def make_result(
    task: TaskContract,
    agent_id: str,
    status: ResultStatus = ResultStatus.COMPLETED,
    *,
    finding_id: str | None = None,
    summary: str | None = None,
) -> ResultContract:
    evidence: tuple[EvidenceReference, ...] = ()
    findings: tuple[Finding, ...] = ()
    approvals: tuple[ApprovalRequirement, ...] = ()

    if finding_id is not None and summary is not None:
        evidence_id = f"evidence-{task.task_id}"
        evidence = (
            EvidenceReference(
                evidence_id=evidence_id,
                artifact=ArtifactReference(
                    artifact_id=f"artifact-{task.task_id}",
                    artifact_type="test-report",
                    content_hash="a" * 64,
                    revision_id=task.candidate_revision.revision_id,
                ),
                producer=agent_id,
                producer_version="1.0.0",
                recorded_at=RECORDED_AT,
            ),
        )
        findings = (
            Finding(
                finding_id=finding_id,
                summary=summary,
                rank=1,
                evidence_ids=(evidence_id,),
            ),
        )

    if status is ResultStatus.NEEDS_APPROVAL:
        approvals = (
            ApprovalRequirement(
                approval_id="approval-1",
                owner="test-owner",
                action="Approve the requested action",
                reason="The test specialist requires an explicit decision",
            ),
        )

    return ResultContract(
        result_id=f"result-{task.task_id}",
        task_id=task.task_id,
        agent_id=agent_id,
        agent_version="1.0.0",
        status=status,
        findings=findings,
        confidence=ConfidenceAssessment(
            value=0.5,
            basis="Contract-only governance test",
        ),
        evidence=evidence,
        required_approvals=approvals,
    )


def make_worker(
    worker_id: str,
    agent_id: str,
    task: TaskContract,
    *,
    depends_on: tuple[str, ...] = (),
) -> OrchestrationWorker:
    return OrchestrationWorker(
        worker_id=worker_id,
        agent_id=agent_id,
        task=task,
        depends_on=depends_on,
    )


def execute_plan(
    orchestrator: VlsiFlowOrchestrator,
    plan: OrchestrationPlan,
    *,
    timeout_seconds: float | None = None,
) -> OrchestrationBatchRun:
    return asyncio.run(
        orchestrator.execute_plan(
            plan,
            timeout_seconds=timeout_seconds,
        ),
    )


def test_batch_state_transitions_are_explicit_and_validated() -> None:
    run = OrchestrationBatchRun.create("plan-1")

    with pytest.raises(ValueError, match="invalid orchestration transition"):
        run.transition(OrchestrationExecutionState.AGGREGATING)


def test_completed_plan_has_deterministic_state_history() -> None:
    task = make_task()

    async def handler(task_contract: TaskContract) -> ResultContract:
        return make_result(task_contract, "specialist")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(make_registry({"specialist": handler})),
        plan,
    )

    assert run.state is OrchestrationExecutionState.COMPLETED
    assert run.history == (
        OrchestrationExecutionState.CREATED,
        OrchestrationExecutionState.VALIDATED,
        OrchestrationExecutionState.EXECUTING,
        OrchestrationExecutionState.AGGREGATING,
        OrchestrationExecutionState.COMPLETED,
    )
    assert run.worker_runs[0].status is WorkerStatus.COMPLETED


def test_retry_limit_from_resource_budget_is_enforced() -> None:
    attempts = 0

    async def handler(task_contract: TaskContract) -> ResultContract:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise RuntimeError("transient worker failure")
        return make_result(task_contract, "specialist")

    task = make_task(max_retries=2)
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(make_registry({"specialist": handler})),
        plan,
    )

    assert attempts == 3
    assert run.state is OrchestrationExecutionState.COMPLETED
    assert run.worker_runs[0].attempt_count == 3
    assert run.worker_runs[0].attempts[-1].status is AttemptStatus.SUCCEEDED


def test_worker_failure_stops_after_configured_retries() -> None:
    attempts = 0

    async def handler(task_contract: TaskContract) -> ResultContract:
        nonlocal attempts
        attempts += 1
        raise RuntimeError("worker failed")

    task = make_task(max_retries=1)
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(make_registry({"specialist": handler})),
        plan,
    )

    assert attempts == 2
    assert run.state is OrchestrationExecutionState.FAILED
    assert run.worker_runs[0].status is WorkerStatus.FAILED
    assert run.worker_runs[0].attempt_count == 2
    assert run.worker_runs[0].result is None


def test_timeout_is_bounded_by_retry_limit() -> None:
    async def handler(task_contract: TaskContract) -> ResultContract:
        await asyncio.Event().wait()
        raise AssertionError("the worker should be cancelled")

    task = make_task(max_retries=1)
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(make_registry({"specialist": handler})),
        plan,
        timeout_seconds=0.01,
    )

    assert run.state is OrchestrationExecutionState.TIMED_OUT
    assert run.worker_runs[0].status is WorkerStatus.TIMED_OUT
    assert run.worker_runs[0].attempt_count == 2
    assert run.worker_runs[0].result is None


def test_dependency_order_is_enforced() -> None:
    calls: list[str] = []

    async def root_handler(task_contract: TaskContract) -> ResultContract:
        calls.append("root")
        return make_result(task_contract, "root-agent")

    async def dependent_handler(task_contract: TaskContract) -> ResultContract:
        calls.append("dependent")
        return make_result(task_contract, "dependent-agent")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker(
                "dependent",
                "dependent-agent",
                make_task("task-dependent"),
                depends_on=("root",),
            ),
            make_worker(
                "root",
                "root-agent",
                make_task("task-root"),
            ),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(
            make_registry(
                {
                    "root-agent": root_handler,
                    "dependent-agent": dependent_handler,
                },
            ),
        ),
        plan,
    )

    assert calls == ["root", "dependent"]
    assert run.state is OrchestrationExecutionState.COMPLETED
    assert tuple(item.worker_id for item in run.worker_runs) == (
        "dependent",
        "root",
    )


def test_insufficient_evidence_blocks_dependent_workers() -> None:
    dependent_called = False

    async def root_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(
            task_contract,
            "root-agent",
            ResultStatus.INSUFFICIENT_EVIDENCE,
        )

    async def dependent_handler(task_contract: TaskContract) -> ResultContract:
        nonlocal dependent_called
        dependent_called = True
        return make_result(task_contract, "dependent-agent")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker(
                "dependent",
                "dependent-agent",
                make_task("task-dependent"),
                depends_on=("root",),
            ),
            make_worker("root", "root-agent", make_task("task-root")),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(
            make_registry(
                {
                    "root-agent": root_handler,
                    "dependent-agent": dependent_handler,
                },
            ),
        ),
        plan,
    )

    assert dependent_called is False
    assert run.state is OrchestrationExecutionState.INSUFFICIENT_EVIDENCE
    assert run.worker_runs[0].status is WorkerStatus.BLOCKED
    assert run.worker_runs[0].result is None
    assert run.worker_runs[1].status is (
        WorkerStatus.INSUFFICIENT_EVIDENCE
    )
    assert run.worker_runs[1].result is not None


def test_approval_required_propagates_and_blocks_dependents() -> None:
    dependent_called = False

    async def root_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(
            task_contract,
            "root-agent",
            ResultStatus.NEEDS_APPROVAL,
        )

    async def dependent_handler(task_contract: TaskContract) -> ResultContract:
        nonlocal dependent_called
        dependent_called = True
        return make_result(task_contract, "dependent-agent")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker(
                "dependent",
                "dependent-agent",
                make_task("task-dependent"),
                depends_on=("root",),
            ),
            make_worker("root", "root-agent", make_task("task-root")),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(
            make_registry(
                {
                    "root-agent": root_handler,
                    "dependent-agent": dependent_handler,
                },
            ),
        ),
        plan,
    )

    assert dependent_called is False
    assert run.state is OrchestrationExecutionState.NEEDS_APPROVAL
    assert run.worker_runs[0].status is WorkerStatus.BLOCKED
    assert run.worker_runs[1].result is not None
    assert run.worker_runs[1].result.required_approvals


def test_partial_success_is_retained_but_never_reported_complete() -> None:
    async def successful_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(task_contract, "successful-agent")

    async def failed_handler(task_contract: TaskContract) -> ResultContract:
        raise RuntimeError("failed branch")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker(
                "failed",
                "failed-agent",
                make_task("task-failed"),
            ),
            make_worker(
                "successful",
                "successful-agent",
                make_task("task-successful"),
            ),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(
            make_registry(
                {
                    "successful-agent": successful_handler,
                    "failed-agent": failed_handler,
                },
            ),
        ),
        plan,
    )

    assert run.state is OrchestrationExecutionState.FAILED
    assert [result.task_id for result in run.completed_results] == [
        "task-successful",
    ]
    assert len(run.results) == 1
    assert run.worker_runs[0].status is WorkerStatus.FAILED


def test_conflicting_completed_results_prevent_successful_aggregation() -> None:
    dependent_called = False

    async def alpha_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(
            task_contract,
            "alpha-agent",
            finding_id="finding-1",
            summary="Alpha conclusion",
        )

    async def beta_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(
            task_contract,
            "beta-agent",
            finding_id="finding-1",
            summary="Beta conclusion",
        )

    async def dependent_handler(task_contract: TaskContract) -> ResultContract:
        nonlocal dependent_called
        dependent_called = True
        return make_result(task_contract, "dependent-agent")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker(
                "dependent",
                "dependent-agent",
                make_task("task-dependent"),
                depends_on=("alpha", "beta"),
            ),
            make_worker("beta", "beta-agent", make_task("task-beta")),
            make_worker("alpha", "alpha-agent", make_task("task-alpha")),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(
            make_registry(
                {
                    "alpha-agent": alpha_handler,
                    "beta-agent": beta_handler,
                    "dependent-agent": dependent_handler,
                },
            ),
        ),
        plan,
    )

    assert dependent_called is False
    assert run.state is OrchestrationExecutionState.CONFLICTED
    assert run.conflicts == (
        run.conflicts[0],
    )
    assert run.conflicts[0].finding_id == "finding-1"
    assert run.conflicts[0].worker_ids == ("alpha", "beta")
    dependent_worker = next(
        worker
        for worker in run.worker_runs
        if worker.worker_id == "dependent"
    )
    assert dependent_worker.status is WorkerStatus.BLOCKED
    assert len(run.completed_results) == 2


def test_preflight_failure_blocks_all_workers_before_execution() -> None:
    handler_called = False

    async def handler(task_contract: TaskContract) -> ResultContract:
        nonlocal handler_called
        handler_called = True
        return make_result(task_contract, "specialist")

    task = make_task(
        permissions=frozenset(
            {
                Permission.READ,
                Permission.SUBMIT_JOB,
            },
        ),
    )
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    run = execute_plan(
        VlsiFlowOrchestrator(make_registry({"specialist": handler})),
        plan,
    )

    assert handler_called is False
    assert run.state is OrchestrationExecutionState.BLOCKED
    assert run.worker_runs[0].status is WorkerStatus.BLOCKED
    assert run.results == ()


def test_final_aggregation_is_independent_of_worker_input_order() -> None:
    async def alpha_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(task_contract, "alpha-agent")

    async def beta_handler(task_contract: TaskContract) -> ResultContract:
        return make_result(task_contract, "beta-agent")

    orchestrator = VlsiFlowOrchestrator(
        make_registry(
            {
                "alpha-agent": alpha_handler,
                "beta-agent": beta_handler,
            },
        ),
    )
    alpha = make_worker("alpha", "alpha-agent", make_task("task-alpha"))
    beta = make_worker("beta", "beta-agent", make_task("task-beta"))

    first = execute_plan(
        orchestrator,
        OrchestrationPlan(plan_id="plan-1", workers=(alpha, beta)),
    )
    second = execute_plan(
        orchestrator,
        OrchestrationPlan(plan_id="plan-1", workers=(beta, alpha)),
    )

    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert tuple(item.worker_id for item in first.worker_runs) == (
        "alpha",
        "beta",
    )


def test_local_adk_plan_tool_returns_structured_governance_run() -> None:
    task = make_task()

    async def handler(task_contract: TaskContract) -> ResultContract:
        return make_result(task_contract, "specialist")

    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            make_worker("worker-a", "specialist", task),
        ),
    )
    tool = create_execute_plan_tool(
        make_registry({"specialist": handler}),
    )
    output = asyncio.run(tool(plan.model_dump(mode="json")))

    assert output["state"] == OrchestrationExecutionState.COMPLETED.value
    assert output["history"] == [
        OrchestrationExecutionState.CREATED.value,
        OrchestrationExecutionState.VALIDATED.value,
        OrchestrationExecutionState.EXECUTING.value,
        OrchestrationExecutionState.AGGREGATING.value,
        OrchestrationExecutionState.COMPLETED.value,
    ]
