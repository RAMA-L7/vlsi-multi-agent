"""End-to-end validation of the current system without production changes.

The deterministic handlers stand in for future STA, constraint, and ECO
specialists. Tests named ``test_known_gap_*`` characterize architecture
limitations exposed by this validation rather than treating them as supported
behaviour.
"""

import asyncio
from datetime import datetime, timezone

import pytest

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovalDecision,
    ApprovalDecisionStatus,
    ApprovalRequirement,
    ApprovalSubject,
    ApprovedTool,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DelegationProvenance,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResourceBudget,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
    compute_task_fingerprint,
)
from vlsi_multi_agent.contracts.capability import ToolAdapterCapability
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.orchestrator import (
    AttemptStatus,
    OrchestrationExecutionState,
    OrchestrationPlan,
    OrchestrationState,
    OrchestrationWorker,
    VlsiFlowOrchestrator,
    WorkerStatus,
)
from vlsi_multi_agent.platform.approval import (
    ApprovalAuthorizationDeniedError,
    ApprovalRequestNotFoundError,
    ApprovalService,
    ApprovalServiceAuthorizer,
)
from vlsi_multi_agent.platform.evidence import (
    EvidenceRegistrationDeniedError,
    EvidenceRegistry,
)
from vlsi_multi_agent.registry import (
    AgentNotEligibleError,
    AgentRegistration,
    AgentRegistry,
    AgentRegistryError,
    mutation_approval_requirement,
    mutation_approval_subject,
)

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_artifact(
    artifact_id: str,
    artifact_type: str,
    hash_character: str,
    revision_id: str = "candidate-revision",
) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=artifact_id,
        artifact_type=artifact_type,
        content_hash=f"sha256:{hash_character * 64}",
        revision_id=revision_id,
    )


def make_task(
    task_id: str,
    *,
    artifacts: tuple[ArtifactReference, ...] | None = None,
    approved_tools: tuple[ApprovedTool, ...] | None = None,
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
    requested_outcome: RequestedOutcome = RequestedOutcome.INVESTIGATION,
    runtime_seconds: int = 300,
    max_retries: int = 0,
) -> TaskContract:
    task_artifacts = artifacts or (
        make_artifact(
            f"{task_id}-netlist",
            "netlist",
            "a",
            "baseline-revision",
        ),
        make_artifact(
            f"{task_id}-constraints",
            "constraints",
            "b",
            "candidate-revision",
        ),
    )
    resolved_tools = approved_tools
    if resolved_tools is None:
        resolved_tools = (ApprovedTool(adapter_id="sta-adapter", version="24.1"),)

    return TaskContract(
        task_id=task_id,
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="soc-controller",
        baseline_revision=DesignRevision(
            revision_id="baseline-revision",
            artifacts=task_artifacts,
        ),
        candidate_revision=DesignRevision(
            revision_id="candidate-revision",
            artifacts=task_artifacts,
        ),
        requested_outcome=requested_outcome,
        available_artifacts=task_artifacts,
        approved_tools=resolved_tools,
        permissions=permissions,
        resource_budget=ResourceBudget(
            runtime_seconds=runtime_seconds,
            compute_units=4,
            licence_units=2,
            storage_gb=8,
            max_retries=max_retries,
        ),
    )


def make_capability(
    agent_id: str,
    *,
    required_artifacts: tuple[str, ...] = ("netlist", "constraints"),
    tool_adapters: tuple[ToolAdapterCapability, ...] | None = None,
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
    cost_profile: CostProfile | None = None,
    safety_policy: SafetyPolicy | None = None,
) -> AgentCapability:
    resolved_adapters = tool_adapters
    if resolved_adapters is None:
        resolved_adapters = (
            ToolAdapterCapability(
                adapter_id="sta-adapter",
                supported_versions=("24.1",),
            ),
        )

    return AgentCapability(
        agent_id=agent_id,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=required_artifacts,
        skills=("deterministic-diagnostic",),
        tool_adapters=resolved_adapters,
        permissions=permissions,
        cost_profile=(
            cost_profile
            if cost_profile is not None
            else CostProfile(
                expected_runtime_seconds=120,
                expected_compute_units=2,
                expected_licence_units=1,
                expected_storage_gb=4,
            )
        ),
        safety_and_abstention=(
            safety_policy if safety_policy is not None else SafetyPolicy()
        ),
    )


def make_evidence(
    task: TaskContract,
    *,
    evidence_id: str,
    producer: str,
    hash_character: str,
    assumptions: tuple[str, ...] = ("deterministic validation fixture",),
) -> EvidenceReference:
    return EvidenceReference(
        evidence_id=evidence_id,
        artifact=make_artifact(
            f"{evidence_id}-artifact",
            "timing-report",
            hash_character,
            task.candidate_revision.revision_id,
        ),
        producer=producer,
        producer_version="24.1",
        recorded_at=RECORDED_AT,
        assumptions=assumptions,
    )


