from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from threading import RLock
from uuid import uuid4

from ...contracts.authorization import (
    ApprovalDecision,
    ApprovalDecisionStatus,
    ApprovalGrant,
    ApprovalRequest,
    ApprovalSubject,
    AuthorizationUse,
)
from ...contracts.result import ApprovalRequirement

Clock = Callable[[], datetime]


class ApprovalAuthorizationError(ValueError):
    """Base error for approval and authorization failures."""


class ApprovalRequestNotFoundError(ApprovalAuthorizationError):
    """Raised when an approval request does not exist."""


class DuplicateApprovalRequestError(ApprovalAuthorizationError):
    """Raised when an approval requirement is requested more than once."""


class ApprovalDecisionNotFoundError(ApprovalAuthorizationError):
    """Raised when an approval request has no human decision."""


class ApprovalAuthorizationDeniedError(ApprovalAuthorizationError):
    """Raised when an active approval cannot authorise the proposed action."""


class ApprovalGrantNotFoundError(ApprovalAuthorizationError):
    """Raised when an authorization grant does not exist."""


class ApprovalGrantConsumedError(ApprovalAuthorizationError):
    """Raised when a single-use authorization grant is replayed."""


class ApprovalService:
    """Create auditable approval requests and issue bounded single-use grants.

    The service never creates human decisions. Decisions must be supplied from a
    trusted human-control-plane integration, keeping authorization outside the
    orchestrator and model context.
    """

    def __init__(
        self,
        *,
        default_grant_ttl: timedelta = timedelta(hours=24),
        clock: Clock | None = None,
    ) -> None:
        if default_grant_ttl <= timedelta(0):
            raise ValueError("default_grant_ttl must be positive")
        self._default_grant_ttl = default_grant_ttl
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = RLock()
        self._requests_by_id: dict[str, ApprovalRequest] = {}
        self._request_ids_by_approval: dict[str, str] = {}
        self._decisions_by_id: dict[str, ApprovalDecision] = {}
        self._decisions_by_request: dict[str, list[ApprovalDecision]] = {}
        self._grants_by_id: dict[str, ApprovalGrant] = {}
        self._consumed_grant_ids: set[str] = set()
        self._uses_by_id: dict[str, AuthorizationUse] = {}

    @property
    def requests(self) -> tuple[ApprovalRequest, ...]:
        with self._lock:
            return tuple(
                self._requests_by_id[request_id]
                for request_id in sorted(self._requests_by_id)
            )

    @property
    def decisions(self) -> tuple[ApprovalDecision, ...]:
        with self._lock:
            return tuple(
                sorted(
                    self._decisions_by_id.values(),
                    key=lambda decision: (decision.decided_at, decision.decision_id),
                )
            )

    @property
    def grants(self) -> tuple[ApprovalGrant, ...]:
        with self._lock:
            return tuple(
                self._grants_by_id[grant_id]
                for grant_id in sorted(self._grants_by_id)
            )

    @property
    def uses(self) -> tuple[AuthorizationUse, ...]:
        with self._lock:
            return tuple(
                self._uses_by_id[use_id]
                for use_id in sorted(self._uses_by_id)
            )

    def create_request(
        self,
        *,
        request_id: str,
        requirement: ApprovalRequirement,
        subject: ApprovalSubject,
        now: datetime | None = None,
    ) -> ApprovalRequest:
        """Register one immutable, content-bound human-review request."""

        with self._lock:
            current_time = self._resolve_time(now)
            if request_id in self._requests_by_id:
                raise DuplicateApprovalRequestError(
                    f"approval request already exists: {request_id}"
                )
            if requirement.approval_id in self._request_ids_by_approval:
                raise DuplicateApprovalRequestError(
                    "approval requirement already has a request: "
                    f"{requirement.approval_id}"
                )
            self._ensure_active(requirement.expires_at, current_time)

            request = ApprovalRequest(
                request_id=request_id,
                requirement=requirement,
                subject=subject,
                requested_at=current_time,
            )
            self._requests_by_id[request_id] = request
            self._request_ids_by_approval[requirement.approval_id] = request_id
            return request

    def record_decision(self, decision: ApprovalDecision) -> ApprovalDecision:
        """Append a trusted human decision to an active request."""

        with self._lock:
            if decision.decision_id in self._decisions_by_id:
                raise DuplicateApprovalRequestError(
                    f"approval decision already exists: {decision.decision_id}"
                )
            request = self._get_request(decision.request_id)
            decision_time = self._as_utc(decision.decided_at)
            self._ensure_active(request.requirement.expires_at, decision_time)

            previous = self._latest_decision(decision.request_id)
            if previous is not None and decision_time <= self._as_utc(
                previous.decided_at,
            ):
                raise ApprovalAuthorizationError(
                    "approval decisions must be appended in chronological order"
                )

            self._decisions_by_id[decision.decision_id] = decision
            self._decisions_by_request.setdefault(
                decision.request_id,
                [],
            ).append(decision)
            return decision

    def authorize(
        self,
        *,
        request_id: str,
        subject: ApprovalSubject,
        now: datetime | None = None,
    ) -> ApprovalGrant:
        """Issue a bounded grant for the exact approved subject."""

        with self._lock:
            current_time = self._resolve_time(now)
            request = self._get_request(request_id)
            self._require_subject(request.subject, subject)
            self._ensure_active(request.requirement.expires_at, current_time)

            decision = self._latest_decision(request_id)
            if decision is None:
                raise ApprovalDecisionNotFoundError(
                    f"approval request has no decision: {request_id}"
                )
            if decision.decision is not ApprovalDecisionStatus.APPROVED:
                raise ApprovalAuthorizationDeniedError(
                    "the latest approval decision is not approved: "
                    f"{decision.decision.value}"
                )
            self._ensure_active(decision.expires_at, current_time)

            # With no upstream expiry, the grant falls back to the default TTL.
            # Unpacking an empty deadline set would collapse to a single-datetime
            # min(), which raises TypeError.
            deadlines = [
                current_time + self._default_grant_ttl,
                *(
                    deadline
                    for deadline in (
                        request.requirement.expires_at,
                        decision.expires_at,
                    )
                    if deadline is not None
                ),
            ]
            expires_at = min(deadlines)
            grant = ApprovalGrant(
                grant_id=f"grant-{uuid4()}",
                request_id=request.request_id,
                decision_id=decision.decision_id,
                approval_id=request.requirement.approval_id,
                subject=subject,
                issued_at=current_time,
                expires_at=expires_at,
            )
            self._grants_by_id[grant.grant_id] = grant
            return grant

    def consume(
        self,
        *,
        grant_id: str,
        subject: ApprovalSubject,
        use_id: str,
        now: datetime | None = None,
    ) -> AuthorizationUse:
        """Atomically consume a grant and record the authorised operation."""

        with self._lock:
            current_time = self._resolve_time(now)
            try:
                grant = self._grants_by_id[grant_id]
            except KeyError as error:
                raise ApprovalGrantNotFoundError(
                    f"authorization grant does not exist: {grant_id}"
                ) from error

            self._require_subject(grant.subject, subject)
            self._ensure_active(grant.expires_at, current_time)
            if grant_id in self._consumed_grant_ids:
                raise ApprovalGrantConsumedError(
                    f"authorization grant was already consumed: {grant_id}"
                )
            if use_id in self._uses_by_id:
                raise DuplicateApprovalRequestError(
                    f"authorization use already exists: {use_id}"
                )

            latest_decision = self._latest_decision(grant.request_id)
            if (
                latest_decision is None
                or latest_decision.decision is not ApprovalDecisionStatus.APPROVED
                or latest_decision.decision_id != grant.decision_id
            ):
                raise ApprovalAuthorizationDeniedError(
                    "the approval supporting this grant is no longer active"
                )

            use = AuthorizationUse(
                use_id=use_id,
                grant_id=grant_id,
                subject=subject,
                consumed_at=current_time,
            )
            self._consumed_grant_ids.add(grant_id)
            self._uses_by_id[use_id] = use
            return use

    def _get_request(self, request_id: str) -> ApprovalRequest:
        try:
            return self._requests_by_id[request_id]
        except KeyError as error:
            raise ApprovalRequestNotFoundError(
                f"approval request does not exist: {request_id}"
            ) from error

    def _latest_decision(self, request_id: str) -> ApprovalDecision | None:
        decisions = self._decisions_by_request.get(request_id, ())
        if not decisions:
            return None
        return max(
            decisions,
            key=lambda decision: (decision.decided_at, decision.decision_id),
        )

    @staticmethod
    def _require_subject(
        approved_subject: ApprovalSubject,
        requested_subject: ApprovalSubject,
    ) -> None:
        if requested_subject != approved_subject:
            raise ApprovalAuthorizationDeniedError(
                "approval does not authorise the requested task, agent, permission, "
                "action, or proposal"
            )

    @staticmethod
    def _ensure_active(
        expires_at: datetime | None,
        current_time: datetime,
    ) -> None:
        if expires_at is not None and current_time >= ApprovalService._as_utc(
            expires_at,
        ):
            raise ApprovalAuthorizationDeniedError("approval authority has expired")

    def _resolve_time(self, value: datetime | None) -> datetime:
        return self._as_utc(value if value is not None else self._clock())

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("approval timestamps must include a timezone")
        return value.astimezone(timezone.utc)
