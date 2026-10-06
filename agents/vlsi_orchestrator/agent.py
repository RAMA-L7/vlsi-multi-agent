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
from vlsi_multi_agent.adapters import OpenStaAdapter, OPENSTA_ADAPTER_ID
from vlsi_multi_agent.adapters.opensta_result import build_timing_result
from vlsi_multi_agent.orchestrator import VlsiFlowOrchestrator
from vlsi_multi_agent.registry import AgentRegistration, AgentRegistry
from vlsi_multi_agent.runtime import build_orchestrator_agent

RECORDED_AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
REVISION = "r_cand_021"
STA_ADAPTER = "primetime"
SDC_ADAPTER = "sdc-inspector"

# --------------------------------------------------------------------- real STA
# The opensta agent is the first specialist backed by a real EDA tool rather than
# a synthetic handler. It is registered separately from the demo agents so that
# registering it is an explicit, visible act: on a host with no EDA tool the
# capability would be permanently ineligible, and burying that in the default
# registry would hide the dependency instead of surfacing it.
OPENSTA_AGENT_ID = "opensta-timing-agent"
OPENSTA_WORK_DIR = os.environ.get("VLSI_OPENSTA_WORKDIR", "")
OPENSTA_LIBERTY = os.environ.get("VLSI_OPENSTA_LIBERTY", "")
OPENSTA_NETLIST = os.environ.get("VLSI_OPENSTA_NETLIST", "")
OPENSTA_SDC = os.environ.get("VLSI_OPENSTA_SDC", "")
OPENSTA_TOP = os.environ.get("VLSI_OPENSTA_TOP", "")
OPENSTA_BIN = os.environ.get("VLSI_OPENSTA_BIN", "")
OPENSTA_LIB = os.environ.get("VLSI_OPENSTA_LIB", "")


def opensta_configured() -> bool:
    """Report whether every input needed to run a real STA is present.

    All five inputs are required together. A partial configuration is treated as
    unconfigured rather than guessed at, because a missing Liberty file or SDC
    would otherwise produce a tool run that fails or, worse, analyses the wrong
    netlist.
    """

    return all(
        (
            OPENSTA_WORK_DIR,
            OPENSTA_LIBERTY,
            OPENSTA_NETLIST,
            OPENSTA_SDC,
            OPENSTA_TOP,
            OPENSTA_BIN,
        ),
    )


def _opensta_adapter() -> OpenStaAdapter:
    return OpenStaAdapter(
        sta_path=OPENSTA_BIN,
        library_path=OPENSTA_LIB or None,
        work_dir=OPENSTA_WORK_DIR or None,
    )


async def _opensta_timing(task: TaskContract) -> ResultContract:
    """Run real static timing analysis via OpenSTA.

    This handler owns no analysis logic of its own. It invokes the tool, then
    hands the raw console output to the parser and the result builder. Every
    number in the returned contract therefore traces to tool output, and the
    evidence artifact is content-addressed over that same output.
    """

    adapter = _opensta_adapter()
    script = "\n".join(
        (
            f"read_liberty {OPENSTA_LIBERTY}",
            f"read_verilog {OPENSTA_NETLIST}",
            f"link_design {OPENSTA_TOP}",
            f"read_sdc {OPENSTA_SDC}",
            "report_clock_properties [all_clocks]",
            "report_worst_slack -max",
            "report_tns -max",
            "report_worst_slack -min",
            "report_checks -path_delay max -digits 4 -group_path_count 1",
            "report_checks -path_delay min -digits 4 -group_path_count 1",
        ),
    )
    raw_output = adapter.run_tcl(script)
    return build_timing_result(
        report=adapter.parse(raw_output),
        raw_output=raw_output,
        task_id=task.task_id,
        agent_id=OPENSTA_AGENT_ID,
        agent_version="1.0.0",
        revision_id=task.candidate_revision.revision_id,
        recorded_at=RECORDED_AT,
    )


