"""ADK entry point exposing the VLSI Flow Orchestrator as ``root_agent``.

This module wires the *existing production* orchestrator into Google ADK. It
adds no new architecture: it constructs an AgentRegistry with demo specialists
and calls the production ``build_orchestrator_agent`` factory.

The specialists here are FAKE handlers. There is no real EDA adapter in this
repository yet, so they return deterministic synthetic results. They exist so
the delegation, provenance, and approval paths are observable in the ADK Dev UI.

Run with:
    .venv\\Scripts\\adk.exe run  vlsi_orchestrator
    .venv\\Scripts\\adk.exe web --port 8000
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from vlsi_multi_agent.contracts import (
    AgentCapability,
    ApprovedTool,
    ArtifactReference,
    ConfidenceAssessment,
    CostProfile,
    DesignRevision,
    EvidenceReference,
    Finding,
    ResultContract,
    ResultStatus,
    SafetyPolicy,
    TaskContract,
)
from vlsi_multi_agent.contracts.capability import ToolAdapterCapability
from vlsi_multi_agent.contracts.enums import (
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.orchestrator import VlsiFlowOrchestrator
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry
from vlsi_multi_agent.runtime import build_orchestrator_agent

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
REVISION = "r_cand_021"
STA_ADAPTER = "primetime"
SDC_ADAPTER = "sdc-inspector"


def _artifact(artifact_id: str, artifact_type: str, char: str) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=artifact_id,
        artifact_type=artifact_type,
        content_hash=f"sha256:{char * 64}",
        revision_id=REVISION,
    )


def _capability(agent_id: str, adapters: tuple[str, ...]) -> AgentCapability:
    """Declare a READ-only diagnostic capability.

    ``required_artifacts`` is intentionally empty. A small local model authoring
    the full TaskContract often omits ``available_artifacts``, and requiring them
    would make every local run fail eligibility for a reason unrelated to the
    boundary under test. Production capabilities should declare their real
    requirements.
    """
    return AgentCapability(
        agent_id=agent_id,
        version="1.0.0",
        supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
        required_artifacts=(),
        tool_adapters=tuple(
            ToolAdapterCapability(adapter_id=adapter, supported_versions=("1.0.0",))
            for adapter in adapters
        ),
        permissions=frozenset({Permission.READ}),
        cost_profile=CostProfile(expected_runtime_seconds=120),
        safety_and_abstention=SafetyPolicy(),
    )


async def _sta_diagnostic(task: TaskContract) -> ResultContract:
    """Fake STA diagnostic specialist.

    NOTE ON REPRESENTATION LIMITS: the competing hypotheses H1/H2/H3 are emitted
    as three Findings. Finding REQUIRES non-empty evidence_ids, so an *unproven*
    hypothesis cannot be represented in the current domain model. Distinguishing
    "supported" from "rejected" currently relies on rank and prose, not on the
    type system.
    """
    sta = _artifact("sta-tim-001", "timing-report", "a")
    sdc = _artifact("sdc-io-001", "constraint-file", "b")
    return ResultContract(
        result_id=f"res-{task.task_id}",
        task_id=task.task_id,
        agent_id="sta-diagnostic-agent",
        agent_version="1.0.0",
        status=ResultStatus.COMPLETED,
        confidence=ConfidenceAssessment(
            value=0.9,
            basis="Deterministic synthetic STA + SDC inspection (no real EDA tool).",
            limitations=("Simulated data. No PrimeTime run was performed.",),
        ),
        findings=(
            Finding(
                finding_id="F-H1-missing-input-delay",
                summary=(
                    "SUPPORTED H1: 6 io_ctrl input ports have no "
                    "set_input_delay; required time is understated"
                ),
                rank=1,
                evidence_ids=("ev-sdc-inspect",),
            ),
            Finding(
                finding_id="F-H2-clock-association",
                summary=(
                    "REJECTED H2: launch and capture clocks are both core_clk"
                ),
                rank=2,
                evidence_ids=("ev-sta-detail",),
            ),
            Finding(
                finding_id="F-H3-logic-depth",
                summary=(
                    "UNSUPPORTED H3: internal reg-to-reg paths in io_ctrl pass"
                ),
                rank=3,
                evidence_ids=("ev-sta-detail",),
            ),
        ),
        evidence=(
            EvidenceReference(
                evidence_id="ev-sta-detail",
                artifact=sta,
                producer=STA_ADAPTER,
                producer_version="1.0.0",
                recorded_at=RECORDED_AT,
            ),
            EvidenceReference(
                evidence_id="ev-sdc-inspect",
                artifact=sdc,
                producer=SDC_ADAPTER,
                producer_version="1.0.0",
                recorded_at=RECORDED_AT,
            ),
        ),
    )


async def _sdc_inspector(task: TaskContract) -> ResultContract:
    """Fake SDC constraint inspector."""
    sdc = _artifact("sdc-io-001", "constraint-file", "b")
    return ResultContract(
        result_id=f"res-{task.task_id}-sdc",
        task_id=task.task_id,
        agent_id="sdc-inspector-agent",
        agent_version="1.0.0",
        status=ResultStatus.COMPLETED,
        confidence=ConfidenceAssessment(
            value=0.95,
            basis="Deterministic synthetic constraint inspection.",
            limitations=("Simulated data.",),
        ),
        findings=(
            Finding(
                finding_id="F-SDC-1",
                summary=(
                    "No set_input_delay found on io_ctrl input ports; "
                    "tool default is being applied"
                ),
                rank=1,
                evidence_ids=("ev-sdc-scan",),
            ),
        ),
        evidence=(
            EvidenceReference(
                evidence_id="ev-sdc-scan",
                artifact=sdc,
                producer=SDC_ADAPTER,
                producer_version="1.0.0",
                recorded_at=RECORDED_AT,
            ),
        ),
    )


def build_registry() -> AgentRegistry:
    """Register the demo diagnostic specialists."""
    return AgentRegistry(
        [
            AgentRegistration(
                capability=_capability(
                    "sta-diagnostic-agent", (STA_ADAPTER, SDC_ADAPTER)
                ),
                handler=_sta_diagnostic,
            ),
            AgentRegistration(
                capability=_capability("sdc-inspector-agent", (SDC_ADAPTER,)),
                handler=_sdc_inspector,
            ),
        ],
        clock=lambda: RECORDED_AT,
    )


def build_task(
    task_id: str,
    design_id: str = "soc_ctrl",
    revision_id: str = REVISION,
    adapters: tuple[str, ...] = (STA_ADAPTER, SDC_ADAPTER),
) -> TaskContract:
    """Construct a valid READ-only investigation TaskContract server-side.

    The LLM must NOT hand-author this object. A ~2 KB schema-validated contract
    is beyond a small local model, and an invented contract is a correctness
    hazard: it either fails validation or, worse, encodes assumptions nobody
    made. The contract is therefore derived deterministically here and the model
    only supplies intent.

    ``adapters`` must match the target capability exactly. Declaring a tool the
    capability does not support is a real eligibility failure, not a technicality.
    """

    sta = _artifact("sta-tim-001", "timing-report", "a")
    sdc = _artifact("sdc-io-001", "constraint-file", "b")
    artifacts = (sta, sdc)
    return TaskContract(
        task_id=task_id,
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id=design_id,
        baseline_revision=DesignRevision(
            revision_id="r_base_020",
            artifacts=artifacts,
        ),
        candidate_revision=DesignRevision(
            revision_id=revision_id,
            artifacts=artifacts,
        ),
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=artifacts,
        approved_tools=tuple(
            ApprovedTool(adapter_id=adapter, version="1.0.0")
            for adapter in adapters
        ),
        permissions=frozenset({Permission.READ}),
    )


def sample_task(task_id: str = "task-adk-demo-001") -> dict:
    """A READ-only investigation task accepted by the demo specialists."""
    sta = _artifact("sta-tim-001", "timing-report", "a")
    sdc = _artifact("sdc-io-001", "constraint-file", "b")
    artifacts = (sta, sdc)
    contract = TaskContract(
        task_id=task_id,
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="soc_ctrl",
        baseline_revision=DesignRevision(
            revision_id="r_base_020",
            artifacts=artifacts,
        ),
        candidate_revision=DesignRevision(
            revision_id=REVISION,
            artifacts=artifacts,
        ),
        requested_outcome=RequestedOutcome.INVESTIGATION,
        available_artifacts=artifacts,
        approved_tools=(
            ApprovedTool(adapter_id=STA_ADAPTER, version="1.0.0"),
            ApprovedTool(adapter_id=SDC_ADAPTER, version="1.0.0"),
        ),
        permissions=frozenset({Permission.READ}),
    )
    return contract.model_dump(mode="json")


# The ADK loader requires a module-level ``root_agent``.
root_agent = build_orchestrator_agent(build_registry())


def add_intent_level_tools() -> None:
    """Give the model intent-sized arguments instead of a full TaskContract.

    ``delegate_to_registered_agent`` demands the model author a ~2 KB
    schema-validated object. Small models invent one rather than copy it, which
    produces a contract nobody validated. These tools accept only intent and
    build the contract deterministically server-side.

    Every call still routes through VlsiFlowOrchestrator -> AgentRegistry, so
    eligibility, provenance, and the MUTATE_DESIGN approval gate are unchanged.
    Nothing here bypasses the governance kernel.

    These are ``async def`` because ADK invokes tools from inside a running
    event loop; a sync tool calling ``asyncio.run()`` raises
    "asyncio.run() cannot be called from a running event loop".
    """

    orchestrator = VlsiFlowOrchestrator(build_registry())
    counter = {"n": 0}

    async def run_timing_diagnostic(
        design_id: str,
        revision_id: str = REVISION,
    ) -> dict:
        """Run a read-only timing diagnostic for a design and revision.

        Args:
            design_id: Exact design identifier, e.g. "soc_ctrl".
            revision_id: Candidate revision to analyse.

        Returns:
            The immutable OrchestrationRun as a JSON-compatible object.
        """

        counter["n"] += 1
        task = build_task(
            f"task-timing-{counter['n']:03d}",
            design_id=design_id,
            revision_id=revision_id,
        )
        run = await orchestrator.execute_task(
            task,
            agent_id="sta-diagnostic-agent",
        )
        return run.model_dump(mode="json")

    async def run_constraint_inspection(
        design_id: str,
        revision_id: str = REVISION,
    ) -> dict:
        """Inspect timing constraints for a design and revision.

        Args:
            design_id: Exact design identifier, e.g. "soc_ctrl".
            revision_id: Candidate revision to inspect.

        Returns:
            The immutable OrchestrationRun as a JSON-compatible object.
        """

        counter["n"] += 1
        task = build_task(
            f"task-constraint-{counter['n']:03d}",
            design_id=design_id,
            revision_id=revision_id,
            adapters=(SDC_ADAPTER,),
        )
        run = await orchestrator.execute_task(
            task,
            agent_id="sdc-inspector-agent",
        )
        return run.model_dump(mode="json")

    root_agent.tools.append(run_timing_diagnostic)
    root_agent.tools.append(run_constraint_inspection)


add_intent_level_tools()


def use_local_model(
    model_name: str = "qwen2.5:7b-instruct",
) -> type:
    """Swap ``root_agent`` onto a local Ollama model, avoiding cloud quota.

    Set ``VLSI_AGENT_MODEL_BACKEND=ollama`` (in .env or the environment) to make
    this the default when ADK loads this agent.
    """

    from .ollama_llm import OllamaLlm

    root_agent.model = OllamaLlm(model=model_name)
    return type(root_agent)


if os.getenv("VLSI_AGENT_MODEL_BACKEND", "").strip().lower() == "ollama":
    use_local_model(os.getenv("VLSI_LOCAL_MODEL", "qwen2.5:7b-instruct"))