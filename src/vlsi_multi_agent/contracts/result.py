from __future__ import annotations

from typing import Annotated

from pydantic import AwareDatetime, Field, field_validator, model_validator

from .common import (
    ArtifactReference,
    ContentHash,
    ContractModel,
    Identifier,
    NonEmptyText,
)
from .enums import ResultStatus
from .provenance import DelegationProvenance

Probability = Annotated[float, Field(ge=0.0, le=1.0, strict=True)]


class EvidenceReference(ContractModel):
    evidence_id: Identifier
    artifact: ArtifactReference
    producer: Identifier
    producer_version: Identifier
    recorded_at: AwareDatetime
    assumptions: tuple[NonEmptyText, ...] = ()


class Finding(ContractModel):
    finding_id: Identifier
    summary: NonEmptyText
    rank: int = Field(ge=1)
    evidence_ids: tuple[Identifier, ...]

    @field_validator("evidence_ids")
    @classmethod
    def finding_evidence_must_exist_and_be_unique(
        cls,
        evidence_ids: tuple[Identifier, ...],
    ):
        if not evidence_ids:
            raise ValueError("every finding must reference evidence")
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("finding evidence IDs must be unique")
        return evidence_ids


class ConfidenceAssessment(ContractModel):
    value: Probability
    basis: NonEmptyText
    limitations: tuple[NonEmptyText, ...] = ()


class RecommendedAction(ContractModel):
    action_id: Identifier
    summary: NonEmptyText
    requires_approval: bool = False


class RequiredRerun(ContractModel):
    rerun_id: Identifier
    adapter_id: Identifier
    tool_version: Identifier
    configuration_hash: ContentHash | None = None
    expected_observations: tuple[NonEmptyText, ...]
    required_approval_id: Identifier | None = None

    @field_validator("expected_observations")
    @classmethod
    def rerun_needs_expected_observations(
        cls,
        observations: tuple[NonEmptyText, ...],
    ):
        if not observations:
            raise ValueError("a required rerun must define expected observations")
        return observations


class ApprovalRequirement(ContractModel):
    approval_id: Identifier
    owner: Identifier
    action: NonEmptyText
    reason: NonEmptyText
    expires_at: AwareDatetime | None = None


class DownstreamImpact(ContractModel):
    agent_id: Identifier
    reason: NonEmptyText


class UnresolvedRisk(ContractModel):
    risk_id: Identifier
    summary: NonEmptyText
    blocking: bool
    accepted: bool = False

    @model_validator(mode="after")
    def accepted_blocking_risk_requires_explanation(self) -> "UnresolvedRisk":
        if self.blocking and self.accepted:
            raise ValueError("a blocking risk cannot be marked as accepted")
        return self


class ResultContract(ContractModel):
    result_id: Identifier
    task_id: Identifier
    agent_id: Identifier
    agent_version: Identifier
    status: ResultStatus
    findings: tuple[Finding, ...]
    confidence: ConfidenceAssessment
    evidence: tuple[EvidenceReference, ...]
    provenance: DelegationProvenance | None = None
    stale_artifacts: tuple[ArtifactReference, ...] = ()
    recommended_actions: tuple[RecommendedAction, ...] = ()
    required_reruns: tuple[RequiredRerun, ...] = ()
    required_approvals: tuple[ApprovalRequirement, ...] = ()
    downstream_impacts: tuple[DownstreamImpact, ...] = ()
    unresolved_risks: tuple[UnresolvedRisk, ...] = ()

    @field_validator("findings")
    @classmethod
    def finding_ids_must_be_unique(
        cls,
        findings: tuple[Finding, ...],
    ):
        finding_ids = [finding.finding_id for finding in findings]
        if len(finding_ids) != len(set(finding_ids)):
            raise ValueError("finding IDs must be unique")
        return findings

    @field_validator("evidence")
    @classmethod
    def evidence_ids_must_be_unique(
        cls,
        evidence: tuple[EvidenceReference, ...],
    ):
        evidence_ids = [item.evidence_id for item in evidence]
        if len(evidence_ids) != len(set(evidence_ids)):
            raise ValueError("evidence IDs must be unique")
        return evidence

    @field_validator("required_reruns")
    @classmethod
    def rerun_ids_must_be_unique(
        cls,
        reruns: tuple[RequiredRerun, ...],
    ):
        rerun_ids = [rerun.rerun_id for rerun in reruns]
        if len(rerun_ids) != len(set(rerun_ids)):
            raise ValueError("rerun IDs must be unique")
        return reruns

    @field_validator("required_approvals")
    @classmethod
    def approval_ids_must_be_unique(
        cls,
        approvals: tuple[ApprovalRequirement, ...],
    ):
        approval_ids = [approval.approval_id for approval in approvals]
        if len(approval_ids) != len(set(approval_ids)):
            raise ValueError("approval IDs must be unique")
        return approvals

    @model_validator(mode="after")
    def validate_result_references(self) -> "ResultContract":
        known_evidence_ids = {item.evidence_id for item in self.evidence}
        for finding in self.findings:
            missing_evidence = set(finding.evidence_ids) - known_evidence_ids
            if missing_evidence:
                missing = ", ".join(sorted(missing_evidence))
                raise ValueError(f"finding references unknown evidence: {missing}")

        if self.status is ResultStatus.NEEDS_APPROVAL and not self.required_approvals:
            raise ValueError(
                "a needs_approval result must identify the required approvals"
            )

        known_approval_ids = {
            approval.approval_id for approval in self.required_approvals
        }
        for rerun in self.required_reruns:
            if (
                rerun.required_approval_id is not None
                and rerun.required_approval_id not in known_approval_ids
            ):
                raise ValueError(
                    f"rerun {rerun.rerun_id} references an unknown approval"
                )

        if self.provenance is not None:
            if self.provenance.task_id != self.task_id:
                raise ValueError(
                    "result provenance has a mismatched task ID",
                )
            if self.provenance.agent_id != self.agent_id:
                raise ValueError(
                    "result provenance has a mismatched agent ID",
                )
            if self.provenance.agent_version != self.agent_version:
                raise ValueError(
                    "result provenance has a mismatched capability version",
                )

        return self
