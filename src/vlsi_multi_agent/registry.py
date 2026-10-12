from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Awaitable, Callable, Iterable, Protocol

from .contracts.authorization import (
    ApprovalSubject,
    AuthorizationUse,
)
from .contracts.capability import AgentCapability
from .contracts.enums import Caller, ExecutionMode, Permission, ResultStatus
from .contracts.provenance import (
    DelegationProvenance,
    compute_canonical_digest,
    compute_task_fingerprint,
)
from .contracts.result import ApprovalRequirement, ConfidenceAssessment, ResultContract
from .contracts.task import TaskContract

AgentHandler = Callable[[TaskContract], Awaitable[ResultContract]]

MUTATION_PERMISSION = Permission.MUTATE_DESIGN
MUTATION_ACTION = "mutate_design"
MUTATION_APPROVAL_REASON = (
    "this action mutates the candidate design and requires explicit human "
    "approval before it may execute"
)


class AgentRegistryError(ValueError):
    """Base error for invalid registry or delegation operations."""


class DuplicateAgentError(AgentRegistryError):
    """Raised when two registrations use the same routing identity."""


class AgentNotFoundError(AgentRegistryError):
    """Raised when a requested agent is not registered."""


class AgentNotEligibleError(AgentRegistryError):
    """Raised when a registered agent cannot accept a task."""


class ApprovalAuthorization(Protocol):
    """Boundary that resolves an exact subject to recorded human authorization.

    Implementations must only reflect authorization that already exists in a
    trusted human control plane. The registry never creates requests, decisions,
    or grants, so an implementation cannot be used to self-authorize a mutation.
    """

    def __call__(
        self,
        subject: ApprovalSubject,
    ) -> AuthorizationUse | None:
        """Return the recorded authorization for ``subject``, or ``None``."""


def mutation_approval_subject(
    *,
    task: TaskContract,
    capability: AgentCapability,
) -> ApprovalSubject:
    """Derive the exact proposal that a human must approve.

    The subject is bound to the task fingerprint, agent identity, agent version,
    and the protected permission, so an approval issued for one proposal can
    never authorize a different task or agent.
    """

    proposal_hash = compute_canonical_digest(
        {
            "action": MUTATION_ACTION,
            "agent_id": capability.agent_id,
            "agent_version": capability.version,
            "permission": MUTATION_PERMISSION.value,
            "task_fingerprint": compute_task_fingerprint(task),
        },
    )
    return ApprovalSubject(
        task_id=task.task_id,
        agent_id=capability.agent_id,
        permission=MUTATION_PERMISSION,
        action=MUTATION_ACTION,
        proposal_hash=f"sha256:{proposal_hash}",
    )


def mutation_approval_requirement(
    *,
    task: TaskContract,
    capability: AgentCapability,
) -> ApprovalRequirement:
    """Derive the deterministic approval requirement for a protected mutation.

    Deterministic derivation from the task and capability keeps the request
    reproducible: the same task replayed yields an identical ``approval_id``.
    """

    subject = mutation_approval_subject(task=task, capability=capability)
    return ApprovalRequirement(
        approval_id=f"approval-{subject.proposal_hash.removeprefix('sha256:')}",
        owner=f"{capability.agent_id}-owner",
        action=subject.action,
        reason=MUTATION_APPROVAL_REASON,
    )


@dataclass(frozen=True, slots=True)
class AgentRegistration:
    capability: AgentCapability
    handler: AgentHandler

    def __post_init__(self) -> None:
        if not callable(self.handler):
            raise TypeError("agent handler must be callable")