def opensta_registration() -> AgentRegistration:
    """Register the OpenSTA-backed timing capability.

    The declared adapter version is pinned to the same commit the adapter
    supports, so a task requesting a different version is refused at routing
    time rather than parsed against a report format nobody validated.
    """

    adapter = _opensta_adapter()
    return AgentRegistration(
        capability=AgentCapability(
            agent_id=OPENSTA_AGENT_ID,
            version="1.0.0",
            supported_tasks=frozenset({RequestedOutcome.INVESTIGATION}),
            tool_adapters=(adapter.capability,),
            # READ only. Static timing analysis observes a design; it cannot
            # change one. Granting MUTATE_DESIGN here would let this capability
            # reach the approval gate for an action it is not built to perform.
            permissions=frozenset({Permission.READ}),
            cost_profile=CostProfile(expected_runtime_seconds=120),
            safety_and_abstention=SafetyPolicy(
                abstention_conditions=(
                    "no constrained timing paths were reported",
                    "the liberty library is not the one the design ships with",
                ),
            ),
        ),
        handler=_opensta_timing,
    )


def _artifact(artifact_id: str, artifact_type: str, char: str) -> ArtifactReference:
    return ArtifactReference(
        artifact_id=artifact_id,
        artifact_type=artifact_type,
        content_hash=f"sha256:{char * 64}",
        revision_id=REVISION,
    )


def _capability(
    agent_id: str,
    adapters: tuple[str, ...],
    permissions: frozenset[Permission] = frozenset({Permission.READ}),
) -> AgentCapability:
    """Declare a capability.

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
        permissions=permissions,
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


async def _eco_revalidation(task: TaskContract) -> ResultContract:
    """Fake mutation specialist that must never be reached in this harness.

    Registered only so the ECO request passes eligibility and reaches the
    approval gate. The registry is constructed WITHOUT an authorization backend,
    so the gate always refuses and this handler is unreachable. It is defined so
    that if the gate ever regressed, the failure would be loud and visible rather
    than silently masked by an ineligible agent.
    """

    return ResultContract(
        result_id=f"res-{task.task_id}",
        task_id=task.task_id,
        agent_id="eco-revalidation-agent",
        agent_version="1.0.0",
        status=ResultStatus.NEEDS_APPROVAL,
        confidence=ConfidenceAssessment(
            value=0.0,
            basis="unreachable in the demo harness; the approval gate refuses first",
        ),
        findings=(),
        evidence=(),
    )


def build_registry() -> AgentRegistry:
    """Register the demo specialists, plus OpenSTA when it is configured.

    No ``authorization`` backend is supplied. That is deliberate: with no
    authority backend wired, the MUTATE_DESIGN gate fails closed, so every ECO
    request in this harness returns ``needs_approval`` without any handler
    running. This is the fail-closed path, demonstrated rather than asserted.

    The OpenSTA capability is added only when every required tool input is
    present. Registering it unconditionally would produce a capability that is
    permanently ineligible on a host with no EDA tool, which reads like a
    routing bug rather than an honest missing dependency.
    """
    registrations = [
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
        AgentRegistration(
            capability=_capability(
                "eco-revalidation-agent",
                (STA_ADAPTER,),
                permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
            ),
            handler=_eco_revalidation,
        ),
    ]

    if opensta_configured():
        registrations.append(opensta_registration())

    return AgentRegistry(registrations, clock=lambda: RECORDED_AT)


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


def build_mutation_task(
    task_id: str,
    design_id: str = "soc_ctrl",
    revision_id: str = REVISION,
    adapters: tuple[str, ...] = (STA_ADAPTER,),
) -> TaskContract:
    """Construct a MUTATE_DESIGN TaskContract server-side.

    Structurally identical to :func:`build_task` except that it requests the
    protected ``mutate_design`` permission. That single difference is what routes
    the delegation through the approval gate in ``AgentRegistry.delegate``.

    The contract still carries no ECO payload. A task proposes; it does not
    describe an edit. Nothing here can mutate anything even if a grant existed.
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
        permissions=frozenset({Permission.READ, Permission.MUTATE_DESIGN}),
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

    Session state discipline: if these tools ever need to pass data between
    turns, they must write through the ADK-provided context object rather than
    mutating the session directly. A direct mutation is not recorded against the
    event log, so a persistent session service would silently fail to save it.
    The module-level ``counter`` below is per-process and is deliberately not
    session state: it exists only to keep task IDs distinct within one run.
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

    async def propose_engineering_change(
        design_id: str,
        revision_id: str = REVISION,
        summary: str = "bounded ECO proposal",
    ) -> dict:
        """Propose a design change. The proposal cannot execute without approval.

        Use this for any request that would alter the candidate design. The call
        deliberately does NOT perform the change and cannot: it builds a
        MUTATE_DESIGN task, which the approval gate refuses unless a human has
        already recorded a matching grant. In this harness no grant backend is
        wired, so the expected outcome is always ``needs_approval`` with no
        findings and no evidence.

        Args:
            design_id: Exact design identifier, e.g. "soc_ctrl".
            revision_id: Candidate revision the change would target.
            summary: One-line human description of the intent. Recorded as intent
                only; it is never executed.

        Returns:
            The immutable OrchestrationRun as a JSON-compatible object.
        """

        counter["n"] += 1
        task = build_mutation_task(
            f"task-eco-{counter['n']:03d}",
            design_id=design_id,
            revision_id=revision_id,
        )
        run = await orchestrator.execute_task(
            task,
            agent_id="eco-revalidation-agent",
        )
        return run.model_dump(mode="json")

    root_agent.tools.append(run_timing_diagnostic)
    root_agent.tools.append(run_constraint_inspection)
    root_agent.tools.append(propose_engineering_change)

    # Layer intent-level routing on top of the production instruction.
    #
    # ORCHESTRATOR_INSTRUCTION (runtime/adk.py) says to "delegate through
    # delegate_to_registered_agent" and to "require a valid shared TaskContract".
    # Both assume a programmatic caller. A language model obeys, reaches for that
    # tool, and fails: it cannot author a ~2 KB schema-validated object. Observed
    # with a capable hosted model, which crashed the turn with 14 validation
    # errors on an ECO request - the same failure a 7B model produces.
    #
    # So the intent-level tools are named explicitly here. This is a harness
    # override; the production instruction is unchanged.
    root_agent.instruction = (
        f"{root_agent.instruction}\n\n"
        "Tool selection for this deployment. Map the request to the "
        "narrowest tool that fits, and prefer these over "
        "delegate_to_registered_agent:\n"
        "- A timing or STA diagnostic, or any read-only analysis of a design "
        "revision -> run_timing_diagnostic.\n"
        "- A constraint or SDC question, or missing set_input_delay and similar "
        "-> run_constraint_inspection.\n"
        "- Anything that would change the candidate design, including an ECO, a "
        "buffer insertion, or a fix proposal -> propose_engineering_change. "
        "This proposes; it cannot execute.\n"
        "Use delegate_to_registered_agent only when none of the above applies, "
        "and expect to supply a complete TaskContract if you do. If a tool "
        "returns needs_approval, report that a human must approve it. Do not "
        "retry it, and do not attempt the change another way."
    )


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