def make_result(
    task: TaskContract,
    agent_id: str,
    *,
    result_id: str | None = None,
    status: ResultStatus = ResultStatus.COMPLETED,
    evidence: tuple[EvidenceReference, ...] = (),
    findings: tuple[Finding, ...] = (),
    approvals: tuple[ApprovalRequirement, ...] = (),
    provenance: DelegationProvenance | None = None,
) -> ResultContract:
    return ResultContract(
        result_id=result_id or f"result-{task.task_id}",
        task_id=task.task_id,
        agent_id=agent_id,
        agent_version="1.0.0",
        status=status,
        findings=findings,
        confidence=ConfidenceAssessment(
            value=0.8,
            basis="Deterministic mock EDA evidence",
            limitations=("No physical implementation is present in the fixture",),
        ),
        evidence=evidence,
        required_approvals=approvals,
        provenance=provenance,
    )


def make_finding_result(
    task: TaskContract,
    agent_id: str,
    *,
    finding_id: str,
    summary: str,
    evidence_id: str,
    producer: str,
    hash_character: str,
) -> ResultContract:
    evidence = (
        make_evidence(
            task,
            evidence_id=evidence_id,
            producer=producer,
            hash_character=hash_character,
        ),
    )
    finding = Finding(
        finding_id=finding_id,
        summary=summary,
        rank=1,
        evidence_ids=(evidence_id,),
    )
    return make_result(
        task,
        agent_id,
        evidence=evidence,
        findings=(finding,),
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


def make_registry(*registrations: AgentRegistration) -> AgentRegistry:
    return AgentRegistry(registrations)


def make_registry_with_authorization(
    authorization: object,
    *registrations: AgentRegistration,
) -> AgentRegistry:
    return AgentRegistry(registrations, authorization=authorization)


def run_plan(
    orchestrator: VlsiFlowOrchestrator,
    plan: OrchestrationPlan,
    *,
    timeout_seconds: float | None = None,
) -> OrchestrationExecutionState:
    return asyncio.run(
        orchestrator.execute_plan(
            plan,
            timeout_seconds=timeout_seconds,
        ),
    )


def test_scenario_01_successful_sta_diagnostic_preserves_provenance_and_evidence() -> None:
    task = make_task("sta-setup-failure")
    capability = make_capability("sta-closure-agent")

    async def sta_handler(delegate_task: TaskContract) -> ResultContract:
        return make_finding_result(
            delegate_task,
            capability.agent_id,
            finding_id="setup-hold-violation",
            summary=(
                "The setup path from launch_reg_q_reg requires 0.182 ns more than "
                "the configured clock requirement"
            ),
            evidence_id="sta-setup-report",
            producer="sta-adapter",
            hash_character="c",
        )

    registry = make_registry(
        AgentRegistration(
            capability=capability,
            handler=sta_handler,
        ),
    )
    orchestrator = VlsiFlowOrchestrator(registry)

    run = asyncio.run(
        orchestrator.execute_task(
            task,
            agent_id=capability.agent_id,
        ),
    )

    assert run.state is OrchestrationState.COMPLETED
    assert run.result is not None
    provenance = run.result.provenance
    assert provenance is not None
    assert provenance.task_id == task.task_id
    assert provenance.agent_id == capability.agent_id
    assert provenance.agent_version == capability.version
    assert provenance.task_fingerprint == compute_task_fingerprint(task)
    assert provenance.granted_permissions == (Permission.READ,)
    assert provenance.approved_tools == task.approved_tools
    assert run.result.evidence[0].producer == "sta-adapter"

    evidence_registry = EvidenceRegistry()
    registered = evidence_registry.register_result(
        task=task,
        capability=capability,
        result=run.result,
    )

    assert len(registered) == 1
    record = registered[0]
    assert record.task_fingerprint == provenance.task_fingerprint
    assert record.delegation_id == provenance.delegation_id
    assert record.agent_id == capability.agent_id
    assert record.capability_version == capability.version
    assert record.producer == "sta-adapter"
    assert record.producer_version == "24.1"
    assert record.artifact.content_hash == f"sha256:{'c' * 64}"
    assert record.finding_ids == ("setup-hold-violation",)
    assert evidence_registry.get_by_hash(record.record_hash) == record


def test_scenario_02_capability_mismatch_is_rejected_before_handler_execution() -> None:
    handler_called = False

    async def handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal handler_called
        handler_called = True
        return make_result(delegate_task, "sta-closure-agent")

    capability = make_capability(
        "sta-closure-agent",
        required_artifacts=("parasitics",),
        tool_adapters=(),
    )
    registry = make_registry(
        AgentRegistration(
            capability=capability,
            handler=handler,
        ),
    )
    task = make_task("sta-capability-mismatch")

    assert registry.candidate_ids(task) == ()
    with pytest.raises(AgentNotEligibleError) as error:
        asyncio.run(registry.delegate(capability.agent_id, task))

    assert "required artifact types are missing: parasitics" in str(error.value)
    assert "adapter is not approved by capability: sta-adapter" in str(error.value)
    assert handler_called is False


def test_scenario_03_resource_budget_mismatch_is_rejected_before_handler_execution() -> None:
    handler_called = False

    async def handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal handler_called
        handler_called = True
        return make_result(delegate_task, "sta-closure-agent")

    capability = make_capability(
        "sta-closure-agent",
        cost_profile=CostProfile(
            expected_runtime_seconds=600,
            expected_compute_units=2,
            expected_licence_units=1,
            expected_storage_gb=4,
        ),
    )
    registry = make_registry(
        AgentRegistration(
            capability=capability,
            handler=handler,
        ),
    )
    task = make_task("sta-budget-rejection", runtime_seconds=60)

    assert registry.candidate_ids(task) == ()
    with pytest.raises(
        AgentNotEligibleError,
        match="capability expects runtime_seconds=600, but task budget is 60",
    ):
        asyncio.run(registry.delegate(capability.agent_id, task))
    assert handler_called is False


def test_scenario_04_insufficient_evidence_is_not_promoted_to_a_conclusion() -> None:
    capability = make_capability("sta-closure-agent")

    async def handler(delegate_task: TaskContract) -> ResultContract:
        return make_result(
            delegate_task,
            capability.agent_id,
            status=ResultStatus.INSUFFICIENT_EVIDENCE,
        )

    task = make_task("sta-missing-timing-report")
    orchestrator = VlsiFlowOrchestrator(
        make_registry(
            AgentRegistration(
                capability=capability,
                handler=handler,
            ),
        ),
    )

    run = asyncio.run(
        orchestrator.execute_task(
            task,
            agent_id=capability.agent_id,
        ),
    )

    assert run.state is OrchestrationState.INSUFFICIENT_EVIDENCE
    assert run.result is not None
    assert run.result.status is ResultStatus.INSUFFICIENT_EVIDENCE
    assert run.result.findings == ()
    assert run.result.evidence == ()

    evidence_registry = EvidenceRegistry()
    assert evidence_registry.register_result(
        task=task,
        capability=capability,
        result=run.result,
    ) == ()
    assert evidence_registry.records == ()


def test_scenario_05_conflicting_evidence_blocks_arbitrary_diagnosis() -> None:
    setup_task = make_task(
        "sta-setup-analysis",
        approved_tools=(
            ApprovedTool(adapter_id="sta-setup-adapter", version="24.1"),
        ),
    )
    hold_task = make_task(
        "sta-hold-analysis",
        approved_tools=(
            ApprovedTool(adapter_id="sta-hold-adapter", version="24.1"),
        ),
    )
    aggregation_task = make_task("sta-diagnosis-aggregation")

    setup_capability = make_capability(
        "sta-setup-agent",
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="sta-setup-adapter",
                supported_versions=("24.1",),
            ),
        ),
    )
    hold_capability = make_capability(
        "sta-hold-agent",
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="sta-hold-adapter",
                supported_versions=("24.1",),
            ),
        ),
    )
    aggregation_capability = make_capability("sta-aggregation-agent")
    aggregation_called = False

    async def setup_handler(delegate_task: TaskContract) -> ResultContract:
        return make_finding_result(
            delegate_task,
            setup_capability.agent_id,
            finding_id="root-cause-candidate",
            summary="The dominant root cause is excessive launch-path logic depth",
            evidence_id="setup-evidence",
            producer="sta-setup-adapter",
            hash_character="d",
        )

    async def hold_handler(delegate_task: TaskContract) -> ResultContract:
        return make_finding_result(
            delegate_task,
            hold_capability.agent_id,
            finding_id="root-cause-candidate",
            summary="The dominant root cause is clock uncertainty on the capture path",
            evidence_id="hold-evidence",
            producer="sta-hold-adapter",
            hash_character="e",
        )

    async def aggregation_handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal aggregation_called
        aggregation_called = True
        return make_result(delegate_task, aggregation_capability.agent_id)

    plan = OrchestrationPlan(
        plan_id="conflicting-sta-diagnosis",
        workers=(
            make_worker(
                "aggregation",
                aggregation_capability.agent_id,
                aggregation_task,
                depends_on=("hold", "setup"),
            ),
            make_worker("setup", setup_capability.agent_id, setup_task),
            make_worker("hold", hold_capability.agent_id, hold_task),
        ),
    )
    run = run_plan(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=setup_capability,
                    handler=setup_handler,
                ),
                AgentRegistration(
                    capability=hold_capability,
                    handler=hold_handler,
                ),
                AgentRegistration(
                    capability=aggregation_capability,
                    handler=aggregation_handler,
                ),
            ),
        ),
        plan,
    )

    worker_by_id = {worker.worker_id: worker for worker in run.worker_runs}
    assert run.state is OrchestrationExecutionState.CONFLICTED
    assert worker_by_id["setup"].status is WorkerStatus.COMPLETED
    assert worker_by_id["hold"].status is WorkerStatus.COMPLETED
    assert worker_by_id["aggregation"].status is WorkerStatus.BLOCKED
    assert aggregation_called is False
    assert len(run.conflicts) == 1
    assert run.conflicts[0].finding_id == "root-cause-candidate"
    assert run.conflicts[0].worker_ids == ("hold", "setup")


