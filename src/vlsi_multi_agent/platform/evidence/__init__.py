"""Content-addressed evidence registry boundary."""

from .service import (
    EvidenceRecordNotFoundError,
    EvidenceRegistrationConflictError,
    EvidenceRegistrationDeniedError,
    EvidenceRegistry,
    EvidenceRegistryError,
)

__all__ = [
    "EvidenceRecordNotFoundError",
    "EvidenceRegistrationConflictError",
    "EvidenceRegistrationDeniedError",
    "EvidenceRegistry",
    "EvidenceRegistryError",
]