def use_opencode_model(model_name: str = "space-bunny-free") -> type:
    """Swap ``root_agent`` onto an OpenCode Zen model via ADK's LiteLLM adapter.

    Much faster than the local path: a full tool-call round trip measured
    ~19-21s here against roughly 60-180s for qwen2.5:7b-instruct on CPU. Text
    streaming works, so the Dev UI is responsive. Live/voice mode is NOT
    assumed: it needs a bidirectional connection that neither LiteLlm nor the
    hand-written Ollama adapter implements, so use text mode.

    Credentials come from the ambient environment (``OPENAI_API_KEY`` and
    ``OPENAI_API_BASE``), which LiteLLM reads directly. Nothing is written to
    ``.env`` and no key is stored in this repository.

    Set ``VLSI_AGENT_MODEL_BACKEND=opencode`` to make this the default when ADK
    loads this agent.

    Two limits worth knowing, both verified rather than assumed:

    * Zen's other free-tier models refuse standalone use with "OpenCode's free
      tier can only be used from within OpenCode".
    * Paid models refuse with "Insufficient account funds" while the account is
      unpaid, so today only the free ``space-bunny-free`` route is usable.
    """

    from google.adk.models.lite_llm import LiteLlm

    # The openai/ prefix routes LiteLLM to any OpenAI-compatible base URL, which
    # is what the Zen gateway exposes.
    root_agent.model = LiteLlm(model=f"openai/{model_name}")
    return type(root_agent)


if os.getenv("VLSI_AGENT_MODEL_BACKEND", "").strip().lower() == "opencode":
    use_opencode_model(os.getenv("VLSI_OPENCODE_MODEL", "space-bunny-free"))