class AgentRegistry:
    def __init__(
        self,
        registrations: Iterable[AgentRegistration] = (),
        *,
        clock: Callable[[], datetime] | None = None,
        authorization: ApprovalAuthorization | None = None,
    ) -> None:
        self._registrations: dict[str, AgentRegistration] = {}
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._authorization = authorization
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

        provenance = DelegationProvenance.from_task(
            task=task,
            capability=registration.capability,
            recorded_at=self._clock(),
        )

        if self._mutation_requires_approval(task, registration.capability):
            authorization = self._resolve_authorization(
                task=task,
                capability=registration.capability,
            )
            if not isinstance(authorization, AuthorizationUse):
                # Anything that is not a real AuthorizationUse is a denial.
                #
                # Testing `is None` alone is insufficient: an authorization
                # backend is arbitrary caller-supplied code, and a backend
                # returning False, a truthy sentinel, or a half-built object
                # would otherwise authorize a protected mutation. False in
                # particular is a denial being read as consent. Denying on
                # anything unexpected keeps the gate fail-closed under
                # misconfiguration rather than dependent on every backend
                # implementation getting the sentinel exactly right.
                #
                # This only narrows what counts as authorization. It cannot
                # grant anything: a valid AuthorizationUse still has to have
                # been produced by the trusted backend, which is the sole
                # authority that can record a human decision.
                return self._approval_required_result(
                    task=task,
                    capability=registration.capability,
                    provenance=provenance,
                )

        result = ResultContract.model_validate(
            await registration.handler(task),
        )
        if result.provenance is not None:
            raise AgentRegistryError(
                "agent must not self-assert delegation provenance",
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

        return ResultContract.model_validate(
            {
                **result.model_dump(mode="python"),
                "provenance": provenance,
            },
        )

    @staticmethod
    def _mutation_requires_approval(
        task: TaskContract,
        capability: AgentCapability,
    ) -> bool:
        """Report whether a protected mutation needs human approval first.

        Enforcement keys on the typed ``Permission.MUTATE_DESIGN`` grant
        requested by the task and held by the capability. Free-text safety policy
        is descriptive metadata and is deliberately not matched here, so a
        capability cannot opt out of approval by wording its policy differently.
        """

        return (
            MUTATION_PERMISSION in task.permissions
            and MUTATION_PERMISSION in capability.permissions
        )

    def _resolve_authorization(
        self,
        *,
        task: TaskContract,
        capability: AgentCapability,
    ) -> AuthorizationUse | None:
        """Ask the authorization backend whether a protected mutation is approved.

        Returns an ``AuthorizationUse`` only when the backend affirmatively
        authorized this exact subject. The return value is validated by the
        caller, so an implementation must return either a real
        ``AuthorizationUse`` or ``None``; every other value is treated as a
        denial rather than as authorization.

        Exceptions raised by the backend propagate. Fail-closed is the
        direction that matters here, and swallowing them would convert an
        unreachable approval service into an apparent refusal, hiding the
        outage from operators. That exception policy is unchanged by this
        method and is deliberately left as a separate design question.
        """

        if self._authorization is None:
            return None
        subject = mutation_approval_subject(task=task, capability=capability)
        return self._authorization(subject)

    @staticmethod
    def _approval_required_result(
        *,
        task: TaskContract,
        capability: AgentCapability,
        provenance: DelegationProvenance,
    ) -> ResultContract:
        """Build the structured refusal returned instead of invoking the agent.

        The refusal carries an approval requirement only. It asserts no findings
        and no evidence, because no agent ran and no knowledge was produced. This
        keeps a proposal and a request for authorization distinct from evidence
        and from a conclusion.
        """

        return ResultContract(
            result_id=f"result-{provenance.delegation_id}",
            task_id=task.task_id,
            agent_id=capability.agent_id,
            agent_version=capability.version,
            status=ResultStatus.NEEDS_APPROVAL,
            findings=(),
            confidence=ConfidenceAssessment(
                value=0.0,
                basis=(
                    "no specialist was invoked; explicit human approval is "
                    "required before this protected mutation may execute"
                ),
            ),
            evidence=(),
            provenance=provenance,
            required_approvals=(
                mutation_approval_requirement(
                    task=task,
                    capability=capability,
                ),
            ),
        )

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
        return list(
            registration.capability.match(task).eligibility_errors,
        )
