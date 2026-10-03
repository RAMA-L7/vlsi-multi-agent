from __future__ import annotations

from collections.abc import Callable

from ...contracts.authorization import (
    ApprovalGrant,
    ApprovalRequest,
    ApprovalSubject,
    AuthorizationUse,
)
from ...contracts.provenance import compute_canonical_digest
from ...contracts.result import ApprovalRequirement
from .service import (
    ApprovalAuthorizationError,
    ApprovalService,
)


class ApprovalServiceAuthorizer:
    """Adapt :class:`ApprovalService` to the registry authorization boundary.

    The adapter is a read-and-consume view over an existing approval service. It
    never creates approval requests, human decisions, or grants, so injecting it
    cannot let the orchestrator self-authorize a protected mutation. Authorization
    still originates only from a human decision recorded through the service.
    """

    def __init__(
        self,
        service: ApprovalService,
        *,
        use_id_factory: Callable[[ApprovalGrant], str] | None = None,
    ) -> None:
        self._service = service
        self._use_id_factory = use_id_factory or self._default_use_id

    def __call__(self, subject: ApprovalSubject) -> AuthorizationUse | None:
        """Return an unconsumed authorization for ``subject``, else ``None``.

        A grant authorizes at most one execution. The first matching, consumable
        grant is claimed, so replaying the same authorization cannot authorize a
        second protected mutation.
        """

        for grant in self._matching_grants(subject):
            try:
                return self._service.consume(
                    grant_id=grant.grant_id,
                    subject=subject,
                    use_id=self._use_id_factory(grant),
                )
            except ApprovalAuthorizationError:
                continue
        return None

    def _matching_grants(self, subject: ApprovalSubject) -> tuple[ApprovalGrant, ...]:
        """Return grants for this exact subject, soonest-expiring first."""

        matches = [
            grant for grant in self._service.grants if grant.subject == subject
        ]
        return tuple(
            sorted(
                matches,
                key=lambda grant: (grant.expires_at, grant.grant_id),
            ),
        )

    @staticmethod
    def _default_use_id(grant: ApprovalGrant) -> str:
        return f"use-{compute_canonical_digest({'grant_id': grant.grant_id})}"


def request_approval_for_subject(
    service: ApprovalService,
    *,
    request_id: str,
    subject: ApprovalSubject,
    requirement: ApprovalRequirement,
) -> ApprovalRequest:
    """Register a review request for an exact subject.

    Provided so a human control plane can raise a request for a subject derived
    by the registry, without the registry itself creating requests.
    """

    return service.create_request(
        request_id=request_id,
        requirement=requirement,
        subject=subject,
    )