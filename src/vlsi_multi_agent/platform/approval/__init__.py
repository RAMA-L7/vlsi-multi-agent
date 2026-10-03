"""Human approval and authorization boundary."""

from .authorization import (
    ApprovalServiceAuthorizer,
    request_approval_for_subject,
)
from .service import (
    ApprovalAuthorizationDeniedError,
    ApprovalAuthorizationError,
    ApprovalDecisionNotFoundError,
    ApprovalGrantConsumedError,
    ApprovalGrantNotFoundError,
    ApprovalRequestNotFoundError,
    ApprovalService,
    DuplicateApprovalRequestError,
)

__all__ = [
    "ApprovalAuthorizationDeniedError",
    "ApprovalAuthorizationError",
    "ApprovalDecisionNotFoundError",
    "ApprovalGrantConsumedError",
    "ApprovalGrantNotFoundError",
    "ApprovalRequestNotFoundError",
    "ApprovalService",
    "ApprovalServiceAuthorizer",
    "DuplicateApprovalRequestError",
    "request_approval_for_subject",
]
