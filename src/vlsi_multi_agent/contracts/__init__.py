"""Shared, transport-neutral VLSI agent contracts."""

from .capability import (
    AgentCapability,
    CapabilityMatch,
    CostProfile,
    SafetyPolicy,
    ToolAdapterCapability,
)
from .common import (
    ApprovedTool,
    ArtifactReference,
    ContractModel,
    DesignRevision,
    ResourceBudget,
    SchedulingMetadata,
)
from .enums import ResultStatus
from .provenance import DelegationProvenance, compute_task_fingerprint
from .result import (
    ApprovalRequirement,
    ConfidenceAssessment,
    DownstreamImpact,
    EvidenceReference,
    Finding,
    RecommendedAction,
    RequiredRerun,
    ResultContract,
    UnresolvedRisk,
)
from .evidence import RegisteredEvidence
from .task import TaskContract
from .authorization import (
    ApprovalDecision,
    ApprovalDecisionStatus,
    ApprovalGrant,
    ApprovalRequest,
    ApprovalSubject,
    AuthorizationUse,
)

__all__ = [
    "AgentCapability",
    "ApprovalDecision",
    "ApprovalDecisionStatus",
    "ApprovalGrant",
    "ApprovalRequirement",
    "ApprovalRequest",
    "ApprovalSubject",
    "ApprovedTool",
    "ArtifactReference",
    "CapabilityMatch",
    "ConfidenceAssessment",
    "ContractModel",
    "CostProfile",
    "DelegationProvenance",
    "DesignRevision",
    "DownstreamImpact",
    "EvidenceReference",
    "Finding",
    "RecommendedAction",
    "RegisteredEvidence",
    "RequiredRerun",
    "ResourceBudget",
    "ResultContract",
    "ResultStatus",
    "SafetyPolicy",
    "SchedulingMetadata",
    "TaskContract",
    "ToolAdapterCapability",
    "AuthorizationUse",
    "compute_task_fingerprint",
    "UnresolvedRisk",
]
