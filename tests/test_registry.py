import asyncio

import pytest

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovalRequirement,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DesignRevision,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
)
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.contracts.capability import ToolAdapterCapability
from vlsi_multi_agent.orchestrator import (
    DelegationBoundaryError,
    VlsiFlowOrchestrator,
)
from vlsi_multi_agent.registry import (
    AgentNotEligibleError,
    AgentRegistration,
    AgentRegistry,
    AgentRegistryError,
    DuplicateAgentError,
)


def make_task(
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
    *,
    caller: Caller = Caller.ENGINEER,
    execution_mode: ExecutionMode = ExecutionMode.STANDALONE,
) -> TaskContract:
    artifact = ArtifactReference(
        artifact_id="artifact-1",
        artifact_type="netlist",
        content_hash="a" * 64,
        revision_id="revision-1",
    )
    revision = DesignRevision(
        revision_id="revision-1",
        artifacts=(artifact,),
    )
    return TaskContract(
        task_id="task-1",
        caller=caller,
        execution_mode=execution_mode,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(artifact,),
        permissions=permissions,
    )


def make_capability(
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
) -> AgentCapability:
    return AgentCapability(
        agent_id="test-specialist",
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=("netlist",),
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="test-adapter",
                supported_versions=("1.0.0",),
            ),
        ),
        permissions=permissions,
        cost_profile=CostProfile(),
        safety_and_abstention=SafetyPolicy(
            approval_required_actions=("mutate_design",),
        ),
    )


async def successful_handler(task: TaskContract) -> ResultContract:
    return ResultContract(
        result_id="result-1",
        task_id=task.task_id,
        agent_id="test-specialist",
        agent_version="1.0.0",
        status=ResultStatus.COMPLETED,
        findings=(),
        confidence=ConfidenceAssessment(
            value=1.0,
            basis="Contract-only test handler",
        ),
        evidence=(),
    )


@pytest.mark.parametrize(
    ("caller", "execution_mode"),
    [
        (Caller.ENGINEER, ExecutionMode.ORCHESTRATED),
        (Caller.VLSI_FLOW_ORCHESTRATOR, ExecutionMode.STANDALONE),
    ],
)
def test_registry_rejects_invalid_authority_pairs(
    caller: Caller,
    execution_mode: ExecutionMode,
) -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )
    task = make_task().model_copy(
        update={
            "caller": caller,
            "execution_mode": execution_mode,
        },
    )

    with pytest.raises(AgentRegistryError, match="invalid task authority"):
        asyncio.run(registry.delegate("test-specialist", task))


def test_orchestrator_rejects_standalone_task() -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )
    orchestrator = VlsiFlowOrchestrator(registry)
    task = make_task()

    with pytest.raises(DelegationBoundaryError, match="only accepts orchestrated"):
        orchestrator.candidates(task)

    with pytest.raises(DelegationBoundaryError, match="only accepts orchestrated"):
        asyncio.run(
            orchestrator.delegate(task, agent_id="test-specialist"),
        )


def test_orchestrator_accepts_orchestrated_task() -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )
    orchestrator = VlsiFlowOrchestrator(registry)
    task = make_task(
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
    )

    assert orchestrator.candidates(task) == ("test-specialist",)
    result = asyncio.run(
        orchestrator.delegate(task, agent_id="test-specialist"),
    )
    assert result.task_id == task.task_id
    assert result.agent_id == "test-specialist"


def test_registry_delegates_through_capability_boundary() -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )
    task = make_task()

    result = asyncio.run(registry.delegate("test-specialist", task))

    assert result.task_id == task.task_id
    assert result.agent_id == "test-specialist"


def test_registry_rejects_permission_escalation() -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )
    task = make_task(
        permissions=frozenset(
            {
                Permission.READ,
                Permission.SUBMIT_JOB,
            }
        ),
    )

    with pytest.raises(AgentNotEligibleError, match="permissions exceed capability"):
        asyncio.run(registry.delegate("test-specialist", task))


def test_registry_rejects_duplicate_agent_identity() -> None:
    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        ],
    )

    with pytest.raises(DuplicateAgentError):
        registry.register(
            AgentRegistration(
                capability=make_capability(),
                handler=successful_handler,
            ),
        )


def test_needs_approval_output_is_valid_without_domain_logic() -> None:
    async def approval_handler(task: TaskContract) -> ResultContract:
        return ResultContract(
            result_id="result-1",
            task_id=task.task_id,
            agent_id="test-specialist",
            agent_version="1.0.0",
            status=ResultStatus.NEEDS_APPROVAL,
            findings=(),
            confidence=ConfidenceAssessment(value=0.5, basis="Test fixture"),
            evidence=(),
            required_approvals=(
                ApprovalRequirement(
                    approval_id="approval-1",
                    owner="test-owner",
                    action="Approve test action",
                    reason="Explicit boundary test",
                ),
            ),
        )

    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=make_capability(
                    frozenset(
                        {
                            Permission.READ,
                            Permission.SUBMIT_JOB,
                        }
                    )
                ),
                handler=approval_handler,
            ),
        ],
    )
    task = make_task(
        frozenset(
            {
                Permission.READ,
                Permission.SUBMIT_JOB,
            }
        ),
    )

    result = asyncio.run(registry.delegate("test-specialist", task))

    assert result.status is ResultStatus.NEEDS_APPROVAL
