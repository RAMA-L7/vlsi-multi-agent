from datetime import datetime, timedelta, timezone

import pytest

from vlsi_multi_agent.contracts import (
    ApprovalDecision,
    ApprovalDecisionStatus,
    ApprovalRequirement,
    ApprovalSubject,
)
from vlsi_multi_agent.contracts.enums import Permission
from vlsi_multi_agent.platform.approval import (
    ApprovalAuthorizationDeniedError,
    ApprovalAuthorizationError,
    ApprovalDecisionNotFoundError,
    ApprovalGrantConsumedError,
    ApprovalService,
    DuplicateApprovalRequestError,
)

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_requirement(
    *,
    expires_at: datetime | None = NOW + timedelta(hours=4),
) -> ApprovalRequirement:
    return ApprovalRequirement(
        approval_id="approval-1",
        owner="design-owner",
        action="Run  approved  bounded action",
        reason="Consequential action requires human review",
        expires_at=expires_at,
    )


def make_subject(*, proposal_character: str = "a") -> ApprovalSubject:
    return ApprovalSubject(
        task_id="task-1",
        agent_id="test-specialist",
        permission=Permission.SUBMIT_JOB,
        action="Run approved bounded action",
        proposal_hash=proposal_character * 64,
    )


def make_decision(
    request_id: str = "request-1",
    *,
    status: ApprovalDecisionStatus = ApprovalDecisionStatus.APPROVED,
    decided_at: datetime = NOW,
) -> ApprovalDecision:
    return ApprovalDecision(
        decision_id=f"decision-{decided_at.timestamp()}-{status.value}",
        request_id=request_id,
        decided_by="human-approver",
        decision=status,
        decided_at=decided_at,
        rationale="Reviewed the exact proposal and authority scope",
    )


def make_service() -> ApprovalService:
    return ApprovalService(
        default_grant_ttl=timedelta(hours=1),
        clock=lambda: NOW,
    )


def prepare_approved_request(
    service: ApprovalService,
) -> None:
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(),
        subject=make_subject(),
        now=NOW,
    )
    service.record_decision(make_decision())


def test_approval_grant_is_bounded_and_single_use() -> None:
    service = make_service()
    subject = make_subject()
    prepare_approved_request(service)

    grant = service.authorize(
        request_id="request-1",
        subject=subject,
        now=NOW,
    )
    use = service.consume(
        grant_id=grant.grant_id,
        subject=subject,
        use_id="use-1",
        now=NOW,
    )

    assert grant.expires_at == NOW + timedelta(hours=1)
    assert grant.subject == subject
    assert use.grant_id == grant.grant_id
    assert service.uses == (use,)

    with pytest.raises(ApprovalGrantConsumedError, match="already consumed"):
        service.consume(
            grant_id=grant.grant_id,
            subject=subject,
            use_id="use-2",
            now=NOW,
        )


@pytest.mark.parametrize(
    ("requirement_expires_at", "decision_expires_at", "expected"),
    (
        pytest.param(
            None,
            None,
            NOW + timedelta(hours=1),
            id="no-upstream-deadline-falls-back-to-ttl",
        ),
        pytest.param(
            NOW + timedelta(minutes=30),
            None,
            NOW + timedelta(minutes=30),
            id="requirement-deadline-binds",
        ),
        pytest.param(
            None,
            NOW + timedelta(minutes=20),
            NOW + timedelta(minutes=20),
            id="decision-deadline-binds",
        ),
        pytest.param(
            NOW + timedelta(minutes=30),
            NOW + timedelta(minutes=20),
            NOW + timedelta(minutes=20),
            id="earliest-deadline-wins",
        ),
        pytest.param(
            NOW + timedelta(days=7),
            NOW + timedelta(days=8),
            NOW + timedelta(hours=1),
            id="deadlines-beyond-ttl-do-not-extend-it",
        ),
    ),
)
def test_grant_expiry_is_bounded_when_no_upstream_deadline_exists(
    requirement_expires_at: datetime | None,
    decision_expires_at: datetime | None,
    expected: datetime,
) -> None:
    """A grant must never outlive the earliest applicable deadline.

    With neither the requirement nor the decision carrying an expiry, the
    earliest deadline is the default TTL alone. Selecting from a collection
    rather than unpacking it keeps that case working.
    """

    service = make_service()
    subject = make_subject()
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(expires_at=requirement_expires_at),
        subject=subject,
        now=NOW,
    )
    service.record_decision(
        make_decision().model_copy(
            update={"expires_at": decision_expires_at},
        ),
    )

    grant = service.authorize(
        request_id="request-1",
        subject=subject,
        now=NOW,
    )

    assert grant.expires_at == expected
    assert grant.expires_at <= NOW + timedelta(hours=1)


