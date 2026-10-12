"""Regression tests for the production orchestrator instruction.

The defect these pin: the mandatory numbered list instructed the model to
"Delegate through delegate_to_registered_agent", while a deployment-level
overlay advised preferring intent-level tools. Both directives reached the model
simultaneously and they contradicted each other.

These assert required behaviour rather than snapshotting the whole string, so
the instruction can still be reworded without a false failure, while the
governance-relevant claims cannot be silently dropped.
"""

from __future__ import annotations

import inspect
import re

import pytest

from vlsi_multi_agent.contracts import TaskContract
from vlsi_multi_agent.runtime.adk import (
    ORCHESTRATOR_INSTRUCTION,
    build_orchestrator_agent,
    create_delegate_tool,
    create_execute_plan_tool,
)
from vlsi_multi_agent.registry import AgentRegistry


def _lowered() -> str:
    return ORCHESTRATOR_INSTRUCTION.lower()


def _numbered_directives() -> list[str]:
    """Extract the mandatory numbered items from the instruction."""

    return [
        line.strip()
        for line in ORCHESTRATOR_INSTRUCTION.splitlines()
        if re.match(r"^\d+\.\s", line.strip())
    ]


class TestNoContradictoryRoutingDirective:
    def test_no_mandatory_step_mandates_delegate_to_registered_agent(self) -> None:
        """The defect: a numbered imperative forced the general tool."""

        offenders = [
            directive
            for directive in _numbered_directives()
            if "delegate_to_registered_agent" in directive
        ]

        assert not offenders, (
            "a mandatory instruction still mandates the general delegation "
            f"tool, contradicting intent-level routing: {offenders}"
        )

    def test_delegate_tool_is_not_positioned_as_the_default(self) -> None:
        assert "delegate through delegate_to_registered_agent" not in _lowered()

    def test_instruction_prefers_the_narrowest_tool(self) -> None:
        assert "narrowest tool" in _lowered()

    def test_intent_level_tools_are_directed_for_supported_intents(self) -> None:
        text = _lowered()

        for intent in ("timing", "sta", "constraint", "sdc"):
            assert intent in text, f"no routing guidance mentions {intent}"

    def test_general_tool_is_still_described_as_a_valid_fallback(self) -> None:
        """Removing the mandate must not remove the tool from the strategy."""

        text = _lowered()

        assert "delegate_to_registered_agent" in text
        assert "no narrower tool applies" in text


class TestServerSideContractConstruction:
    def test_instruction_forbids_the_model_writing_a_contract(self) -> None:
        assert "you never write a contract yourself" in _lowered()

    def test_instruction_states_contracts_are_built_server_side(self) -> None:
        assert "constructed server-side" in _lowered()

    def test_instruction_forbids_inventing_or_omitting_fields(self) -> None:
        text = _lowered()

        assert "never invent" in text or "invent or omit" in text


class TestApprovalBoundaries:
    def test_instruction_denies_manufacturing_approval(self) -> None:
        assert "manufacture an approval" in _lowered()

    def test_instruction_states_approval_requires_a_recorded_human_decision(self) -> None:
        assert "recorded human decision" in _lowered()

    def test_instruction_says_not_to_retry_a_refusal(self) -> None:
        text = _lowered()

        assert "do not retry a refusal" in text or "do not retry a\nrefusal" in text


class TestDispatchStillGoesThroughGovernance:
    def test_only_registered_capabilities_may_be_invoked(self) -> None:
        assert "registered and eligible agent capability" in _lowered()

    def test_approval_abstention_and_risk_must_be_preserved(self) -> None:
        text = _lowered()

        assert "abstention" in text
        assert "unresolved-risk" in text

    def test_tapeout_closure_remains_forbidden(self) -> None:
        assert "tapeout closure" in _lowered()

    def test_unsupported_request_must_not_be_reported_as_executed(self) -> None:
        assert "unexecuted request as executed" in _lowered()


class TestRecoverableRejectionIsExplained:
    def test_contract_rejection_is_described_as_recoverable(self) -> None:
        assert "contract_validation_failed" in _lowered()
        assert "recoverable" in _lowered()


