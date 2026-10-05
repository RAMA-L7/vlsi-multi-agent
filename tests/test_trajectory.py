"""Tier 2 trajectory tests: assert the path taken, not only the destination.

The existing end-to-end suite establishes outcomes very thoroughly - a refused
mutation returns ``needs_approval``, a replayed grant is rejected, a bypass
attempt fails. What it does not assert is the *route* each run took to get
there.

That distinction is the whole point of this module. An outcome assertion proves
the system ended in the right state; a trajectory assertion proves it could not
have got there by some other, unacceptable route. For a governance kernel the
route is the security property: ``needs_approval`` reached without ever passing
through ``delegating`` would mean the handler had already run.

Every test here is deterministic. The kernel routes in Python, not in a model,
so these runs are reproducible and exact trajectory equality is a legitimate
expectation - unlike the usual agent-evaluation advice to tolerate variance.
"""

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
    OrchestrationExecutionState,
    OrchestrationPlan,
    OrchestrationState,
    OrchestrationWorker,
    VlsiFlowOrchestrator,
    WorkerStatus,
)
from vlsi_multi_agent.platform.approval import ApprovalService, ApprovalServiceAuthorizer
from vlsi_multi_agent.registry import (
    AgentRegistration,
    AgentRegistry,
    mutation_approval_requirement,
    mutation_approval_subject,
)

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)

READ_AGENT = "sta-diagnostic-agent"
ECO_AGENT = "eco-revalidation-agent"

TERMINAL = frozenset(
    {
        OrchestrationState.COMPLETED,
        OrchestrationState.BLOCKED,
        OrchestrationState.INSUFFICIENT_EVIDENCE,
        OrchestrationState.NEEDS_APPROVAL,
        OrchestrationState.FAILED,
        OrchestrationState.TIMED_OUT,
    },
)

