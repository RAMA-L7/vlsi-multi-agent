import asyncio
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovedTool,
    ArtifactReference,
    ConfidenceAssessment,
    ContractModel,
    CostProfile,
    DelegationProvenance,
    DesignRevision,
    ResourceBudget,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
    compute_task_fingerprint,
)
from vlsi_multi_agent.contracts.capability import ToolAdapterCapability
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)


def make_artifact(
    artifact_id: str,
    hash_character: str,
    artifact_type: str = "netlist",
) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=artifact_id,
        artifact_type=artifact_type,
        content_hash=hash_character * 64,
        revision_id="revision-1",
    )


def make_task() -> TaskContract:
    netlist = make_artifact("artifact-netlist", "a")
    constraints = make_artifact(
        "artifact-constraints",
        "b",
        artifact_type="constraints",
    )
    baseline = DesignRevision(
        revision_id="baseline-revision",
        artifacts=(netlist, constraints),
    )
    candidate = DesignRevision(
        revision_id="candidate-revision",
        artifacts=(constraints, netlist),
    )
    return TaskContract(
        task_id="task-1",
        caller=Caller.ENGINEER,
        execution_mode=ExecutionMode.STANDALONE,
        design_id="design-1",
        baseline_revision=baseline,
        candidate_revision=candidate,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(netlist, constraints),
        approved_tools=(
            ApprovedTool(adapter_id="adapter-b", version="2.0.0"),
            ApprovedTool(adapter_id="adapter-a", version="1.0.0"),
        ),
        permissions=frozenset(
            {
                Permission.SUBMIT_JOB,
                Permission.READ,
            },
        ),
        resource_budget=ResourceBudget(
            runtime_seconds=120,
            compute_units=2,
            licence_units=3,
            storage_gb=4,
            max_retries=1,
        ),
    )


def make_capability() -> AgentCapability:
    return AgentCapability(
        agent_id="test-specialist",
        version="1.2.3",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=("netlist",),
        skills=("evidence-review",),
        tool_adapters=(
            ToolAdapterCapability(
                adapter_id="adapter-b",
                supported_versions=("2.0.0",),
            ),
            ToolAdapterCapability(
                adapter_id="adapter-a",
                supported_versions=("1.0.0",),
            ),
        ),
        permissions=frozenset(
            {
                Permission.READ,
                Permission.SUBMIT_JOB,
            },
        ),
        cost_profile=CostProfile(
            expected_runtime_seconds=60,
            expected_compute_units=1,
            expected_licence_units=2,
            expected_storage_gb=1,
        ),
        safety_and_abstention=SafetyPolicy(
            approval_required_actions=("mutate_design",),
            abstention_conditions=("missing evidence",),
            forbidden_actions=("declare signoff",),
        ),
    )


def make_provenance(
    task: TaskContract | None = None,
    capability: AgentCapability | None = None,
) -> DelegationProvenance:
    return DelegationProvenance.from_task(
        task=task or make_task(),
        capability=capability or make_capability(),
        recorded_at=RECORDED_AT,
    )


def make_result(task: TaskContract) -> ResultContract:
    return ResultContract(
        result_id="result-1",
        task_id=task.task_id,
        agent_id="test-specialist",
        agent_version="1.2.3",
        status=ResultStatus.COMPLETED,
        findings=(),
        confidence=ConfidenceAssessment(
            value=1.0,
            basis="Contract-only provenance test",
        ),
        evidence=(),
    )


def test_task_fingerprint_is_deterministic() -> None:
    task = make_task()

    assert compute_task_fingerprint(task) == compute_task_fingerprint(task)
    assert compute_task_fingerprint(task).startswith("sha256:")


