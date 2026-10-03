from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from vlsi_multi_agent.contracts import (
    ApprovalRequirement,
    ApprovalSubject,
    ArtifactReference,
    ConfidenceAssessment,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResultContract,
    ResultStatus,
    TaskContract,
)
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)


def make_artifact(
    artifact_id: str = "artifact-1",
    artifact_type: str = "netlist",
    hash_character: str = "a",
) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=artifact_id,
        artifact_type=artifact_type,
        content_hash=hash_character * 64,
        revision_id="revision-1",
    )


def make_task(
    caller: Caller = Caller.ENGINEER,
    execution_mode: ExecutionMode = ExecutionMode.STANDALONE,
) -> TaskContract:
    revision = DesignRevision(
        revision_id="revision-1",
        artifacts=(make_artifact(),),
    )
    return TaskContract(
        task_id="task-1",
        caller=caller,
        execution_mode=execution_mode,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=revision.artifacts,
        permissions=frozenset({Permission.READ}),
    )


def test_valid_task_uses_common_contract() -> None:
    task = make_task()

    assert task.task_id == "task-1"
    assert task.execution_mode is ExecutionMode.STANDALONE


def test_task_rejects_invalid_content_hash() -> None:
    with pytest.raises(ValidationError):
        ArtifactReference(
            artifact_id="artifact-1",
            artifact_type="netlist",
            content_hash="not-a-hash",
            revision_id="revision-1",
        )


def test_bare_artifact_hashes_remain_complete_and_distinct() -> None:
    first = make_artifact(
        artifact_id="artifact-first",
        hash_character="a",
    )
    second = make_artifact(
        artifact_id="artifact-second",
        hash_character="b",
    )

    assert first.content_hash == "a" * 64
    assert second.content_hash == "b" * 64
    assert len(first.content_hash) == 64
    assert len(second.content_hash) == 64
    assert first.content_hash != second.content_hash


def test_prefixed_artifact_hash_is_normalized_without_discarding_digest() -> None:
    artifact = ArtifactReference(
        artifact_id="artifact-prefixed",
        artifact_type="netlist",
        content_hash=f"sha256:{'A' * 64}",
        revision_id="revision-1",
    )

    assert artifact.content_hash == f"sha256:{'a' * 64}"
    assert len(artifact.content_hash) == len(f"sha256:{'a' * 64}")


def test_bare_proposal_hashes_remain_complete_and_distinct() -> None:
    first = ApprovalSubject(
        task_id="task-1",
        agent_id="test-agent",
        permission=Permission.READ,
        action="Review proposal",
        proposal_hash="A" * 64,
    )
    second = ApprovalSubject(
        task_id="task-1",
        agent_id="test-agent",
        permission=Permission.READ,
        action="Review proposal",
        proposal_hash="B" * 64,
    )

    assert first.proposal_hash == "a" * 64
    assert second.proposal_hash == "b" * 64
    assert len(first.proposal_hash) == 64
    assert len(second.proposal_hash) == 64
    assert first.proposal_hash != second.proposal_hash
    assert first != second


def test_prefixed_proposal_hash_is_normalized_without_discarding_digest() -> None:
    subject = ApprovalSubject(
        task_id="task-1",
        agent_id="test-agent",
        permission=Permission.READ,
        action="Review proposal",
        proposal_hash=f"sha256:{'A' * 64}",
    )

    assert subject.proposal_hash == f"sha256:{'a' * 64}"


def test_orchestrated_authority_pair_is_enforced() -> None:
    with pytest.raises(ValidationError, match="orchestrated tasks"):
        make_task(
            caller=Caller.ENGINEER,
            execution_mode=ExecutionMode.ORCHESTRATED,
        )

    with pytest.raises(ValidationError, match="orchestrator calls"):
        make_task(
            caller=Caller.VLSI_FLOW_ORCHESTRATOR,
            execution_mode=ExecutionMode.STANDALONE,
        )

    orchestrated_task = make_task(
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
    )
    assert orchestrated_task.execution_mode is ExecutionMode.ORCHESTRATED


def test_finding_must_reference_result_evidence() -> None:
    evidence = EvidenceReference(
        evidence_id="evidence-1",
        artifact=make_artifact(),
        producer="test-producer",
        producer_version="1.0.0",
        recorded_at=datetime.now(timezone.utc),
    )
    result = ResultContract(
        result_id="result-1",
        task_id="task-1",
        agent_id="test-agent",
        agent_version="1.0.0",
        status=ResultStatus.COMPLETED,
        findings=(
            Finding(
                finding_id="finding-1",
                summary="A test finding",
                rank=1,
                evidence_ids=("evidence-1",),
            ),
        ),
        confidence=ConfidenceAssessment(
            value=0.8,
            basis="Validated fixture",
        ),
        evidence=(evidence,),
    )

    assert result.findings[0].evidence_ids == ("evidence-1",)


def test_needs_approval_result_requires_approval_record() -> None:
    with pytest.raises(ValidationError, match="required approvals"):
        ResultContract(
            result_id="result-1",
            task_id="task-1",
            agent_id="test-agent",
            agent_version="1.0.0",
            status=ResultStatus.NEEDS_APPROVAL,
            findings=(),
            confidence=ConfidenceAssessment(value=0.5, basis="Fixture"),
            evidence=(),
        )

    approval = ApprovalRequirement(
        approval_id="approval-1",
        owner="design-owner",
        action="Approve bounded rerun",
        reason="Evidence is incomplete",
    )
    result = ResultContract(
        result_id="result-2",
        task_id="task-1",
        agent_id="test-agent",
        agent_version="1.0.0",
        status=ResultStatus.NEEDS_APPROVAL,
        findings=(),
        confidence=ConfidenceAssessment(value=0.5, basis="Fixture"),
        evidence=(),
        required_approvals=(approval,),
    )
    assert result.required_approvals == (approval,)