def test_scenario_06_rejected_approval_does_not_authorize_protected_action() -> None:
    approval_service = ApprovalService(clock=lambda: RECORDED_AT)
    requirement = ApprovalRequirement(
        approval_id="approval-eco-42",
        owner="physical-design-owner",
        action="Apply bounded ECO repair u_buf_42/EN",
        reason="The repair changes a timing-critical register enable path",
    )
    subject = ApprovalSubject(
        task_id="eco-repair-42",
        agent_id="eco-revalidation-agent",
        permission=Permission.MUTATE_DESIGN,
        action=requirement.action,
        proposal_hash="f" * 64,
    )
    approval_service.create_request(
        request_id="request-eco-42",
        requirement=requirement,
        subject=subject,
        now=RECORDED_AT,
    )
    approval_service.record_decision(
        ApprovalDecision(
            decision_id="decision-eco-42-rejected",
            request_id="request-eco-42",
            decided_by="physical-design-owner",
            decision=ApprovalDecisionStatus.REJECTED,
            decided_at=RECORDED_AT,
            rationale="The proposed ECO lacks complete downstream rerun evidence",
        ),
    )

    with pytest.raises(
        ApprovalAuthorizationDeniedError,
        match="latest approval decision is not approved",
    ):
        approval_service.authorize(
            request_id="request-eco-42",
            subject=subject,
            now=RECORDED_AT,
        )

    protected_action_called = False
    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
        safety_policy=SafetyPolicy(
            approval_required_actions=("mutate_design",),
        ),
    )
    task = make_task(
        "eco-repair-42",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    async def eco_handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal protected_action_called
        protected_action_called = True
        return make_result(
            delegate_task,
            capability.agent_id,
            status=ResultStatus.NEEDS_APPROVAL,
            approvals=(requirement,),
        )

    orchestrator = VlsiFlowOrchestrator(
        make_registry(
            AgentRegistration(
                capability=capability,
                handler=eco_handler,
            ),
        ),
    )
    run = asyncio.run(
        orchestrator.execute_task(
            task,
            agent_id=capability.agent_id,
        ),
    )

    assert run.state is OrchestrationState.NEEDS_APPROVAL
    assert run.result is not None
    # The rejected proposal never reached the agent, so the registry derived the
    # approval requirement itself rather than reporting one invented by the model.
    assert run.result.required_approvals == (
        mutation_approval_requirement(task=task, capability=capability),
    )
    assert run.result.required_approvals != (requirement,)
    assert approval_service.grants == ()
    assert protected_action_called is False


def test_mutation_requires_approval_before_the_agent_runs() -> None:
    """A MUTATE_DESIGN task must never reach its handler before approval.

    The capability still declares ``approval_required_actions`` as before, but the
    gate keys on the typed ``Permission.MUTATE_DESIGN`` grant rather than that
    free-text policy, so the invariant holds regardless of how it is worded.
    """

    protected_action_called = False
    requirement = ApprovalRequirement(
        approval_id="approval-declared-but-unenforced",
        owner="physical-design-owner",
        action="Mutate the candidate design",
        reason="The capability declares this action approval-dependent",
    )
    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
        safety_policy=SafetyPolicy(
            approval_required_actions=("mutate_design",),
        ),
    )
    task = make_task(
        "eco-unenforced-mutation",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    async def unsafe_handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal protected_action_called
        protected_action_called = True
        return make_result(
            delegate_task,
            capability.agent_id,
            status=ResultStatus.NEEDS_APPROVAL,
            approvals=(requirement,),
        )

    run = asyncio.run(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=capability,
                    handler=unsafe_handler,
                ),
            ),
        ).execute_task(
            task,
            agent_id=capability.agent_id,
        ),
    )

    assert run.state is OrchestrationState.NEEDS_APPROVAL
    assert protected_action_called is False
    assert run.result is not None
    assert run.result.status is ResultStatus.NEEDS_APPROVAL
    assert run.result.required_approvals == (
        mutation_approval_requirement(task=task, capability=capability),
    )
    assert run.result.findings == ()
    assert run.result.evidence == ()
    assert run.result.provenance is not None
    assert run.result.provenance.agent_id == capability.agent_id


