"""A malformed tool argument must not abort the turn.

Regression coverage for a defect observed twice in live use: a language model
hand-authored a TaskContract, Pydantic rejected it, and the uncaught
ValidationError propagated out of the tool and killed the whole invocation. The
user saw a traceback and no answer at all.

The contract rejection was always correct. What was wrong was the failure mode.
These tests pin the recoverable behaviour, and pin the fact that recovery does
not weaken the boundary: no delegation, no handler, no authority.
"""

import asyncio

from vlsi_multi_agent.contracts import (
    AgentCapability,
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
from vlsi_multi_agent.orchestrator import OrchestrationPlan, OrchestrationWorker
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry
from vlsi_multi_agent.runtime.adk import (
    create_delegate_tool,
    create_execute_plan_tool,
)

AGENT_ID = "test-specialist"


def make_task() -> TaskContract:
    artifact = ArtifactReference(
        artifact_id="artifact-1",
        artifact_type="netlist",
        content_hash="a" * 64,
        revision_id="revision-1",
    )
    revision = DesignRevision(revision_id="revision-1", artifacts=(artifact,))
    return TaskContract(
        task_id="task-1",
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="design-1",
        baseline_revision=revision,
        candidate_revision=revision,
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=(artifact,),
        permissions=frozenset({Permission.READ}),
    )


class RecordingHandler:
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def __call__(self, task: TaskContract) -> ResultContract:
        self.calls.append(task.task_id)
        return ResultContract(
            result_id=f"result-{task.task_id}",
            task_id=task.task_id,
            agent_id=AGENT_ID,
            agent_version="1.0.0",
            status=ResultStatus.COMPLETED,
            findings=(),
            confidence=ConfidenceAssessment(value=0.5, basis="Tool-boundary test"),
            evidence=(),
        )


def make_registry(handler) -> AgentRegistry:
    return AgentRegistry(
        [
            AgentRegistration(
                capability=AgentCapability(
                    agent_id=AGENT_ID,
                    version="1.0.0",
                    supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
                    required_artifacts=("netlist",),
                    permissions=frozenset({Permission.READ}),
                    cost_profile=CostProfile(),
                    safety_and_abstention=SafetyPolicy(),
                ),
                handler=handler,
            ),
        ],
    )


def test_malformed_task_contract_returns_a_rejection_instead_of_raising() -> None:
    handler = RecordingHandler()
    tool = create_delegate_tool(make_registry(handler))

    # Exactly the shape a language model produced in live use: plausible field
    # names, none of them the contract's.
    invented = {
        "task_id": "eco-insert-buffers",
        "action": "insert_buffers",
        "net_name": "u_decode/u_in_b",
        "number_of_buffers": 2,
        "revision_id": "r_cand_021",
    }

    result = asyncio.run(tool(agent_id=AGENT_ID, task=invented))

    assert result["error"] == "contract_validation_failed"
    assert result["contract"] == "TaskContract"
    assert result["recoverable"] is True
    assert result["detail"], "field-level detail must be returned so a model can fix it"

    # The boundary is unchanged by the friendlier failure mode.
    assert handler.calls == [], "no delegation may occur on a rejected contract"
    assert "state" not in result, "a rejection is not an OrchestrationRun"


def test_rejection_detail_names_the_missing_and_unexpected_fields() -> None:
    """The model can only self-correct if it is told what was wrong."""

    tool = create_delegate_tool(make_registry(RecordingHandler()))
    result = asyncio.run(
        tool(agent_id=AGENT_ID, task={"action": "insert_buffers"}),
    )

    reported = {(entry["loc"][0], entry["type"]) for entry in result["detail"]}
    missing = {loc for loc, kind in reported if kind == "missing"}
    unexpected = {loc for loc, kind in reported if kind == "extra_forbidden"}

    assert "caller" in missing
    assert "execution_mode" in missing
    assert "permissions" in missing
    assert "action" in unexpected
    assert all("url" not in entry for entry in result["detail"]), (
        "error detail must not carry documentation URLs"
    )


def test_valid_contract_still_delegates_normally() -> None:
    """The recovery path must not swallow or alter successful delegation."""

    handler = RecordingHandler()
    tool = create_delegate_tool(make_registry(handler))

    result = asyncio.run(
        tool(agent_id=AGENT_ID, task=make_task().model_dump(mode="json")),
    )

    # OrchestrationRun carries an `error` field that is None on success, so the
    # discriminator is its value, not its presence.
    assert result["error"] is None
    assert result["state"] == "completed"
    assert handler.calls == ["task-1"]


def test_malformed_plan_returns_a_rejection_and_starts_no_worker() -> None:
    handler = RecordingHandler()
    tool = create_execute_plan_tool(make_registry(handler))

    result = asyncio.run(tool(plan={"workers": "not-a-list", "plan_id": "plan-1"}))

    assert result["error"] == "contract_validation_failed"
    assert result["contract"] == "OrchestrationPlan"
    assert handler.calls == [], "no worker may start on a rejected plan"


def test_valid_plan_still_executes_normally() -> None:
    handler = RecordingHandler()
    tool = create_execute_plan_tool(make_registry(handler))
    plan = OrchestrationPlan(
        plan_id="plan-1",
        workers=(
            OrchestrationWorker(
                worker_id="worker-a",
                agent_id=AGENT_ID,
                task=make_task(),
            ),
        ),
    )

    result = asyncio.run(tool(plan=plan.model_dump(mode="json")))

    assert result["error"] is None
    assert result["state"] == "completed"
    assert handler.calls == ["task-1"]


def test_rejection_is_not_serialisable_to_an_orchestration_state() -> None:
    """Guard against a future change smuggling a rejection through as a result.

    A rejection must never be mistakable for a legitimate orchestration state,
    or a caller could treat "the contract was wrong" as "the agent answered".
    """

    tool = create_delegate_tool(make_registry(RecordingHandler()))
    result = asyncio.run(tool(agent_id=AGENT_ID, task={}))

    assert result.get("state") is None
    assert result.get("result") is None
    assert result.get("history") is None
    assert result["error"] == "contract_validation_failed"