from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import Field, computed_field, field_validator, model_validator

from .common import ContractModel, Identifier, NonEmptyText, ResourceBudget
from .enums import Permission, RequestedOutcome

if TYPE_CHECKING:
    from .task import TaskContract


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
        return tuple(sorted(versions))


class CostProfile(ContractModel):
    """Expected resource consumption for one specialist invocation."""

    expected_runtime_seconds: int = Field(default=0, ge=0)
    expected_compute_units: int = Field(default=0, ge=0)
    expected_licence_units: int = Field(default=0, ge=0)
    expected_storage_gb: int = Field(default=0, ge=0)

    def budget_errors(self, budget: ResourceBudget) -> tuple[str, ...]:
        """Return deterministic mismatches between this profile and a budget."""

        comparisons = (
            (
                "runtime_seconds",
                self.expected_runtime_seconds,
                budget.runtime_seconds,
            ),
            (
                "compute_units",
                self.expected_compute_units,
                budget.compute_units,
            ),
            (
                "licence_units",
                self.expected_licence_units,
                budget.licence_units,
            ),
            (
                "storage_gb",
                self.expected_storage_gb,
                budget.storage_gb,
            ),
        )
        return tuple(
            f"capability expects {name}={expected}, but task budget is {available}"
            for name, expected, available in comparisons
            if expected > available
        )


class SafetyPolicy(ContractModel):
    approval_required_actions: tuple[NonEmptyText, ...] = ()
    abstention_conditions: tuple[NonEmptyText, ...] = ()
    forbidden_actions: tuple[NonEmptyText, ...] = ()

    @field_validator(
        "approval_required_actions",
        "abstention_conditions",
        "forbidden_actions",
    )
    @classmethod
    def conditions_must_be_unique_and_sorted(
        cls,
        conditions: tuple[str, ...],
    ) -> tuple[str, ...]:
        if len(conditions) != len(set(conditions)):
            raise ValueError("safety policy conditions must be unique")
        return tuple(sorted(conditions))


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
        return tuple(sorted(artifact_types))

    @field_validator("skills")
    @classmethod
    def skills_must_be_unique_and_sorted(
        cls,
        skills: tuple[Identifier, ...],
    ):
        if len(skills) != len(set(skills)):
            raise ValueError("skills must be unique")
        return tuple(sorted(skills))

    @field_validator("tool_adapters")
    @classmethod
    def adapter_ids_must_be_unique(
        cls,
        adapters: tuple[ToolAdapterCapability, ...],
    ):
        adapter_ids = [adapter.adapter_id for adapter in adapters]
        if len(adapter_ids) != len(set(adapter_ids)):
            raise ValueError("tool adapter IDs must be unique")
        return tuple(sorted(adapters, key=lambda adapter: adapter.adapter_id))

    @model_validator(mode="after")
    def validate_capability(self) -> "AgentCapability":
        if not self.supported_tasks:
            raise ValueError("an agent must support at least one task type")
        if Permission.READ not in self.permissions:
            raise ValueError("every agent capability must include read permission")
        return self

    @property
    def maximum_permissions(self) -> frozenset[Permission]:
        """Expose the declared permission ceiling under an explicit name."""

        return self.permissions

    def match(self, task: TaskContract) -> "CapabilityMatch":
        """Return a deterministic capability-to-task eligibility assessment."""

        errors: list[str] = []

        if task.requested_outcome not in self.supported_tasks:
            errors.append("requested outcome is not supported")

        unavailable_permissions = task.permissions - self.permissions
        if unavailable_permissions:
            names = ", ".join(
                sorted(permission.value for permission in unavailable_permissions)
            )
            errors.append(f"permissions exceed capability: {names}")

        provided_types = {
            artifact.artifact_type for artifact in task.available_artifacts
        }
        missing_artifacts = set(self.required_artifacts) - provided_types
        if missing_artifacts:
            names = ", ".join(sorted(missing_artifacts))
            errors.append(f"required artifact types are missing: {names}")

        adapters = {
            adapter.adapter_id: adapter for adapter in self.tool_adapters
        }
        for approved_tool in sorted(
            task.approved_tools,
            key=lambda tool: (
                tool.adapter_id,
                tool.version,
                tool.configuration_hash or "",
            ),
        ):
            adapter = adapters.get(approved_tool.adapter_id)
            if adapter is None:
                errors.append(
                    "adapter is not approved by capability: "
                    f"{approved_tool.adapter_id}"
                )
            elif approved_tool.version not in adapter.supported_versions:
                errors.append(
                    "unsupported version for adapter "
                    f"{approved_tool.adapter_id}: {approved_tool.version}"
                )

        errors.extend(self.cost_profile.budget_errors(task.resource_budget))

        return CapabilityMatch(
            capability=self,
            eligibility_errors=tuple(dict.fromkeys(errors)),
        )


class CapabilityMatch(ContractModel):
    """A registered capability and its deterministic eligibility diagnosis."""

    capability: AgentCapability
    eligibility_errors: tuple[NonEmptyText, ...] = ()

    @computed_field
    @property
    def eligible(self) -> bool:
        return not self.eligibility_errors