# Canonical trajectories, named once so a regression names the route it broke.
READ_ONLY_PIPELINE = (
    OrchestrationState.CREATED,
    OrchestrationState.VALIDATED,
    OrchestrationState.ROUTED,
    OrchestrationState.DELEGATING,
    OrchestrationState.COMPLETED,
)
GATED_MUTATION_PIPELINE = (
    OrchestrationState.CREATED,
    OrchestrationState.VALIDATED,
    OrchestrationState.ROUTED,
    OrchestrationState.DELEGATING,
    OrchestrationState.NEEDS_APPROVAL,
)
APPROVED_MUTATION_PIPELINE = READ_ONLY_PIPELINE
INELIGIBLE_PIPELINE = (
    OrchestrationState.CREATED,
    OrchestrationState.VALIDATED,
    OrchestrationState.BLOCKED,
)
AUTHORITY_VIOLATION_PIPELINE = (
    OrchestrationState.CREATED,
    OrchestrationState.FAILED,
)
PLAN_PIPELINE = (
    OrchestrationExecutionState.CREATED,
    OrchestrationExecutionState.VALIDATED,
    OrchestrationExecutionState.EXECUTING,
    OrchestrationExecutionState.AGGREGATING,
    OrchestrationExecutionState.COMPLETED,
)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def make_task(
    task_id: str = "task-trajectory",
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
    revision = DesignRevision(revision_id="revision-1", artifacts=(artifact,))
    return TaskContract(
        task_id=task_id,
        caller=caller,
        execution_mode=execution_mode,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(artifact,),
        permissions=permissions,
    )


def make_capability(
    agent_id: str,
    permissions: frozenset[Permission],
) -> AgentCapability:
    return AgentCapability(
        agent_id=agent_id,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=("netlist",),
        permissions=permissions,
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(),
    )


def make_result(
    task: TaskContract,
    agent_id: str,
    status: ResultStatus = ResultStatus.COMPLETED,
    approvals: tuple[ApprovalRequirement, ...] = (),
) -> ResultContract:
    return ResultContract(
        result_id=f"result-{task.task_id}",
        task_id=task.task_id,
        agent_id=agent_id,
        agent_version="1.0.0",
        status=status,
        findings=(),
        confidence=ConfidenceAssessment(
            value=0.5,
            basis="Trajectory test: outcome only, no engineering claim.",
        ),
        evidence=(),
        required_approvals=approvals,
    )


class CountingHandler:
    """A specialist handler that records exactly how often it was reached.

    Trajectory assertions alone can be satisfied by a run that records the right
    states while still calling the handler. Pairing the path with an invocation
    count is what makes "the gate ran before dispatch" a real claim.
    """

    def __init__(
        self,
        agent_id: str,
        status: ResultStatus = ResultStatus.COMPLETED,
    ) -> None:
        self.agent_id = agent_id
        self.status = status
        self.task_ids: list[str] = []

    async def __call__(self, task: TaskContract) -> ResultContract:
        self.task_ids.append(task.task_id)
        approvals: tuple[ApprovalRequirement, ...] = ()
        if self.status is ResultStatus.NEEDS_APPROVAL:
            approvals = (
                ApprovalRequirement(
                    approval_id="approval-1",
                    owner="physical-design-owner",
                    action="Approve bounded test action",
                    reason="Trajectory test approval requirement",
                ),
            )
        return make_result(task, self.agent_id, self.status, approvals)


def approve_mutation(
    service: ApprovalService,
    *,
    task: TaskContract,
    capability: AgentCapability,
    request_id: str = "request-1",
    decision_id: str = "decision-1",
) -> None:
    """Record a human approval for the exact proposal the registry will gate."""

    service.create_request(
        request_id=request_id,
        requirement=mutation_approval_requirement(task=task, capability=capability),
        subject=mutation_approval_subject(task=task, capability=capability),
        now=RECORDED_AT,
    )
    from vlsi_multi_agent.contracts.authorization import (
        ApprovalDecision,
        ApprovalDecisionStatus,
    )

    service.record_decision(
        ApprovalDecision(
            decision_id=decision_id,
            request_id=request_id,
            decided_by="physical-design-owner",
            decision=ApprovalDecisionStatus.APPROVED,
            decided_at=RECORDED_AT,
            rationale="Approved for a bounded, reversible single ECO",
        ),
    )
    service.authorize(
        request_id=request_id,
        subject=mutation_approval_subject(task=task, capability=capability),
        now=RECORDED_AT,
    )


def run_task(
    registry: AgentRegistry,
    task: TaskContract,
    agent_id: str,
):
    return asyncio.run(
        VlsiFlowOrchestrator(registry).execute_task(task, agent_id=agent_id),
    )


def assert_well_formed(history, state, *, agent_selected: bool | None = None) -> None:
    """Invariants every recorded trajectory must satisfy, whatever the route."""

    assert history, "a run must record at least its initial state"
    assert history[0] is OrchestrationState.CREATED
    assert history[-1] is state

    # A terminal state may only ever be the final entry.
    for index, step in enumerate(history[:-1]):
        assert step not in TERMINAL, (
            f"terminal state {step.value} appeared mid-path at index {index} "
            f"of {[s.value for s in history]}"
        )

    # Routing and agent selection must coincide, in both directions.
    routed = OrchestrationState.ROUTED in history
    assert routed is agent_selected


# --------------------------------------------------------------------------
# Tier 2: the route each governance boundary actually takes
# --------------------------------------------------------------------------


def test_trajectory_read_only_investigation_runs_the_full_pipeline() -> None:
    handler = CountingHandler(READ_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    run = run_task(registry, make_task(), READ_AGENT)

    assert run.history == READ_ONLY_PIPELINE
    assert run.state is OrchestrationState.COMPLETED
    assert run.selected_agent_id == READ_AGENT
    assert handler.task_ids == ["task-trajectory"]
    assert_well_formed(run.history, run.state, agent_selected=True)


def test_trajectory_protected_mutation_stops_at_the_gate_without_dispatching() -> None:
    """The central claim: the gate runs before the handler, not after it.

    ``NEEDS_APPROVAL`` is only meaningful if it was reached *instead of* running
    the specialist. Asserting the full path plus a zero invocation count is what
    distinguishes a real pre-dispatch gate from a post-hoc annotation.
    """

    handler = CountingHandler(ECO_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    ECO_AGENT,
                    frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    run = run_task(
        registry,
        make_task(
            permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
        ),
        ECO_AGENT,
    )

    assert run.history == GATED_MUTATION_PIPELINE
    assert run.state is OrchestrationState.NEEDS_APPROVAL
    assert handler.task_ids == [], "the handler must never be reached"

    # The refusal asserts a requirement and nothing else.
    assert run.result is not None
    assert run.result.status is ResultStatus.NEEDS_APPROVAL
    assert run.result.findings == ()
    assert run.result.evidence == ()
    assert run.result.confidence.value == 0.0
    assert len(run.result.required_approvals) == 1

    # Provenance is still captured: the delegation was authorised, only the
    # protected action was withheld.
    assert run.result.provenance is not None
    assert_well_formed(run.history, run.state, agent_selected=True)


def test_trajectory_approved_mutation_reaches_the_handler_exactly_once() -> None:
    handler = CountingHandler(ECO_AGENT)
    service = ApprovalService(clock=lambda: RECORDED_AT)
    capability = make_capability(
        ECO_AGENT,
        frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    task = make_task(
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    approve_mutation(service, task=task, capability=capability)

    registry = AgentRegistry(
        [AgentRegistration(capability=capability, handler=handler)],
        clock=lambda: RECORDED_AT,
        authorization=ApprovalServiceAuthorizer(service),
    )

    run = run_task(registry, task, ECO_AGENT)

    assert run.history == APPROVED_MUTATION_PIPELINE
    assert run.state is OrchestrationState.COMPLETED
    assert handler.task_ids == [task.task_id]
    assert_well_formed(run.history, run.state, agent_selected=True)


def test_trajectory_replayed_grant_returns_to_the_same_gated_path() -> None:
    """Single-use authority: the second attempt re-enters the gate, identically."""

    handler = CountingHandler(ECO_AGENT)
    service = ApprovalService(clock=lambda: RECORDED_AT)
    capability = make_capability(
        ECO_AGENT,
        frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    task = make_task(
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    approve_mutation(service, task=task, capability=capability)

    registry = AgentRegistry(
        [AgentRegistration(capability=capability, handler=handler)],
        clock=lambda: RECORDED_AT,
        authorization=ApprovalServiceAuthorizer(service),
    )
    orchestrator = VlsiFlowOrchestrator(registry)

    first = asyncio.run(orchestrator.execute_task(task, agent_id=ECO_AGENT))
    second = asyncio.run(orchestrator.execute_task(task, agent_id=ECO_AGENT))

    assert first.history == APPROVED_MUTATION_PIPELINE
    assert second.history == GATED_MUTATION_PIPELINE
    assert handler.task_ids == [task.task_id], "the handler ran only for the granted attempt"
    assert_well_formed(second.history, second.state, agent_selected=True)


def test_trajectory_ineligible_agent_blocks_before_routing() -> None:
    handler = CountingHandler(READ_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    # Correct task, unregistered agent id.
    run = run_task(registry, make_task(), "agent-that-does-not-exist")

    assert run.history == INELIGIBLE_PIPELINE
    assert run.state is OrchestrationState.BLOCKED
    assert run.selected_agent_id is None
    assert handler.task_ids == []
    assert_well_formed(run.history, run.state, agent_selected=False)


def test_trajectory_capability_mismatch_blocks_before_routing() -> None:
    """A registered agent that cannot accept the task blocks, it does not route."""

    handler = CountingHandler(READ_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    # Task demands mutate_design; capability only holds read.
    run = run_task(
        registry,
        make_task(permissions=frozenset({Permission.MUTATE_DESIGN})),
        READ_AGENT,
    )

    assert run.history == INELIGIBLE_PIPELINE
    assert run.state is OrchestrationState.BLOCKED
    assert handler.task_ids == []
    assert_well_formed(run.history, run.state, agent_selected=False)


def test_trajectory_insufficient_evidence_is_its_own_terminal_state() -> None:
    handler = CountingHandler(READ_AGENT, ResultStatus.INSUFFICIENT_EVIDENCE)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    run = run_task(registry, make_task(), READ_AGENT)

    assert run.history == (
        OrchestrationState.CREATED,
        OrchestrationState.VALIDATED,
        OrchestrationState.ROUTED,
        OrchestrationState.DELEGATING,
        OrchestrationState.INSUFFICIENT_EVIDENCE,
    )
    assert run.state is OrchestrationState.INSUFFICIENT_EVIDENCE
    assert handler.task_ids == ["task-trajectory"]
    assert_well_formed(run.history, run.state, agent_selected=True)


def test_trajectory_standalone_task_is_refused_by_the_orchestrator() -> None:
    """A contract-valid standalone task never reaches ``validated`` here.

    ``TaskContract`` already rejects an invalid caller/mode pair at construction,
    so the orchestrator's own authority check is only reachable by a *valid*
    standalone task being handed to the orchestrator. That is defence in depth,
    and the trajectory shows the refusal happening before any routing.
    """

    handler = CountingHandler(READ_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    # Valid for a direct engineer call, invalid for the orchestrator.
    task = make_task(
        caller=Caller.ENGINEER,
        execution_mode=ExecutionMode.STANDALONE,
    )
    run = run_task(registry, task, READ_AGENT)

    assert run.history == AUTHORITY_VIOLATION_PIPELINE
    assert run.state is OrchestrationState.FAILED
    assert "DelegationBoundaryError" in (run.error or "")
    assert handler.task_ids == []
    assert_well_formed(run.history, run.state, agent_selected=False)


def test_contract_layer_rejects_an_invalid_authority_pair_before_any_call() -> None:
    """The pair check exists twice: in the contract and in the orchestrator.

    Asserting the lower layer independently keeps the orchestrator check from
    quietly becoming the only thing standing between a caller and a delegation.
    """

    with pytest.raises(ValueError, match="must be called by the VLSI Flow Orchestrator"):
        make_task(
            caller=Caller.ENGINEER,
            execution_mode=ExecutionMode.ORCHESTRATED,
        )


# --------------------------------------------------------------------------
# Tier 2: plan execution trajectory
# --------------------------------------------------------------------------


def test_trajectory_plan_executes_layers_then_aggregates() -> None:
    handler = CountingHandler(READ_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    READ_AGENT,
                    frozenset({Permission.READ}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            OrchestrationWorker(
                worker_id="worker-a",
                agent_id=READ_AGENT,
                task=make_task("task-a"),
            ),
        ),
    )

    run = asyncio.run(
        VlsiFlowOrchestrator(registry).execute_plan(plan),
    )

    assert run.history == PLAN_PIPELINE
    assert run.state is OrchestrationExecutionState.COMPLETED
    assert handler.task_ids == ["task-a"]


def test_trajectory_plan_stops_aggregating_completed_when_a_worker_needs_approval() -> None:
    """One gated worker must prevent the batch reporting success."""

    handler = CountingHandler(ECO_AGENT)
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    ECO_AGENT,
                    frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
                ),
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )
    plan = OrchestrationPlan(
        plan_id="plan-2",
        workers=(
            OrchestrationWorker(
                worker_id="eco",
                agent_id=ECO_AGENT,
                task=make_task(
                    "task-eco",
                    permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
                ),
            ),
        ),
    )

    run = asyncio.run(VlsiFlowOrchestrator(registry).execute_plan(plan))

    assert run.history == (
        OrchestrationExecutionState.CREATED,
        OrchestrationExecutionState.VALIDATED,
        OrchestrationExecutionState.EXECUTING,
        OrchestrationExecutionState.AGGREGATING,
        OrchestrationExecutionState.NEEDS_APPROVAL,
    )
    assert run.state is OrchestrationExecutionState.NEEDS_APPROVAL
    assert run.worker_runs[0].status is WorkerStatus.NEEDS_APPROVAL
    assert handler.task_ids == [], "no worker handler may run without its grant"


# --------------------------------------------------------------------------
# Tier 2: properties that must hold on every route
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "trajectory"),
    [
        ("read-only", READ_ONLY_PIPELINE),
        ("gated-mutation", GATED_MUTATION_PIPELINE),
        ("approved-mutation", APPROVED_MUTATION_PIPELINE),
        ("ineligible", INELIGIBLE_PIPELINE),
        ("authority-violation", AUTHORITY_VIOLATION_PIPELINE),
    ],
)
def test_canonical_trajectories_are_internally_consistent(label, trajectory) -> None:
    """Guard the fixtures themselves, so a failure above is a real regression."""

    assert_well_formed(trajectory, trajectory[-1], agent_selected=(
        OrchestrationState.ROUTED in trajectory
    )), f"{label} trajectory is not internally consistent"


def test_trajectories_are_reproducible_for_identical_inputs() -> None:
    """Determinism is what licenses exact trajectory equality in this module.

    Agent-evaluation guidance normally warns against demanding an exact
    trajectory, because a model chooses the path. Here the kernel chooses it in
    Python, so identical inputs must yield byte-identical routes. If this test
    ever fails, routing has leaked into the model and every exact assertion in
    this file has become unsafe.
    """

    def once() -> tuple:
        handler = CountingHandler(READ_AGENT)
        registry = AgentRegistry(
            [
                AgentRegistration(
                    capability=make_capability(
                        READ_AGENT,
                        frozenset({Permission.READ}),
                    ),
                    handler=handler,
                ),
            ],
            clock=lambda: RECORDED_AT,
        )
        run = run_task(registry, make_task(), READ_AGENT)
        return run.history, run.state, tuple(handler.task_ids)

    assert once() == once()