def test_equivalent_task_ordering_has_identical_fingerprint() -> None:
    task = make_task()
    payload = task.model_dump(mode="python")
    payload["available_artifacts"] = tuple(
        reversed(payload["available_artifacts"]),
    )
    payload["approved_tools"] = tuple(reversed(payload["approved_tools"]))
    payload["baseline_revision"]["artifacts"] = tuple(
        reversed(payload["baseline_revision"]["artifacts"]),
    )
    payload["candidate_revision"]["artifacts"] = tuple(
        reversed(payload["candidate_revision"]["artifacts"]),
    )
    equivalent_task = TaskContract.model_validate(payload)

    assert equivalent_task != task
    assert compute_task_fingerprint(equivalent_task) == (
        compute_task_fingerprint(task)
    )


def test_changed_task_input_has_different_fingerprint() -> None:
    task = make_task()
    changed_task = TaskContract.model_validate(
        {
            **task.model_dump(mode="python"),
            "design_id": "design-2",
        },
    )

    assert compute_task_fingerprint(changed_task) != (
        compute_task_fingerprint(task)
    )


def test_provenance_captures_complete_authorization_snapshot() -> None:
    task = make_task()
    capability = make_capability()

    provenance = make_provenance(task, capability)

    assert provenance.delegation_id.startswith("delegation-")
    assert provenance.task_id == task.task_id
    assert provenance.task_fingerprint == compute_task_fingerprint(task)
    assert provenance.agent_id == capability.agent_id
    assert provenance.agent_version == capability.version
    assert provenance.execution_mode is task.execution_mode
    assert provenance.caller is task.caller
    assert provenance.baseline_revision_id == task.baseline_revision.revision_id
    assert provenance.candidate_revision_id == (
        task.candidate_revision.revision_id
    )
    assert provenance.resource_budget == task.resource_budget
    assert provenance.recorded_at == RECORDED_AT


def test_provenance_preserves_exact_permissions() -> None:
    provenance = make_provenance()

    assert provenance.granted_permissions == (
        Permission.READ,
        Permission.SUBMIT_JOB,
    )
    assert provenance.capability_permissions == (
        Permission.READ,
        Permission.SUBMIT_JOB,
    )


def test_provenance_preserves_tool_adapters_and_versions() -> None:
    task = make_task()

    provenance = make_provenance(task)

    assert provenance.approved_tools == tuple(
        sorted(
            task.approved_tools,
            key=lambda tool: (tool.adapter_id, tool.version),
        ),
    )
    assert {
        (tool.adapter_id, tool.version)
        for tool in provenance.approved_tools
    } == {
        ("adapter-a", "1.0.0"),
        ("adapter-b", "2.0.0"),
    }


def test_provenance_preserves_input_artifact_hashes() -> None:
    task = make_task()

    provenance = make_provenance(task)

    assert {
        artifact.artifact_id: artifact.content_hash
        for artifact in provenance.input_artifacts
    } == {
        "artifact-constraints": "b" * 64,
        "artifact-netlist": "a" * 64,
    }


def test_provenance_is_immutable_and_cannot_exceed_capability() -> None:
    provenance = make_provenance()

    with pytest.raises(ValidationError, match="frozen"):
        provenance.task_id = "changed-task"

    payload = provenance.model_dump(mode="python")
    payload["granted_permissions"] = (
        Permission.READ,
        Permission.SUBMIT_JOB,
        Permission.MUTATE_DESIGN,
    )
    with pytest.raises(ValidationError, match="exceed the recorded capability"):
        DelegationProvenance.model_validate(payload)


def test_registry_injects_immutable_provenance_into_delegation_result() -> None:
    task = make_task()
    capability = make_capability()
    received_task: TaskContract | None = None

    async def handler(delegate_task: TaskContract) -> ResultContract:
        nonlocal received_task
        received_task = delegate_task
        return make_result(delegate_task)

    registry = AgentRegistry(
        [
            AgentRegistration(
                capability=capability,
                handler=handler,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )

    result = asyncio.run(registry.delegate(capability.agent_id, task))

    assert received_task == task
    assert result.provenance == make_provenance(task, capability)
    assert result.provenance is not None
    assert result.provenance.task_id == result.task_id
    assert result.provenance.agent_id == result.agent_id
    assert result.provenance.agent_version == result.agent_version
