from __future__ import annotations

from enum import Enum

from pydantic import AwareDatetime, field_validator, model_validator

from .common import (
    ContractModel,
    ContentHash,
    Identifier,
    NonEmptyText,
)
from .enums import Permission
from .result import ApprovalRequirement


class ApprovalDecisionStatus(str, Enum):
    APPROVED = "approved"
    REJECTED = "rejected"
    REVOKED = "revoked"


def _normalise_action(value: str) -> str:
    normalised = " ".join(value.split())
    if not normalised:
        raise ValueError("approval action must contain non-whitespace text")
    return normalised


class ApprovalSubject(ContractModel):
    """Exact task, authority, action, and proposal covered by an approval."""

    task_id: Identifier
    agent_id: Identifier
    permission: Permission
    action: NonEmptyText
    proposal_hash: ContentHash

    @field_validator("action")
    @classmethod
    def normalise_action(cls, value: str) -> str:
        return _normalise_action(value)

    @field_validator("proposal_hash")
    @classmethod
    def normalise_proposal_hash(cls, value: str) -> str:
        prefix, separator, digest = value.partition(":")
        if separator:
            return f"{prefix.lower()}:{digest.lower()}"
        return digest.lower()


class ApprovalRequest(ContractModel):
    """Immutable human-review request bound to one exact proposal."""

    request_id: Identifier
    requirement: ApprovalRequirement
    subject: ApprovalSubject
    requested_at: AwareDatetime

    @model_validator(mode="after")
    def action_must_match_requirement(self) -> "ApprovalRequest":
        if self.subject.action != _normalise_action(self.requirement.action):
            raise ValueError(
                "approval subject action must match the approval requirement"
            )
        if (
            self.requirement.expires_at is not None
            and self.requirement.expires_at <= self.requested_at
        ):
            raise ValueError("approval requirement must expire after it is requested")
        return self


class ApprovalDecision(ContractModel):
    """Append-only decision recorded by an authorised human decision maker."""

    decision_id: Identifier
    request_id: Identifier
    decided_by: Identifier
    decision: ApprovalDecisionStatus
    decided_at: AwareDatetime
    rationale: NonEmptyText
    expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def expiry_must_follow_decision(self) -> "ApprovalDecision":
        if self.expires_at is not None and self.expires_at <= self.decided_at:
            raise ValueError("approval decision expiry must follow its decision")
        return self


class ApprovalGrant(ContractModel):
    """Bounded, single-use authority derived from an active approval."""

    grant_id: Identifier
    request_id: Identifier
    decision_id: Identifier
    approval_id: Identifier
    subject: ApprovalSubject
    issued_at: AwareDatetime
    expires_at: AwareDatetime


class AuthorizationUse(ContractModel):
    """Audit record created when an approval grant is consumed."""

    use_id: Identifier
    grant_id: Identifier
    subject: ApprovalSubject
    consumed_at: AwareDatetime
