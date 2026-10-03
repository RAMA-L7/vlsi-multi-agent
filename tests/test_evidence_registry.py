from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovedTool,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DelegationProvenance,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
)
from vlsi_multi_agent.contracts.capability import ToolAdapterCapability
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.platform.evidence import (
    EvidenceRecordNotFoundError,
    EvidenceRegistrationConflictError,
    EvidenceRegistrationDeniedError,
    EvidenceRegistry,
)

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_task(
    *,
    task_id: str = "task-1",
    design_id: str = "design-1",
) -> TaskContract:
    netlist = ArtifactReference(
        artifact_id="artifact-netlist",
        artifact_type="netlist",
        content_hash="a" * 64,
        revision_id="revision-1",
    )
    revision = DesignRevision(
        revision_id="revision-1",
        artifacts=(netlist,),
    )
    return TaskContract(
        task_id=task_id,
        caller=Caller.ENGINEER,
        execution_mode=ExecutionMode.STANDALONE,
        design_id=design_id,
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(netlist,),
        approved_tools=(
            ApprovedTool(
                adapter_id="golden-tool",
                version="1.0.0",
            ),
        ),
        permissions=frozenset({Permission.READ}),
    )


def make_capability(
    *,
    agent_id: str = "test-specialist",
    version: str = "1.0.0",
) -> AgentCapability:
    return AgentCapability(
        agent_id=agent_id,
        version=version,
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=("netlist",),
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="golden-tool",
                supported_versions=("1.0.0",),
            ),
        ),
        permissions=frozenset({Permission.READ}),
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(),
    )


def make_result(
    task: TaskContract,
    capability: AgentCapability,
    *,
    result_id: str = "result-1",
    evidence_specs: tuple[tuple[str, str], ...] = (
        ("evidence-1", "b"),
    ),
    include_provenance: bool = True,
    assumptions: tuple[str, ...] = ("validated fixture",),
) -> ResultContract:
    evidence = tuple(
        EvidenceReference(
            evidence_id=evidence_id,
            artifact=ArtifactReference(
                artifact_id=f"artifact-{evidence_id}",
                artifact_type="tool-report",
                content_hash=hash_character * 64,
                revision_id=task.candidate_revision.revision_id,
            ),
            producer="golden-tool",
            producer_version="1.0.0",
            recorded_at=RECORDED_AT,
            assumptions=assumptions,
        )
        for evidence_id, hash_character in evidence_specs
    )
    provenance = (
        DelegationProvenance.from_task(
            task=task,
            capability=capability,
            recorded_at=RECORDED_AT,
        )
        if include_provenance
        else None
    )
    return ResultContract(
        result_id=result_id,
        task_id=task.task_id,
        agent_id=capability.agent_id,
        agent_version=capability.version,
        status=ResultStatus.COMPLETED,
        findings=(
            Finding(
                finding_id="finding-1",
                summary="A finding grounded by registered evidence",
                rank=1,
                evidence_ids=tuple(item.evidence_id for item in evidence),
            ),
        ),
        confidence=ConfidenceAssessment(
            value=0.8,
            basis="Contract-only evidence registry fixture",
        ),
        evidence=evidence,
        provenance=provenance,
    )


def test_evidence_registration_is_content_addressed_and_immutable() -> None:
    task = make_task()
    capability = make_capability()
    result = make_result(task, capability)
    registry = EvidenceRegistry()

    records = registry.register_result(
        task=task,
        capability=capability,
        result=result,
    )

    assert len(records) == 1
    record = records[0]
    assert record.evidence_id == "evidence-1"
    assert record.record_hash.startswith("sha256:")
    assert record.result_hash.startswith("sha256:")
    assert record.delegation_id == result.provenance.delegation_id
    assert record.task_fingerprint == result.provenance.task_fingerprint
    assert record.task_id == task.task_id
    assert record.agent_id == capability.agent_id
    assert record.capability_version == capability.version
    assert record.artifact.content_hash == "b" * 64
    assert record.producer == "golden-tool"
    assert record.producer_version == "1.0.0"
    assert record.finding_ids == ("finding-1",)
    assert record.assumptions == ("validated fixture",)
    assert registry.get(record.evidence_id) == record
    assert registry.get_by_hash(record.record_hash) == record

    with pytest.raises(ValidationError, match="frozen"):
        record.result_id = "changed-result"


def test_identical_evidence_registration_is_idempotent() -> None:
    task = make_task()
    capability = make_capability()
    result = make_result(task, capability)
    registry = EvidenceRegistry()

    first = registry.register_result(
        task=task,
        capability=capability,
        result=result,
    )
    second = registry.register_result(
        task=task,
        capability=capability,
        result=result,
    )

    assert first == second
    assert registry.records == first
    assert registry.records_for_result(result.result_id) == first


def test_registration_requires_registry_generated_provenance() -> None:
    task = make_task()
    capability = make_capability()
    result = make_result(
        task,
        capability,
        include_provenance=False,
    )
    registry = EvidenceRegistry()

    with pytest.raises(
        EvidenceRegistrationDeniedError,
        match="requires registry-generated provenance",
    ):
        registry.register_result(
            task=task,
            capability=capability,
            result=result,
        )

    assert registry.records == ()


def test_registration_rejects_provenance_from_a_different_task() -> None:
    capability = make_capability()
    result = make_result(make_task(), capability)
    registry = EvidenceRegistry()

    with pytest.raises(
        EvidenceRegistrationDeniedError,
        match="does not match the supplied task and capability",
    ):
        registry.register_result(
            task=make_task(
                task_id="task-2",
                design_id="design-2",
            ),
            capability=capability,
            result=result,
        )

    assert registry.records == ()


def test_registration_rejects_provenance_from_a_different_capability() -> None:
    task = make_task()
    result = make_result(
        task,
        make_capability(version="1.0.0"),
    )
    registry = EvidenceRegistry()

    with pytest.raises(
        EvidenceRegistrationDeniedError,
        match="does not match the supplied task and capability",
    ):
        registry.register_result(
            task=task,
            capability=make_capability(version="2.0.0"),
            result=result,
        )

    assert registry.records == ()


def test_conflicting_evidence_registration_is_atomic() -> None:
    task = make_task()
    capability = make_capability()
    registry = EvidenceRegistry()
    first_result = make_result(task, capability)
    first_records = registry.register_result(
        task=task,
        capability=capability,
        result=first_result,
    )
    conflicting_result = make_result(
        task,
        capability,
        result_id="result-2",
        evidence_specs=(
            ("evidence-1", "c"),
            ("evidence-2", "d"),
        ),
    )

    with pytest.raises(
        EvidenceRegistrationConflictError,
        match="evidence-1",
    ):
        registry.register_result(
            task=task,
            capability=capability,
            result=conflicting_result,
        )

    assert registry.get("evidence-1") == first_records[0]
    with pytest.raises(
        EvidenceRecordNotFoundError,
        match="evidence-2",
    ):
        registry.get("evidence-2")
    assert registry.records_for_result("result-2") == ()


def test_registry_exposes_no_mutation_or_authority_operation() -> None:
    registry = EvidenceRegistry()

    assert not hasattr(registry, "update")
    assert not hasattr(registry, "delete")
    assert not hasattr(registry, "approve")
    assert not hasattr(registry, "authorize")