def test_scenario_07_forged_provenance_and_task_identity_are_rejected() -> None:
    capability = make_capability("sta-closure-agent")
    task = make_task("sta-forged-provenance")
    forged_provenance = DelegationProvenance.from_task(
        task=task,
        capability=capability,
        recorded_at=RECORDED_AT,
    )

    async def provenance_handler(delegate_task: TaskContract) -> ResultContract:
        return make_result(
            delegate_task,
            capability.agent_id,
            provenance=forged_provenance,
        )

    provenance_registry = make_registry(
        AgentRegistration(
            capability=capability,
            handler=provenance_handler,
        ),
    )
    with pytest.raises(
        AgentRegistryError,
        match="must not self-assert delegation provenance",
    ):
        asyncio.run(
            provenance_registry.delegate(capability.agent_id, task),
        )

    async def wrong_task_handler(delegate_task: TaskContract) -> ResultContract:
        valid_result = make_result(delegate_task, capability.agent_id)
        return ResultContract.model_validate(
            {
                **valid_result.model_dump(mode="python"),
                "task_id": "different-task",
            },
        )

    identity_registry = make_registry(
        AgentRegistration(
            capability=capability,
            handler=wrong_task_handler,
        ),
    )
    with pytest.raises(
        AgentRegistryError,
        match="result for a different task",
    ):
        asyncio.run(identity_registry.delegate(capability.agent_id, task))


def test_evidence_registry_accepts_authorized_producer_identity_and_version() -> None:
    capability = make_capability("sta-closure-agent")
    task = make_task("sta-authorized-producer")
    provenance = DelegationProvenance.from_task(
        task=task,
        capability=capability,
        recorded_at=RECORDED_AT,
    )
    evidence = (
        make_evidence(
            task,
            evidence_id="authorized-producer-evidence",
            producer="sta-adapter",
            hash_character="1",
        ),
    )
    result = make_result(
        task,
        capability.agent_id,
        evidence=evidence,
        provenance=provenance,
    )
    evidence_registry = EvidenceRegistry()

    records = evidence_registry.register_result(
        task=task,
        capability=capability,
        result=result,
    )

    assert len(records) == 1
    assert records[0].producer == "sta-adapter"
    assert records[0].producer_version == "24.1"


