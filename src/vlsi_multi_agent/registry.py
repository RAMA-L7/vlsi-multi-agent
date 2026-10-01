from __future__ import annotations

from dataclasses import dataclass
from typing import Awaitable, Callable, Iterable

from .contracts import (
    AgentCapability,
    ResultContract,
    TaskContract,
)
from .contracts.enums import Caller, ExecutionMode

AgentHandler = Callable[[TaskContract], Awaitable[ResultContract]]


class AgentRegistryError(ValueError):
    """Base error for invalid registry or delegation operations."""


class DuplicateAgentError(AgentRegistryError):
    """Raised when two registrations use the same routing identity."""


class AgentNotFoundError(AgentRegistryError):
    """Raised when a requested agent is not registered."""


class AgentNotEligibleError(AgentRegistryError):
    """Raised when a registered agent cannot accept a task."""


@dataclass(frozen=True, slots=True)
class AgentRegistration:
    capability: AgentCapability
    handler: AgentHandler

    def __post_init__(self) -> None:
        if not callable(self.handler):
            raise TypeError("agent handler must be callable")


class AgentRegistry:
    def __init__(self, registrations: Iterable[AgentRegistration] = ()) -> None:
        self._registrations: dict[str, AgentRegistration] = {}
        for registration in registrations:
            self.register(registration)

    @property
    def registrations(self) -> tuple[AgentRegistration, ...]:
        return tuple(
            self._registrations[agent_id]
            for agent_id in sorted(self._registrations)
        )

    @property
    def capabilities(self) -> tuple[AgentCapability, ...]:
        return tuple(
            registration.capability for registration in self.registrations
        )

    def register(self, registration: AgentRegistration) -> None:
        agent_id = registration.capability.agent_id
        if agent_id in self._registrations:
            raise DuplicateAgentError(f"agent already registered: {agent_id}")
        self._registrations[agent_id] = registration

    def get(self, agent_id: str) -> AgentRegistration:
        try:
            return self._registrations[agent_id]
        except KeyError as error:
            raise AgentNotFoundError(f"agent is not registered: {agent_id}") from error

    def candidate_ids(self, task: TaskContract) -> tuple[str, ...]:
        self._validate_task_authority(task)
        return tuple(
            registration.capability.agent_id
            for registration in self.registrations
            if not self._eligibility_errors(registration, task)
        )

    async def delegate(
        self,
        agent_id: str,
        task: TaskContract,
    ) -> ResultContract:
        self._validate_task_authority(task)
        registration = self.get(agent_id)
        eligibility_errors = self._eligibility_errors(registration, task)
        if eligibility_errors:
            details = "; ".join(eligibility_errors)
            raise AgentNotEligibleError(
                f"agent {agent_id} cannot accept task {task.task_id}: {details}"
            )

        result = ResultContract.model_validate(
            await registration.handler(task),
        )
        if result.task_id != task.task_id:
            raise AgentRegistryError(
                "agent returned a result for a different task",
            )
        if result.agent_id != registration.capability.agent_id:
            raise AgentRegistryError(
                "agent returned a result with a mismatched agent ID",
            )
        if result.agent_version != registration.capability.version:
            raise AgentRegistryError(
                "agent returned a result with a mismatched capability version",
            )
        return result

    @staticmethod
    def _validate_task_authority(task: TaskContract) -> None:
        valid_authority = (
            task.execution_mode is ExecutionMode.STANDALONE
            and task.caller in (Caller.ENGINEER, Caller.API)
        ) or (
            task.execution_mode is ExecutionMode.ORCHESTRATED
            and task.caller is Caller.VLSI_FLOW_ORCHESTRATOR
        )
        if not valid_authority:
            raise AgentRegistryError(
                "invalid task authority: use STANDALONE with Caller.ENGINEER "
                "or Caller.API, or ORCHESTRATED with "
                "Caller.VLSI_FLOW_ORCHESTRATOR",
            )

    @staticmethod
    def _eligibility_errors(
        registration: AgentRegistration,
        task: TaskContract,
    ) -> list[str]:
        capability = registration.capability
        errors: list[str] = []

        if task.requested_outcome not in capability.supported_tasks:
            errors.append("requested outcome is not supported")

        unavailable_permissions = task.permissions - capability.permissions
        if unavailable_permissions:
            names = ", ".join(
                sorted(permission.value for permission in unavailable_permissions)
            )
            errors.append(f"permissions exceed capability: {names}")

        provided_types = {
            artifact.artifact_type for artifact in task.available_artifacts
        }
        missing_artifacts = set(capability.required_artifacts) - provided_types
        if missing_artifacts:
            names = ", ".join(sorted(missing_artifacts))
            errors.append(f"required artifact types are missing: {names}")

        adapters = {
            adapter.adapter_id: adapter for adapter in capability.tool_adapters
        }
        for approved_tool in task.approved_tools:
            adapter = adapters.get(approved_tool.adapter_id)
            if adapter is None:
                errors.append(
                    f"adapter is not approved by capability: {approved_tool.adapter_id}"
                )
            elif approved_tool.version not in adapter.supported_versions:
                errors.append(
                    "unsupported version for adapter "
                    f"{approved_tool.adapter_id}: {approved_tool.version}"
                )

        return list(dict.fromkeys(errors))