def test_authorization_requires_a_human_decision() -> None:
    service = make_service()
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(),
        subject=make_subject(),
        now=NOW,
    )

    with pytest.raises(ApprovalDecisionNotFoundError, match="no decision"):
        service.authorize(
            request_id="request-1",
            subject=make_subject(),
            now=NOW,
        )


def test_authorization_rejects_a_different_proposal() -> None:
    service = make_service()
    approved_subject = make_subject()
    different_subject = make_subject(proposal_character="b")

    assert approved_subject.proposal_hash == "a" * 64
    assert different_subject.proposal_hash == "b" * 64
    assert approved_subject != different_subject

    prepare_approved_request(service)

    with pytest.raises(
        ApprovalAuthorizationDeniedError,
        match="does not authorise",
    ):
        service.authorize(
            request_id="request-1",
            subject=different_subject,
            now=NOW,
        )


@pytest.mark.parametrize(
    "status",
    [
        ApprovalDecisionStatus.REJECTED,
        ApprovalDecisionStatus.REVOKED,
    ],
)
def test_non_approved_decision_cannot_authorize(
    status: ApprovalDecisionStatus,
) -> None:
    service = make_service()
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(),
        subject=make_subject(),
        now=NOW,
    )
    service.record_decision(
        make_decision(status=status),
    )

    with pytest.raises(
        ApprovalAuthorizationDeniedError,
        match="latest approval decision",
    ):
        service.authorize(
            request_id="request-1",
            subject=make_subject(),
            now=NOW,
        )


def test_revocation_supersedes_an_existing_grant() -> None:
    service = make_service()
    subject = make_subject()
    prepare_approved_request(service)
    grant = service.authorize(
        request_id="request-1",
        subject=subject,
        now=NOW,
    )
    service.record_decision(
        make_decision(
            status=ApprovalDecisionStatus.REVOKED,
            decided_at=NOW + timedelta(seconds=1),
        ),
    )

    with pytest.raises(
        ApprovalAuthorizationDeniedError,
        match="no longer active",
    ):
        service.consume(
            grant_id=grant.grant_id,
            subject=subject,
            use_id="use-1",
            now=NOW,
        )


def test_expired_requirement_cannot_authorize() -> None:
    service = make_service()
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(
            expires_at=NOW + timedelta(minutes=30),
        ),
        subject=make_subject(),
        now=NOW,
    )
    service.record_decision(
        make_decision(
            decided_at=NOW + timedelta(minutes=1),
        ),
    )

    with pytest.raises(ApprovalAuthorizationDeniedError, match="expired"):
        service.authorize(
            request_id="request-1",
            subject=make_subject(),
            now=NOW + timedelta(hours=1),
        )


def test_decision_history_is_append_only_and_chronological() -> None:
    service = make_service()
    service.create_request(
        request_id="request-1",
        requirement=make_requirement(),
        subject=make_subject(),
        now=NOW,
    )
    service.record_decision(
        make_decision(decided_at=NOW + timedelta(minutes=1)),
    )

    with pytest.raises(
        ApprovalAuthorizationError,
        match="chronological",
    ):
        service.record_decision(
            make_decision(
                status=ApprovalDecisionStatus.REVOKED,
                decided_at=NOW,
            ),
        )