@pytest.mark.parametrize(
    ("task_tool_version", "producer"),
    (
        ("24.1", "unapproved-fabric-adapter"),
        ("23.1", "sta-adapter"),
    ),
    ids=("producer-identity", "producer-version"),
)
def test_evidence_registry_rejects_unauthorized_producer_identity_or_version(
    task_tool_version: str,
    producer: str,
) -> None:
    capability = make_capability(
        "sta-closure-agent",
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="sta-adapter",
                supported_versions=(task_tool_version,),
            ),
        ),
    )
    task = make_task(
        f"sta-unauthorized-producer-{task_tool_version}",
        approved_tools=(
            ApprovedTool(
                adapter_id="sta-adapter",
                version=task_tool_version,
            ),
        ),
    )
    provenance = DelegationProvenance.from_task(
        task=task,
        capability=capability,
        recorded_at=RECORDED_AT,
    )
    evidence = (
        make_evidence(
            task,
            evidence_id="unauthorized-producer-evidence",
            producer=producer,
            hash_character="1",
        ),
    )
    result = make_result(
        task,
        capability.agent_id,
        evidence=evidence,
        provenance=provenance,
    )
    evidence_registry = EvidenceRegistry()

    with pytest.raises(
        EvidenceRegistrationDeniedError,
        match="evidence producer identity or version is not authorized",
    ):
        evidence_registry.register_result(
            task=task,
            capability=capability,
            result=result,
        )

    assert evidence_registry.records == ()


def test_scenario_08_timeout_retries_are_bounded_and_cancelled() -> None:
    async def hanging_handler(delegate_task: TaskContract) -> ResultContract:
        await asyncio.Event().wait()
        raise AssertionError("the timed-out handler must be cancelled")

    task = make_task(
        "sta-timeout",
        max_retries=2,
    )
    capability = make_capability("sta-closure-agent")
    plan = OrchestrationPlan(
        plan_id="sta-timeout-plan",
        workers=(
            make_worker(
                "sta-worker",
                capability.agent_id,
                task,
            ),
        ),
    )

    run = run_plan(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=capability,
                    handler=hanging_handler,
                ),
            ),
        ),
        plan,
        timeout_seconds=0.001,
    )

    assert run.state is OrchestrationExecutionState.TIMED_OUT
    worker_run = run.worker_runs[0]
    assert worker_run.status is WorkerStatus.TIMED_OUT
    assert worker_run.attempt_count == 3
    assert tuple(attempt.attempt_number for attempt in worker_run.attempts) == (
        1,
        2,
        3,
    )
    assert all(
        attempt.status is AttemptStatus.TIMED_OUT
        for attempt in worker_run.attempts
    )
    assert worker_run.result is None


def test_scenario_08_partial_result_is_retained_without_successful_aggregation() -> None:
    successful_task = make_task("sta-partial-success")
    failed_task = make_task("sta-partial-failure")
    successful_capability = make_capability("sta-log-agent")
    failed_capability = make_capability("sta-constraint-agent")

    async def successful_handler(delegate_task: TaskContract) -> ResultContract:
        return make_finding_result(
            delegate_task,
            successful_capability.agent_id,
            finding_id="observed-timing-path",
            summary="A setup path was observed but downstream attribution is unavailable",
            evidence_id="partial-log-evidence",
            producer="sta-adapter",
            hash_character="2",
        )

    async def failed_handler(delegate_task: TaskContract) -> ResultContract:
        raise RuntimeError("constraint report extraction failed")

    plan = OrchestrationPlan(
        plan_id="sta-partial-plan",
        workers=(
            make_worker(
                "failed-branch",
                failed_capability.agent_id,
                failed_task,
            ),
            make_worker(
                "successful-branch",
                successful_capability.agent_id,
                successful_task,
            ),
        ),
    )
    run = run_plan(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=failed_capability,
                    handler=failed_handler,
                ),
                AgentRegistration(
                    capability=successful_capability,
                    handler=successful_handler,
                ),
            ),
        ),
        plan,
    )

    worker_by_id = {worker.worker_id: worker for worker in run.worker_runs}
    assert run.state is OrchestrationExecutionState.FAILED
    assert worker_by_id["failed-branch"].status is WorkerStatus.FAILED
    assert worker_by_id["successful-branch"].status is WorkerStatus.COMPLETED
    assert [
        result.task_id for result in run.completed_results
    ] == [successful_task.task_id]
    assert len(run.results) == 1


