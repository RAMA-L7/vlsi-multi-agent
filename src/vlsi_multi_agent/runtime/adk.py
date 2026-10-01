from dataclasses import dataclass
from typing import Any, Awaitable, Callable

from google.adk.agents import Agent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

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

For every domain request:
1. Require a valid shared TaskContract.
2. Select only an explicitly registered and eligible agent capability.
3. Delegate through delegate_to_registered_agent.
4. Return the specialist's ResultContract without inventing evidence.
5. Preserve approval, abstention, and unresolved-risk requirements.

If no eligible agent or sufficient evidence exists, abstain or report the
blocking condition. Never grant authority, approve a waiver, mutate a design,
or declare engineering or tapeout closure.
""".strip()

AgentTool = Callable[
    [str, dict[str, Any]],
    Awaitable[dict[str, Any]],
]
PlanTool = Callable[[dict[str, Any]], Awaitable[dict[str, Any]]]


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
            object, including its validated specialist result when available.
        """
        task_contract = TaskContract.model_validate(task)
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
            JSON-compatible object.
        """
        orchestration_plan = OrchestrationPlan.model_validate(plan)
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
