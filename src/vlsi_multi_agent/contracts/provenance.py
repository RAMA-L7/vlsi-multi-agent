from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timezone
from enum import Enum
from typing import TYPE_CHECKING

from pydantic import (
    AwareDatetime,
    field_validator,
    model_validator,
)

from .common import (
    ApprovedTool,
    ArtifactReference,
    ContractModel,
    ContentHash,
    Identifier,
    ResourceBudget,
)
from .enums import Caller, ExecutionMode, Permission

if TYPE_CHECKING:
    from .capability import AgentCapability
    from .task import TaskContract


def _json_text(value: object) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    )


def _canonicalize(value: object) -> object:
    """Return a stable JSON-compatible representation of contract values."""

    if isinstance(value, Enum):
        return _canonicalize(value.value)
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("task timestamps must include a timezone")
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, Mapping):
        return {
            str(key): _canonicalize(item)
            for key, item in sorted(
                value.items(),
                key=lambda pair: str(pair[0]),
            )
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [_canonicalize(item) for item in value]
        return sorted(items, key=_json_text)
    return value


def compute_canonical_digest(payload: object) -> str:
    """Hash arbitrary contract data deterministically, independent of order.

    This is the single canonical hashing primitive for the system. Identical
    logical content always produces an identical digest, regardless of mapping
    insertion order or collection ordering.
    """

    return hashlib.sha256(
        _json_text(_canonicalize(payload)).encode("utf-8"),
    ).hexdigest()


def compute_task_fingerprint(task: TaskContract) -> str:
    """Hash a canonical task representation independently of collection order."""

    return f"sha256:{compute_canonical_digest(task.model_dump(mode='python'))}"


def _tool_identity(tool: ApprovedTool) -> tuple[str, str, str]:
    return (
        tool.adapter_id,
        tool.version,
        tool.configuration_hash or "",
    )


def _artifact_identity(artifact: ArtifactReference) -> str:
    return artifact.artifact_id


class DelegationProvenance(ContractModel):
    """Immutable audit record of an already-validated delegation.

    This contract grants no authority. It captures the exact task and capability
    snapshot accepted by the registry after capability validation. Registry and
    orchestrator code must never consult it to broaden task permissions,
    approve an action, or admit an unvalidated specialist result.
    """

    delegation_id: Identifier
    task_id: Identifier
    task_fingerprint: ContentHash
    agent_id: Identifier
    agent_version: Identifier
    execution_mode: ExecutionMode
    caller: Caller
    granted_permissions: tuple[Permission, ...]
    capability_permissions: tuple[Permission, ...]
    approved_tools: tuple[ApprovedTool, ...]
    input_artifacts: tuple[ArtifactReference, ...]
    baseline_revision_id: Identifier
    candidate_revision_id: Identifier
    resource_budget: ResourceBudget
    recorded_at: AwareDatetime

    @field_validator(
        "granted_permissions",
        "capability_permissions",
    )
    @classmethod
    def permissions_must_be_unique_and_sorted(
        cls,
        permissions: tuple[Permission, ...],
    ) -> tuple[Permission, ...]:
        if not permissions:
            raise ValueError("delegation permission snapshots cannot be empty")
        if len(permissions) != len(set(permissions)):
            raise ValueError("delegation permissions must be unique")
        return tuple(sorted(permissions, key=lambda permission: permission.value))

    @field_validator("approved_tools")
    @classmethod
    def approved_tools_must_be_unique_and_sorted(
        cls,
        approved_tools: tuple[ApprovedTool, ...],
    ) -> tuple[ApprovedTool, ...]:
        identities = [_tool_identity(tool) for tool in approved_tools]
        if len(identities) != len(set(identities)):
            raise ValueError("delegation approved tools must be unique")
        return tuple(sorted(approved_tools, key=_tool_identity))

    @field_validator("input_artifacts")
    @classmethod
    def input_artifacts_must_be_unique_and_sorted(
        cls,
        artifacts: tuple[ArtifactReference, ...],
    ) -> tuple[ArtifactReference, ...]:
        identities = [_artifact_identity(artifact) for artifact in artifacts]
        if len(identities) != len(set(identities)):
            raise ValueError("delegation input artifact IDs must be unique")
        return tuple(sorted(artifacts, key=_artifact_identity))

    @model_validator(mode="after")
    def validate_authority_snapshot(self) -> "DelegationProvenance":
        granted = set(self.granted_permissions)
        maximum = set(self.capability_permissions)
        if not granted <= maximum:
            raise ValueError(
                "delegation granted permissions exceed the recorded capability "
                "permissions"
            )

        orchestrated = self.execution_mode is ExecutionMode.ORCHESTRATED
        called_by_orchestrator = self.caller is Caller.VLSI_FLOW_ORCHESTRATOR
        if orchestrated != called_by_orchestrator:
            raise ValueError(
                "delegation provenance contains an invalid caller and execution "
                "mode authority pair"
            )

        return self

    @classmethod
    def from_task(
        cls,
        *,
        task: TaskContract,
        capability: AgentCapability,
        recorded_at: datetime | None = None,
    ) -> "DelegationProvenance":
        """Capture provenance after independently validating capability fit."""

        capability_match = capability.match(task)
        if not capability_match.eligible:
            errors = "; ".join(capability_match.eligibility_errors)
            raise ValueError(
                "cannot capture delegation provenance for an ineligible task: "
                f"{errors}"
            )

        fingerprint = compute_task_fingerprint(task)
        delegation_identity = {
            "task_id": task.task_id,
            "task_fingerprint": fingerprint,
            "agent_id": capability.agent_id,
            "agent_version": capability.version,
        }
        delegation_digest = compute_canonical_digest(delegation_identity)

        return cls(
            delegation_id=f"delegation-{delegation_digest}",
            task_id=task.task_id,
            task_fingerprint=fingerprint,
            agent_id=capability.agent_id,
            agent_version=capability.version,
            execution_mode=task.execution_mode,
            caller=task.caller,
            granted_permissions=tuple(task.permissions),
            capability_permissions=tuple(capability.permissions),
            approved_tools=task.approved_tools,
            input_artifacts=task.available_artifacts,
            baseline_revision_id=task.baseline_revision.revision_id,
            candidate_revision_id=task.candidate_revision.revision_id,
            resource_budget=task.resource_budget,
            recorded_at=recorded_at or datetime.now(timezone.utc),
        )