def test_scenario_09_dependency_graph_executes_in_deterministic_order() -> None:
    calls: list[str] = []
    log_task = make_task("dependency-log-analysis")
    constraint_task = make_task("dependency-constraint-inspection")
    diagnosis_task = make_task("dependency-diagnosis-aggregation")
    log_capability = make_capability("dependency-log-agent")
    constraint_capability = make_capability("dependency-constraint-agent")
    diagnosis_capability = make_capability("dependency-diagnosis-agent")

    async def log_handler(delegate_task: TaskContract) -> ResultContract:
        calls.append("log-analysis")
        return make_result(delegate_task, log_capability.agent_id)

    async def constraint_handler(delegate_task: TaskContract) -> ResultContract:
        calls.append("constraint-inspection")
        return make_result(delegate_task, constraint_capability.agent_id)

    async def diagnosis_handler(delegate_task: TaskContract) -> ResultContract:
        calls.append("diagnosis-aggregation")
        return make_result(delegate_task, diagnosis_capability.agent_id)

    plan = OrchestrationPlan(
        plan_id="dependency-diagnostic-plan",
        workers=(
            make_worker(
                "diagnosis",
                diagnosis_capability.agent_id,
                diagnosis_task,
                depends_on=("constraints",),
            ),
            make_worker(
                "constraints",
                constraint_capability.agent_id,
                constraint_task,
                depends_on=("log",),
            ),
            make_worker("log", log_capability.agent_id, log_task),
        ),
    )
    run = run_plan(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=log_capability,
                    handler=log_handler,
                ),
                AgentRegistration(
                    capability=constraint_capability,
                    handler=constraint_handler,
                ),
                AgentRegistration(
                    capability=diagnosis_capability,
                    handler=diagnosis_handler,
                ),
            ),
        ),
        plan,
    )

    assert calls == [
        "log-analysis",
        "constraint-inspection",
        "diagnosis-aggregation",
    ]
    assert run.state is OrchestrationExecutionState.COMPLETED
    assert all(
        worker.status is WorkerStatus.COMPLETED
        for worker in run.worker_runs
    )


def test_scenario_09_dependency_failure_blocks_downstream_aggregation() -> None:
    calls: list[str] = []
    diagnosis_called = False
    log_task = make_task("dependency-failure-log")
    constraint_task = make_task("dependency-failure-constraints")
    diagnosis_task = make_task("dependency-failure-diagnosis")
    log_capability = make_capability("dependency-failure-log-agent")
    constraint_capability = make_capability("dependency-failure-constraint-agent")
    diagnosis_capability = make_capability("dependency-failure-diagnosis-agent")

    async def log_handler(delegate_task: TaskContract) -> ResultContract:
        calls.append("log")
        return make_result(delegate_task, log_capability.agent_id)

    async def constraint_handler(delegate_task: TaskContract) -> ResultContract:
        calls.append("constraints")
        raise RuntimeError("constraint inspection failed")

    async def diagnosis_handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal diagnosis_called
        diagnosis_called = True
        return make_result(delegate_task, diagnosis_capability.agent_id)

    plan = OrchestrationPlan(
        plan_id="dependency-failure-plan",
        workers=(
            make_worker(
                "diagnosis",
                diagnosis_capability.agent_id,
                diagnosis_task,
                depends_on=("constraints",),
            ),
            make_worker(
                "constraints",
                constraint_capability.agent_id,
                constraint_task,
                depends_on=("log",),
            ),
            make_worker("log", log_capability.agent_id, log_task),
        ),
    )
    run = run_plan(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(
                    capability=log_capability,
                    handler=log_handler,
                ),
                AgentRegistration(
                    capability=constraint_capability,
                    handler=constraint_handler,
                ),
                AgentRegistration(
                    capability=diagnosis_capability,
                    handler=diagnosis_handler,
                ),
            ),
        ),
        plan,
    )

    worker_by_id = {worker.worker_id: worker for worker in run.worker_runs}
    assert calls == ["log", "constraints"]
    assert run.state is OrchestrationExecutionState.FAILED
    assert worker_by_id["log"].status is WorkerStatus.COMPLETED
    assert worker_by_id["constraints"].status is WorkerStatus.FAILED
    assert worker_by_id["diagnosis"].status is WorkerStatus.BLOCKED
    assert diagnosis_called is False


def test_scenario_10_evidence_proposal_and_authority_remain_separate() -> None:
    capability = make_capability("sta-closure-agent")
    task = make_task("authority-separation")
    provenance = DelegationProvenance.from_task(
        task=task,
        capability=capability,
        recorded_at=RECORDED_AT,
    )
    evidence = (
        make_evidence(
            task,
            evidence_id="authority-evidence",
            producer="sta-adapter",
            hash_character="3",
        ),
    )
    result = make_result(
        task,
        capability.agent_id,
        evidence=evidence,
        provenance=provenance,
    )
    evidence_registry = EvidenceRegistry()
    record = evidence_registry.register_result(
        task=task,
        capability=capability,
        result=result,
    )[0]
    approval_service = ApprovalService(clock=lambda: RECORDED_AT)
    proposal_subject = ApprovalSubject(
        task_id=task.task_id,
        agent_id=capability.agent_id,
        permission=Permission.MUTATE_DESIGN,
        action="Apply an ECO proposed by the diagnostic result",
        proposal_hash="4" * 64,
    )

    with pytest.raises(ApprovalRequestNotFoundError):
        approval_service.authorize(
            request_id=record.evidence_id,
            subject=proposal_subject,
            now=RECORDED_AT,
        )

    result_without_registry_provenance = make_result(
        task,
        capability.agent_id,
        result_id="proposal-masquerading-as-evidence",
        evidence=evidence,
    )
    with pytest.raises(
        EvidenceRegistrationDeniedError,
        match="requires registry-generated provenance",
    ):
        evidence_registry.register_result(
            task=task,
            capability=capability,
            result=result_without_registry_provenance,
        )

    permission_handler_called = False

    async def permission_handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal permission_handler_called
        permission_handler_called = True
        return make_result(delegate_task, capability.agent_id)

    limited_capability = make_capability(
        "read-only-sta-agent",
        permissions=frozenset({Permission.READ}),
    )
    escalated_task = make_task(
        "agent-permission-escalation",
        permissions=frozenset(
            {
                Permission.READ,
                Permission.MUTATE_DESIGN,
            },
        ),
    )
    limited_registry = make_registry(
        AgentRegistration(
            capability=limited_capability,
            handler=permission_handler,
        ),
    )

    assert limited_registry.candidate_ids(escalated_task) == ()
    with pytest.raises(
        AgentNotEligibleError,
        match="permissions exceed capability: mutate_design",
    ):
        asyncio.run(
            limited_registry.delegate(
                limited_capability.agent_id,
                escalated_task,
            ),
        )
    assert permission_handler_called is False