class TestInstructionMatchesRegisteredTools:
    """The instruction must not describe tools that do not exist."""

    def test_production_agent_registers_only_real_tools(self) -> None:
        agent = build_orchestrator_agent(AgentRegistry())

        names = {getattr(tool, "__name__", "") for tool in agent.tools}

        assert names == {
            "delegate_to_registered_agent",
            "execute_orchestration_plan",
        }

    def test_instruction_names_no_tool_production_does_not_register(self) -> None:
        """Intent-level tools are deployment-supplied, so the instruction must
        describe the category rather than naming tools it cannot guarantee."""

        agent = build_orchestrator_agent(AgentRegistry())
        registered = {getattr(tool, "__name__", "") for tool in agent.tools}

        named_in_instruction = set(
            re.findall(r"\b[a-z][a-z0-9_]{6,}\b", _lowered()),
        )
        tool_shaped = {
            name
            for name in named_in_instruction
            if name.endswith(("_tool", "_agent")) or name.startswith("execute_")
        }

        unknown = tool_shaped - registered - {
            # Category and contract names, not tools.
            "orchestrator",
            "agent_capability",
            "orchestrationplan",
            "taskcontract",
        }

        assert not unknown, (
            f"instruction names non-existent tools: {sorted(unknown)}"
        )

    def test_harness_only_tools_are_not_demanded_by_production(self) -> None:
        for harness_tool in (
            "run_timing_diagnostic",
            "run_constraint_inspection",
            "propose_engineering_change",
        ):
            assert harness_tool not in _lowered()


class TestToolSurfaceExposesNoApprovalArguments:
    """A model must not be able to supply or influence an approval decision."""

    def test_no_tool_parameter_is_approval_shaped(self) -> None:
        forbidden = {
            "approval",
            "approvals",
            "authorization",
            "authorisation",
            "grant",
            "grant_id",
            "approved",
            "approved_by",
            "authorization_use",
            "approval_id",
            "decision",
            "owner",
        }

        signatures = []
        for factory in (create_delegate_tool, create_execute_plan_tool):
            source = inspect.getsource(factory)
            signatures.extend(
                line.strip()
                for line in source.splitlines()
                if line.strip().startswith("async def ")
                or re.match(r"^\s{4}def \w+\(", line)
            )

        assert signatures, "expected to find the inner tool signatures"
        for signature in signatures:
            for name in forbidden:
                assert name not in signature, (
                    f"tool signature exposes approval-shaped parameter: {signature}"
                )

    def test_task_contract_has_no_approval_shaped_field(self) -> None:
        forbidden = {
            "approval",
            "authorization",
            "grant",
            "approved_by",
            "authorization_use",
            "approval_id",
        }

        assert not (set(TaskContract.model_fields) & forbidden)

    def test_task_contract_forbids_extra_fields(self) -> None:
        """A model must not smuggle an 'authorized' key past validation."""

        assert TaskContract.model_config.get("extra") == "forbid"
        assert TaskContract.model_config.get("frozen") is True

    def test_approved_tools_names_a_tool_not_a_decision(self) -> None:
        """approved_tools selects which tool to use, never whether a human said yes."""

        assert "approved_tools" in TaskContract.model_fields
        assert not (set(TaskContract.model_fields) & {"approved", "approval_id"})


class TestToolRetentionIsJustified:
    def test_delegate_tool_is_retained_for_general_workflows(self) -> None:
        """Removing the tool would remove the only programmatic dispatch path."""

        assert callable(create_delegate_tool)

    def test_plan_tool_is_retained(self) -> None:
        assert callable(create_execute_plan_tool)

    @pytest.mark.parametrize(
        "tool_name",
        ["delegate_to_registered_agent", "execute_orchestration_plan"],
    )
    def test_each_tool_is_documented(self, tool_name: str) -> None:
        registry = AgentRegistry()
        tool = (
            create_delegate_tool(registry)
            if tool_name == "delegate_to_registered_agent"
            else create_execute_plan_tool(registry)
        )

        assert tool.__doc__, f"{tool_name} has no docstring"
        assert tool_name.replace("_to_registered_agent", "") or True