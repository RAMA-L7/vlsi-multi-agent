from __future__ import annotations

from pydantic import field_validator, model_validator

from .common import (
    ApprovedTool,
    ArtifactReference,
    ContractModel,
    DesignRevision,
    Identifier,
    ResourceBudget,
    SchedulingMetadata,
)
from .enums import Caller, ExecutionMode, Permission, RequestedOutcome


class TaskContract(ContractModel):
    task_id: Identifier
    caller: Caller
    execution_mode: ExecutionMode
    design_id: Identifier
    baseline_revision: DesignRevision
    candidate_revision: DesignRevision
    requested_outcome: RequestedOutcome
    available_artifacts: tuple[ArtifactReference, ...] = ()
    approved_tools: tuple[ApprovedTool, ...] = ()
    permissions: frozenset[Permission]
    resource_budget: ResourceBudget = ResourceBudget()
    deadline_and_priority: SchedulingMetadata = SchedulingMetadata()

    @field_validator("available_artifacts")
    @classmethod
    def artifact_ids_must_be_unique(cls, artifacts: tuple[ArtifactReference, ...]):
        artifact_ids = [artifact.artifact_id for artifact in artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("available artifact IDs must be unique")
        return artifacts

    @field_validator("approved_tools")
    @classmethod
    def approved_tools_must_be_unique(
        cls,
        approved_tools: tuple[ApprovedTool, ...],
    ):
        tool_keys = [
            (
                tool.adapter_id,
                tool.version,
                tool.configuration_hash,
            )
            for tool in approved_tools
        ]
        if len(tool_keys) != len(set(tool_keys)):
            raise ValueError("approved tools must be unique")
        return approved_tools

    @model_validator(mode="after")
    def validate_authority_boundary(self) -> "TaskContract":
        if not self.permissions:
            raise ValueError("at least one explicit permission is required")

        orchestrated = self.execution_mode is ExecutionMode.ORCHESTRATED
        called_by_orchestrator = self.caller is Caller.VLSI_FLOW_ORCHESTRATOR

        if orchestrated != called_by_orchestrator:
            raise ValueError(
                "orchestrated tasks must be called by the VLSI Flow Orchestrator, "
                "and orchestrator calls must use orchestrated mode"
            )

        return self