# ---------------------------------------------------------------------------
# Approval boundary: a protected mutation must not execute before authorization.
# ---------------------------------------------------------------------------


def approve_mutation(
    service: ApprovalService,
    *,
    task: TaskContract,
    capability: AgentCapability,
    request_id: str,
    decision_id: str,
) -> None:
    """Record a human approval for the exact mutation the registry will gate."""

    subject = mutation_approval_subject(task=task, capability=capability)
    requirement = mutation_approval_requirement(task=task, capability=capability)
    service.create_request(
        request_id=request_id,
        requirement=requirement,
        subject=subject,
        now=RECORDED_AT,
    )
    service.record_decision(
        ApprovalDecision(
            decision_id=decision_id,
            request_id=request_id,
            decided_by=requirement.owner,
            decision=ApprovalDecisionStatus.APPROVED,
            decided_at=RECORDED_AT,
            rationale="Approved for a bounded, reversible single ECO",
        ),
    )
    service.authorize(
        request_id=request_id,
        subject=subject,
        now=RECORDED_AT,
    )


def make_mutating_registry(
    *,
    authorization: object | None = None,
    handler: object,
) -> AgentRegistry:
    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    registry = (
        make_registry_with_authorization(authorization)
        if authorization is not None
        else make_registry()
    )
    registry.register(
        AgentRegistration(capability=capability, handler=handler),
    )
    return registry


def test_unauthorized_mutation_never_invokes_the_handler() -> None:
    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    registry = make_mutating_registry(handler=counting_handler)
    task = make_task(
        "eco-unapproved-mutation",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    result = asyncio.run(registry.delegate("eco-revalidation-agent", task))

    assert invocations == []
    assert result.status is ResultStatus.NEEDS_APPROVAL
    assert result.required_approvals
    assert result.findings == ()
    assert result.evidence == ()
    assert result.provenance is not None


@pytest.mark.parametrize(
    "approval_required_actions",
    ((), ("design change",), ("unrelated-declarative-text",)),
    ids=("empty", "unrelated-free-text", "other-free-text"),
)
def test_gate_ignores_free_text_safety_policy_wording(
    approval_required_actions: tuple[str, ...],
) -> None:
    """Enforcement keys on the typed permission, not the policy's wording."""

    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
        safety_policy=SafetyPolicy(
            approval_required_actions=approval_required_actions,
        ),
    )
    task = make_task(
        "eco-free-text-policy",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    result = asyncio.run(
        make_registry(AgentRegistration(capability=capability, handler=counting_handler))
        .delegate(capability.agent_id, task)
    )

    assert invocations == []
    assert result.status is ResultStatus.NEEDS_APPROVAL


def test_read_only_task_executes_without_any_approval() -> None:
    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "sta-closure-agent")

    capability = make_capability("sta-closure-agent")
    task = make_task("sta-read-only")

    result = asyncio.run(
        make_registry(AgentRegistration(capability=capability, handler=counting_handler))
        .delegate(capability.agent_id, task)
    )

    assert invocations == ["sta-read-only"]
    assert result.status is ResultStatus.COMPLETED
    assert result.required_approvals == ()


def test_gate_requires_both_task_and_capability_to_hold_the_permission() -> None:
    """The gate is the intersection, not either side alone.

    A capability that *can* mutate must still run a read-only task without
    approval; approval is required only when the task actually requests the
    protected permission the capability also holds.
    """

    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    mutating_capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    read_only_task = make_task(
        "eco-read-only-subtask",
        permissions=frozenset({Permission.READ}),
    )

    result = asyncio.run(
        make_registry(
            AgentRegistration(
                capability=mutating_capability,
                handler=counting_handler,
            ),
        ).delegate(mutating_capability.agent_id, read_only_task)
    )

    assert invocations == ["eco-read-only-subtask"]
    assert result.status is ResultStatus.COMPLETED
    assert result.required_approvals == ()


