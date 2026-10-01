"""Human approval and authorization boundary."""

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
    "DuplicateApprovalRequestError",
]
