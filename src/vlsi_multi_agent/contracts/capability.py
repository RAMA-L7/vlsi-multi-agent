from __future__ import annotations

from pydantic import Field, field_validator, model_validator

from .common import ContractModel, Identifier, NonEmptyText
from .enums import Permission, RequestedOutcome


class ToolAdapterCapability(ContractModel):
    adapter_id: Identifier
    supported_versions: tuple[Identifier, ...]

    @field_validator("supported_versions")
    @classmethod
    def versions_must_be_unique(
        cls,
        versions: tuple[Identifier, ...],
    ):
        if not versions:
            raise ValueError("an adapter must support at least one version")
        if len(versions) != len(set(versions)):
            raise ValueError("adapter versions must be unique")
        return versions


class CostProfile(ContractModel):
    expected_runtime_seconds: int = Field(default=0, ge=0)
    expected_compute_units: int = Field(default=0, ge=0)
    expected_licence_units: int = Field(default=0, ge=0)
    expected_storage_gb: int = Field(default=0, ge=0)


class SafetyPolicy(ContractModel):
    approval_required_actions: tuple[NonEmptyText, ...] = ()
    abstention_conditions: tuple[NonEmptyText, ...] = ()
    forbidden_actions: tuple[NonEmptyText, ...] = ()


class AgentCapability(ContractModel):
    agent_id: Identifier
    version: Identifier
    supported_tasks: frozenset[RequestedOutcome]
    required_artifacts: tuple[Identifier, ...] = ()
    skills: tuple[Identifier, ...] = ()
    tool_adapters: tuple[ToolAdapterCapability, ...] = ()
    permissions: frozenset[Permission]
    cost_profile: CostProfile
    safety_and_abstention: SafetyPolicy

    @field_validator("required_artifacts")
    @classmethod
    def required_artifacts_must_be_unique(
        cls,
        artifact_types: tuple[Identifier, ...],
    ):
        if len(artifact_types) != len(set(artifact_types)):
            raise ValueError("required artifact types must be unique")
        return artifact_types

    @field_validator("tool_adapters")
    @classmethod
    def adapter_ids_must_be_unique(
        cls,
        adapters: tuple[ToolAdapterCapability, ...],
    ):
        adapter_ids = [adapter.adapter_id for adapter in adapters]
        if len(adapter_ids) != len(set(adapter_ids)):
            raise ValueError("tool adapter IDs must be unique")
        return adapters

    @model_validator(mode="after")
    def validate_capability(self) -> "AgentCapability":
        if not self.supported_tasks:
            raise ValueError("an agent must support at least one task type")
        if Permission.READ not in self.permissions:
            raise ValueError("every agent capability must include read permission")
        return self