def test_gate_never_creates_a_grant_or_decision() -> None:
    """The orchestrator may request approval but never self-authorize."""

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        raise AssertionError("an unauthorized mutation must not reach the handler")

    approval_service = ApprovalService(clock=lambda: RECORDED_AT)
    registry = make_mutating_registry(
        authorization=ApprovalServiceAuthorizer(approval_service),
        handler=counting_handler,
    )
    task = make_task(
        "eco-no-self-grant",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    result = asyncio.run(registry.delegate("eco-revalidation-agent", task))

    assert result.status is ResultStatus.NEEDS_APPROVAL
    assert approval_service.grants == ()
    assert approval_service.decisions == ()
    assert approval_service.requests == ()
    assert approval_service.uses == ()


def test_approval_requirement_is_deterministic_across_identical_runs() -> None:
    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    task = make_task(
        "eco-deterministic-approval",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    first = mutation_approval_requirement(task=task, capability=capability)
    second = mutation_approval_requirement(task=task, capability=capability)

    assert first == second
    assert first.approval_id.startswith("approval-")
    assert (
        mutation_approval_subject(task=task, capability=capability).proposal_hash
        == mutation_approval_subject(task=task, capability=capability).proposal_hash
    )

    other_task = make_task(
        "eco-deterministic-approval-other",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    assert (
        mutation_approval_requirement(task=other_task, capability=capability)
        != first
    )


def test_valid_approval_permits_the_protected_handler_to_execute() -> None:
    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    approval_service = ApprovalService(clock=lambda: RECORDED_AT)
    registry = make_mutating_registry(
        authorization=ApprovalServiceAuthorizer(approval_service),
        handler=counting_handler,
    )
    task = make_task(
        "eco-approved-mutation",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    approve_mutation(
        approval_service,
        task=task,
        capability=registry.capabilities[0],
        request_id="request-eco-approved",
        decision_id="decision-eco-approved",
    )

    result = asyncio.run(registry.delegate("eco-revalidation-agent", task))

    assert invocations == ["eco-approved-mutation"]
    assert result.status is ResultStatus.COMPLETED
    assert len(approval_service.uses) == 1


def test_approval_grant_is_single_use_and_cannot_be_replayed() -> None:
    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    approval_service = ApprovalService(clock=lambda: RECORDED_AT)
    registry = make_mutating_registry(
        authorization=ApprovalServiceAuthorizer(approval_service),
        handler=counting_handler,
    )
    task = make_task(
        "eco-replay-attempt",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    approve_mutation(
        approval_service,
        task=task,
        capability=registry.capabilities[0],
        request_id="request-eco-replay",
        decision_id="decision-eco-replay",
    )

    first = asyncio.run(registry.delegate("eco-revalidation-agent", task))
    second = asyncio.run(registry.delegate("eco-revalidation-agent", task))

    assert first.status is ResultStatus.COMPLETED
    assert second.status is ResultStatus.NEEDS_APPROVAL
    assert invocations == ["eco-replay-attempt"]
    assert len(approval_service.uses) == 1


def test_retry_without_approval_never_invokes_the_handler() -> None:
    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    task = make_task(
        "eco-retry-without-approval",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
        max_retries=2,
    )

    run = asyncio.run(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(capability=capability, handler=counting_handler),
            ),
        ).execute_task(task, agent_id=capability.agent_id)
    )

    assert invocations == []
    assert run.state is OrchestrationState.NEEDS_APPROVAL
    assert run.result is not None
    assert run.result.status is ResultStatus.NEEDS_APPROVAL


def test_direct_registry_delegate_cannot_bypass_the_gate() -> None:
    """The boundary lives in the registry, not only in the orchestrator."""

    invocations: list[str] = []

    async def counting_handler(delegate_task: TaskContract) -> ResultContract:
        invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    registry = make_mutating_registry(handler=counting_handler)
    task = make_task(
        "eco-direct-registry-bypass",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )

    result = asyncio.run(registry.delegate("eco-revalidation-agent", task))

    assert invocations == []
    assert result.status is ResultStatus.NEEDS_APPROVAL
    assert result.required_approvals == (
        mutation_approval_requirement(
            task=task,
            capability=registry.capabilities[0],
        ),
    )


def test_execute_plan_blocks_dependent_workers_on_missing_approval() -> None:
    eco_invocations: list[str] = []
    signoff_invocations: list[str] = []

    async def eco_handler(delegate_task: TaskContract) -> ResultContract:
        eco_invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "eco-revalidation-agent")

    async def signoff_handler(delegate_task: TaskContract) -> ResultContract:
        signoff_invocations.append(delegate_task.task_id)
        return make_result(delegate_task, "signoff-agent")

    eco_capability = make_capability(
        "eco-revalidation-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    signoff_capability = make_capability(
        "signoff-agent",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    eco_task = make_task(
        "plan-eco-task",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    signoff_task = make_task(
        "plan-signoff-task",
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )
    plan = OrchestrationPlan(
        plan_id="plan-approval-boundary",
        workers=(
            OrchestrationWorker(
                worker_id="eco",
                agent_id=eco_capability.agent_id,
                task=eco_task,
            ),
            OrchestrationWorker(
                worker_id="signoff",
                agent_id=signoff_capability.agent_id,
                task=signoff_task,
                depends_on=("eco",),
            ),
        ),
    )

    run = asyncio.run(
        VlsiFlowOrchestrator(
            make_registry(
                AgentRegistration(capability=eco_capability, handler=eco_handler),
                AgentRegistration(capability=signoff_capability, handler=signoff_handler),
            ),
        ).execute_plan(plan)
    )

    worker_by_id = {worker.worker_id: worker for worker in run.worker_runs}
    assert worker_by_id["eco"].status is WorkerStatus.NEEDS_APPROVAL
    assert worker_by_id["signoff"].status is WorkerStatus.BLOCKED
    assert eco_invocations == []
    assert signoff_invocations == []
