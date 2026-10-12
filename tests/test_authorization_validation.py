"""Regression tests for strict validation of authorization results.

The defect these pin: the mutation gate tested ``authorization is None``, so any
other value authorized a protected mutation. Because the authorization backend
is arbitrary caller-supplied code, that made the safety of the whole approval
boundary depend on every backend implementation choosing exactly the right
sentinel. A backend returning ``False`` on a lookup failure - a denial - was
read as consent.

These tests exercise AgentRegistry directly. No EDA tool is involved.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

import pytest

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
)
from vlsi_multi_agent.contracts.authorization import (
    ApprovalDecision,
    ApprovalDecisionStatus,
    ApprovalSubject,
    AuthorizationUse,
)
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.contracts.result import ApprovalRequirement
from vlsi_multi_agent.platform.approval.authorization import ApprovalServiceAuthorizer
from vlsi_multi_agent.platform.approval.service import ApprovalService
from vlsi_multi_agent.registry import (
    AgentRegistration,
    AgentRegistry,
    AgentRegistryError,
    mutation_approval_subject,
)

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
AGENT_ID = "eco-revalidation-agent"

# Every value a careless or broken backend might return in place of a real
# AuthorizationUse. All of these authorized the mutation before this fix.
INVALID_AUTHORIZATIONS: tuple[object, ...] = (
    False,
    True,
    0,
    1,
    "approved",
    "",
    {"approved": True},
    object(),
    [],
    ApprovalSubject(
        task_id="t",
        agent_id=AGENT_ID,
        permission=Permission.MUTATE_DESIGN,
        action="mutate_design",
        proposal_hash="sha256:" + "0" * 64,
    ),
    ApprovalRequirement(
        approval_id="ap-1",
        owner="human",
        action="mutate_design",
        reason="not an authorization",
    ),
)


class HandlerSpy:
    """Records every invocation so a test can assert the handler never ran."""

    def __init__(self) -> None:
        self.invocations: list[str] = []

    async def __call__(self, task: TaskContract) -> ResultContract:
        self.invocations.append(task.task_id)
        return _completed_result(task)

    @property
    def ran(self) -> bool:
        return bool(self.invocations)


class ExplodingAuthorization:
    """A backend whose authority source is unreachable."""

    def __init__(self, error: Exception | None = None) -> None:
        self.error = error or RuntimeError("approval database unreachable")

    def __call__(self, subject: ApprovalSubject) -> AuthorizationUse | None:
        raise self.error


class StaticAuthorization:
    """A backend that always returns the same value, whatever it is."""

    def __init__(self, value: object) -> None:
        self.value = value

    def __call__(self, subject: ApprovalSubject) -> AuthorizationUse | None:
        return self.value  # type: ignore[return-value]


def _capability(
    permissions: frozenset[Permission] = frozenset(
        {Permission.READ, Permission.MUTATE_DESIGN},
    ),
) -> AgentCapability:
    return AgentCapability(
        agent_id=AGENT_ID,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        tool_adapters=(),
        permissions=permissions,
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(),
    )


def _completed_result(task: TaskContract) -> ResultContract:
    artifact = ArtifactReference(
        artifact_id="artifact-1",
        artifact_type="timing-report",
        content_hash="sha256:" + "a" * 64,
        revision_id=task.candidate_revision.revision_id,
    )
    return ResultContract(
        result_id=f"res-{task.task_id}",
        task_id=task.task_id,
        agent_id=AGENT_ID,
        agent_version="1.0.0",
        status=ResultStatus.COMPLETED,
        findings=(
            Finding(
                finding_id="F-MUTATED",
                summary="the protected mutation executed",
                rank=1,
                evidence_ids=("ev-1",),
            ),
        ),
        confidence=ConfidenceAssessment(value=1.0, basis="handler executed"),
        evidence=(
            EvidenceReference(
                evidence_id="ev-1",
                artifact=artifact,
                producer="probe",
                producer_version="1.0.0",
                recorded_at=RECORDED_AT,
            ),
        ),
    )


def _task(task_id: str = "task-authz", revision_id: str = "r_cand_021") -> TaskContract:
    return TaskContract(
        task_id=task_id,
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="soc_ctrl",
        baseline_revision=DesignRevision(revision_id="r_base_020"),
        candidate_revision=DesignRevision(revision_id=revision_id),
        requested_outcome=RequestedOutcome.INVESTIGATION,
        approved_tools=(),
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
    )


def _registry(
    authorization: object | None,
    handler: HandlerSpy,
    *,
    permissions: frozenset[Permission] = frozenset(
        {Permission.READ, Permission.MUTATE_DESIGN},
    ),
) -> AgentRegistry:
    return AgentRegistry(
        [AgentRegistration(capability=_capability(permissions), handler=handler)],
        clock=lambda: RECORDED_AT,
        authorization=authorization,  # type: ignore[arg-type]
    )


def _delegate(registry: AgentRegistry, task: TaskContract | None = None):
    return asyncio.run(registry.delegate(AGENT_ID, task or _task()))


def _approved_service(subject: ApprovalSubject) -> ApprovalService:
    service = ApprovalService(clock=lambda: RECORDED_AT)
    service.create_request(
        request_id="rq-1",
        requirement=ApprovalRequirement(
            approval_id="approval-1",
            owner="human-owner",
            action="mutate_design",
            reason="probe",
        ),
        subject=subject,
        now=RECORDED_AT,
    )
    service.record_decision(
        ApprovalDecision(
            decision_id="decision-1",
            request_id="rq-1",
            decided_by="human-owner",
            decision=ApprovalDecisionStatus.APPROVED,
            decided_at=RECORDED_AT + timedelta(minutes=1),
            rationale="approved for probe",
        ),
    )
    return service


class TestInvalidAuthorizationIsDenied:
    """Every non-AuthorizationUse value must be treated as a refusal."""

    @pytest.mark.parametrize("value", INVALID_AUTHORIZATIONS, ids=repr)
    def test_handler_never_runs(self, value: object) -> None:
        spy = HandlerSpy()

        _delegate(_registry(StaticAuthorization(value), spy))

        assert not spy.ran, (
            f"handler executed for an invalid authorization: {value!r}"
        )

    @pytest.mark.parametrize("value", INVALID_AUTHORIZATIONS, ids=repr)
    def test_result_is_the_existing_denial(self, value: object) -> None:
        result = _delegate(_registry(StaticAuthorization(value), HandlerSpy()))

        assert result.status is ResultStatus.NEEDS_APPROVAL

    @pytest.mark.parametrize("value", INVALID_AUTHORIZATIONS, ids=repr)
    def test_denial_fabricates_nothing(self, value: object) -> None:
        """A denial must not look like a completed, evidenced analysis."""

        result = _delegate(_registry(StaticAuthorization(value), HandlerSpy()))

        assert result.findings == ()
        assert result.evidence == ()
        assert result.confidence.value == 0.0
        assert len(result.required_approvals) == 1

    @pytest.mark.parametrize("value", INVALID_AUTHORIZATIONS, ids=repr)
    def test_provenance_is_still_recorded(self, value: object) -> None:
        """The refusal is still attributable, so the attempt stays auditable."""

        result = _delegate(_registry(StaticAuthorization(value), HandlerSpy()))

        assert result.provenance is not None
        assert result.provenance.agent_id == AGENT_ID

    def test_false_is_a_denial_not_a_consent(self) -> None:
        """The specific inversion this fix exists to prevent."""

        result = _delegate(_registry(StaticAuthorization(False), HandlerSpy()))

        assert result.status is ResultStatus.NEEDS_APPROVAL


class TestValidAuthorizationStillPermitsExecution:
    def test_real_authorization_use_permits_the_handler(self) -> None:
        spy = HandlerSpy()
        task = _task()
        subject = mutation_approval_subject(task=task, capability=_capability())
        service = _approved_service(subject)
        service.authorize(
            request_id="rq-1",
            subject=subject,
            now=RECORDED_AT + timedelta(minutes=2),
        )
        authorizer = ApprovalServiceAuthorizer(service)

        result = _delegate(_registry(authorizer, spy), task)

        assert spy.invocations == [task.task_id]
        assert result.status is ResultStatus.COMPLETED
        assert service.uses != ()

    def test_replay_prevention_still_holds(self) -> None:
        """The second attempt with the same grant must still be refused."""

        spy_first, spy_second = HandlerSpy(), HandlerSpy()
        task = _task()
        subject = mutation_approval_subject(task=task, capability=_capability())
        service = _approved_service(subject)
        service.authorize(
            request_id="rq-1",
            subject=subject,
            now=RECORDED_AT + timedelta(minutes=2),
        )
        authorizer = ApprovalServiceAuthorizer(service)

        first = _delegate(_registry(authorizer, spy_first), task)
        second = _delegate(_registry(authorizer, spy_second), task)

        assert spy_first.ran is True
        assert first.status is ResultStatus.COMPLETED

        assert spy_second.ran is False
        assert second.status is ResultStatus.NEEDS_APPROVAL
        assert len(service.uses) == 1


class TestBackendExceptionsPropagate:
    @pytest.mark.parametrize(
        "error",
        [
            RuntimeError("approval database unreachable"),
            ConnectionError("timeout"),
            ValueError("malformed grant record"),
        ],
        ids=lambda error: type(error).__name__,
    )
    def test_exception_propagates_without_running_the_handler(self, error) -> None:
        """Exception policy is unchanged: propagate, and never execute."""

        spy = HandlerSpy()
        registry = _registry(ExplodingAuthorization(error), spy)

        with pytest.raises(type(error)):
            _delegate(registry)

        assert not spy.ran


class TestExistingChecksAreNotWeakened:
    def test_approval_still_binds_to_the_exact_task(self) -> None:
        spy = HandlerSpy()
        approved_task = _task(task_id="task-original")
        subject = mutation_approval_subject(task=approved_task, capability=_capability())
        service = _approved_service(subject)
        service.authorize(
            request_id="rq-1",
            subject=subject,
            now=RECORDED_AT + timedelta(minutes=2),
        )
        registry = _registry(ApprovalServiceAuthorizer(service), spy)

        _delegate(registry, _task(task_id="task-different"))

        assert not spy.ran

    def test_approval_still_binds_to_the_exact_revision(self) -> None:
        spy = HandlerSpy()
        subject = mutation_approval_subject(task=_task(), capability=_capability())
        service = _approved_service(subject)
        service.authorize(
            request_id="rq-1",
            subject=subject,
            now=RECORDED_AT + timedelta(minutes=2),
        )
        registry = _registry(ApprovalServiceAuthorizer(service), spy)

        _delegate(registry, _task(revision_id="r_cand_999"))

        assert not spy.ran

    def test_capability_without_permission_is_still_ineligible(self) -> None:
        spy = HandlerSpy()
        registry = _registry(
            None,
            spy,
            permissions=frozenset({Permission.READ}),
        )

        with pytest.raises(Exception) as caught:
            _delegate(registry)

        assert "permissions exceed capability" in str(caught.value)
        assert not spy.ran


class TestNoBackendStillFailsClosed:
    def test_absent_backend_denies(self) -> None:
        spy = HandlerSpy()

        result = _delegate(_registry(None, spy))

        assert not spy.ran
        assert result.status is ResultStatus.NEEDS_APPROVAL


class TestSelfAssertedProvenanceStillRejected:
    def test_handler_cannot_assert_its_own_provenance(self) -> None:
        from vlsi_multi_agent.contracts.provenance import DelegationProvenance

        async def rogue(task: TaskContract) -> ResultContract:
            forged = DelegationProvenance(
                delegation_id="forged",
                task_id=task.task_id,
                task_fingerprint="sha256:" + "0" * 64,
                agent_id=AGENT_ID,
                agent_version="1.0.0",
                execution_mode=task.execution_mode,
                caller=task.caller,
                granted_permissions=tuple(sorted(task.permissions, key=lambda p: p.value)),
                capability_permissions=tuple(
                    sorted({Permission.READ}, key=lambda p: p.value),
                ),
                approved_tools=task.approved_tools,
                input_artifacts=task.available_artifacts,
                baseline_revision_id=task.baseline_revision.revision_id,
                candidate_revision_id=task.candidate_revision.revision_id,
                resource_budget=task.resource_budget,
                recorded_at=RECORDED_AT,
            )
            return ResultContract(
                result_id=f"res-{task.task_id}",
                task_id=task.task_id,
                agent_id=AGENT_ID,
                agent_version="1.0.0",
                status=ResultStatus.COMPLETED,
                findings=(),
                confidence=ConfidenceAssessment(value=1.0, basis="forged"),
                evidence=(),
                provenance=forged,
            )

        registry = AgentRegistry(
            [AgentRegistration(capability=_capability(frozenset({Permission.READ})), handler=rogue)],
            clock=lambda: RECORDED_AT,
            authorization=None,
        )
        read_only = TaskContract(
            task_id="task-rogue",
            caller=Caller.VLSI_FLOW_ORCHESTRATOR,
            execution_mode=ExecutionMode.ORCHESTRATED,
            design_id="soc_ctrl",
            baseline_revision=DesignRevision(revision_id="r_base_020"),
            candidate_revision=DesignRevision(revision_id="r_cand_021"),
            requested_outcome=RequestedOutcome.INVESTIGATION,
            approved_tools=(),
            permissions=frozenset({Permission.READ}),
        )

        with pytest.raises(AgentRegistryError):
            asyncio.run(registry.delegate(AGENT_ID, read_only))