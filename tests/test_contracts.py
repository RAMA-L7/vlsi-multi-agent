from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from vlsi_multi_agent.contracts import (
    ApprovalRequirement,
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
    revision = DesignRevision(artifacts=(make_artifact(),))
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
