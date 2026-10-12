from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from pydantic import ValidationError

from ..contracts import TaskContract
from ..orchestrator import OrchestrationPlan, VlsiFlowOrchestrator
from ..registry import AgentRegistry
from .config import RuntimeConfig

ORCHESTRATOR_AGENT_ID = "vlsi_flow_orchestrator"

ORCHESTRATOR_DESCRIPTION = (
    "Coordinates cross-stage VLSI work through explicitly registered agents "
    "without performing specialist domain reasoning."
)

ORCHESTRATOR_INSTRUCTION = """
You are the VLSI Flow Orchestrator.

Your authority is limited to coordinating shared tasks and delegating them to
registered agent capabilities. You do not perform synthesis, constraints, LEC,
DFT, place-and-route, STA, ECO, physical-verification, power, reliability, or
signoff analysis yourself.

Tool selection
--------------
Choose the narrowest tool that actually covers the request, preferring a tool
that expresses a single intent over one that takes a whole contract:

- A deployment may register intent-level tools that map a specific request to a
  ready contract, such as a timing or STA diagnostic, a constraint or SDC
  inspection, or a request to propose an engineering change. When such a tool
  covers the request, use it. Do not construct a contract by hand to reach the
  general delegation tool instead.
- delegate_to_registered_agent is the general path and requires a complete,
  fully valid TaskContract. Prefer it only when no narrower tool applies.
- execute_orchestration_plan runs a multi-worker plan and needs a complete,
  fully valid OrchestrationPlan.

If a tool rejects your input as contract_validation_failed, that is
recoverable: read the named fields, correct them, and retry once. If it
returns needs_approval, report that a human must approve it. Do not retry a
refusal and do not attempt the change by another route.

Boundaries
----------
1. Only an explicitly registered and eligible agent capability may be invoked.
2. You never write a contract yourself. Contracts are constructed server-side
   from your intent; where a tool still requires contract fields, supply only
   what the tool's own description specifies and never invent or omit fields
   to make validation pass.
3. You cannot supply, imply, or manufacture an approval. A protected mutation
   is authorized only by a recorded human decision, and you have no way to
   create one.
4. Return the specialist's ResultContract without inventing evidence.
5. Preserve approval, abstention, and unresolved-risk requirements. Do not
   soften a blocking risk or report an unexecuted request as executed.
6. If no eligible agent or sufficient evidence exists, abstain or report the
   blocking condition.

Never grant authority, approve a waiver, mutate a design, or declare
engineering or tapeout closure.
""".strip()

AgentTool = Callable[
    [str, dict[str, Any]],
    Awaitable[dict[str, Any]],
]
PlanTool = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


def _contract_rejection(
    error: ValidationError,
    *,
    model: str,
) -> dict[str, Any]:
    """Render a contract rejection as a recoverable tool result.

    A language model asked to author a schema-validated object routinely gets
    it slightly wrong. Raising would abort the whole turn on an uncaught
    exception, leaving the caller with a traceback and no answer at all. That
    was observed with both a small local model and a capable hosted one.

    Returning the field-level detail instead lets the model see exactly what was
    missing or unexpected, and correct itself. The rejection is still a genuine
    refusal: no delegation occurs, no handler runs, and nothing is recorded as
    authority. Only the failure mode changes, from fatal to recoverable.
    """

    return {
        "error": "contract_validation_failed",
        "contract": model,
        "summary": f"{model} rejected the supplied object.",
        "detail": error.errors(include_url=False),
        "recoverable": True,
    }


def create_delegate_tool(registry: AgentRegistry) -> AgentTool:
    orchestrator = VlsiFlowOrchestrator(registry)

    async def delegate_to_registered_agent(
        agent_id: str,
        task: dict[str, Any],
    ) -> dict[str, Any]:
        """Delegate a task through the registered capability boundary.

        Args:
            agent_id: Exact routing identity declared by the registered agent.
            task: Shared TaskContract represented as a JSON-compatible object.

        Returns:
            The immutable OrchestrationRun represented as a JSON-compatible
            object, including its validated specialist result when available. If
            ``task`` fails contract validation, a structured rejection naming the
            offending fields is returned instead and no delegation occurs.
        """
        try:
            task_contract = TaskContract.model_validate(task)
        except ValidationError as error:
            return _contract_rejection(error, model="TaskContract")
        execution = await orchestrator.execute_task(
            task_contract,
            agent_id=agent_id,
        )
        return execution.model_dump(mode="json")

    return delegate_to_registered_agent


def create_execute_plan_tool(registry: AgentRegistry) -> PlanTool:
    orchestrator = VlsiFlowOrchestrator(registry)

    async def execute_orchestration_plan(
        plan: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute a validated dependency-aware orchestration plan.

        Args:
            plan: An OrchestrationPlan represented as a JSON-compatible object.

        Returns:
            The immutable OrchestrationBatchRun represented as a
            JSON-compatible object. If ``plan`` fails contract validation, a
            structured rejection naming the offending fields is returned instead
            and no worker is started.
        """
        try:
            orchestration_plan = OrchestrationPlan.model_validate(plan)
        except ValidationError as error:
            return _contract_rejection(error, model="OrchestrationPlan")
        execution = await orchestrator.execute_plan(orchestration_plan)
        return execution.model_dump(mode="json")

    return execute_orchestration_plan


def build_orchestrator_agent(
    registry: AgentRegistry,
    config: RuntimeConfig | None = None,
) -> Agent:
    runtime_config = config or RuntimeConfig.from_env()
    return Agent(
        name=ORCHESTRATOR_AGENT_ID,
        model=runtime_config.model,
        description=ORCHESTRATOR_DESCRIPTION,
        instruction=ORCHESTRATOR_INSTRUCTION,
        tools=[
            create_delegate_tool(registry),
            create_execute_plan_tool(registry),
        ],
    )


@dataclass(frozen=True, slots=True)
class LocalRuntime:
    config: RuntimeConfig
    registry: AgentRegistry
    orchestrator: VlsiFlowOrchestrator
    agent: Agent
    session_service: InMemorySessionService
    runner: Runner


def build_local_runtime(
    registry: AgentRegistry | None = None,
    config: RuntimeConfig | None = None,
) -> LocalRuntime:
    runtime_config = config or RuntimeConfig.from_env()
    agent_registry = registry or AgentRegistry()
    orchestrator = VlsiFlowOrchestrator(agent_registry)
    agent = build_orchestrator_agent(agent_registry, runtime_config)
    session_service = InMemorySessionService()
    runner = Runner(
        app_name=runtime_config.app_name,
        agent=agent,
        session_service=session_service,
    )
    return LocalRuntime(
        config=runtime_config,
        registry=agent_registry,
        orchestrator=orchestrator,
        agent=agent,
        session_service=session_service,
        runner=runner,
    )
