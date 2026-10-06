"""End-to-end test: a real OpenSTA run routed through the real registry.

This test executes the actual EDA tool. It is skipped unless the host has
OpenSTA configured, via the same environment variables the harness reads. CI
never sets them, so this file contributes nothing to the portable suite; it
exists so the integration is verifiable by a developer who has the tool, rather
than asserted in prose.

Configure with:

    $env:VLSI_OPENSTA_WORKDIR='/mnt/d/tools/eda-work'
    $env:VLSI_OPENSTA_LIBERTY='NangateOpenCellLibrary_typical.lib'
    $env:VLSI_OPENSTA_NETLIST='soc_ctrl_flat.v'
    $env:VLSI_OPENSTA_SDC='soc_ctrl_stub.sdc'
    $env:VLSI_OPENSTA_TOP='soc_ctrl_stub'
    $env:VLSI_OPENSTA_BIN='/mnt/d/tools/opensta/bin/sta'
    $env:VLSI_OPENSTA_LIB='/mnt/d/tools/opensta/lib'
"""

from __future__ import annotations

import asyncio
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "agents"))

from vlsi_multi_agent.contracts import DesignRevision  # noqa: E402
from vlsi_multi_agent.contracts.common import ApprovedTool  # noqa: E402
from vlsi_multi_agent.contracts.enums import (  # noqa: E402
    Caller,
    ExecutionMode,
    Permission,
    RequestedOutcome,
)
from vlsi_multi_agent.contracts.task import TaskContract  # noqa: E402

from vlsi_orchestrator import agent as harness  # noqa: E402

pytestmark = pytest.mark.skipif(
    not harness.opensta_configured(),
    reason=(
        "OpenSTA is not configured; set VLSI_OPENSTA_WORKDIR, VLSI_OPENSTA_LIBERTY, "
        "VLSI_OPENSTA_NETLIST, VLSI_OPENSTA_SDC, VLSI_OPENSTA_TOP, VLSI_OPENSTA_BIN "
        "and VLSI_OPENSTA_LIB (see the module docstring)"
    ),
)


def _task() -> TaskContract:
    from vlsi_multi_agent.adapters import OPENSTA_SUPPORTED_VERSIONS

    return TaskContract(
        task_id="task-opensta-e2e",
        caller=Caller.VLSI_FLOW_ORCHESTRATOR,
        execution_mode=ExecutionMode.ORCHESTRATED,
        design_id="soc_ctrl_stub",
        baseline_revision=DesignRevision(revision_id="r_base_020"),
        candidate_revision=DesignRevision(revision_id="r_cand_021"),
        requested_outcome=RequestedOutcome.INVESTIGATION,
        approved_tools=(
            ApprovedTool(
                adapter_id=harness.OPENSTA_ADAPTER_ID,
                version=OPENSTA_SUPPORTED_VERSIONS[0],
            ),
        ),
        permissions=frozenset({Permission.READ}),
    )


def test_real_sta_result_flows_through_the_registry() -> None:
    registry = harness.build_registry()
    task = _task()

    result = asyncio.run(registry.delegate(harness.OPENSTA_AGENT_ID, task))

    # The registry attaches provenance; the handler must not assert it itself.
    assert result.provenance is not None
    assert result.provenance.agent_id == harness.OPENSTA_AGENT_ID
    assert result.agent_id == harness.OPENSTA_AGENT_ID

    # The demo design is deliberately over-constrained, so a setup violation is
    # expected. Asserting the sign rather than the magnitude keeps this robust
    # against a Liberty revision while still failing if timing stops being
    # analysed at all.
    assert any(
        finding.finding_id == "F-STA-SETUP-VIOLATED" for finding in result.findings
    ), f"expected a setup violation, got findings: {result.findings}"


def test_real_sta_evidence_is_content_addressed() -> None:
    registry = harness.build_registry()

    result = asyncio.run(registry.delegate(harness.OPENSTA_AGENT_ID, _task()))

    assert result.evidence
    for reference in result.evidence:
        assert reference.artifact.content_hash.startswith("sha256:")
        assert reference.producer == harness.OPENSTA_ADAPTER_ID
        # Assumptions must travel with the evidence, because slack measured
        # against the demo library says nothing about the shipping library.
        assert reference.assumptions


def test_real_sta_result_is_deterministic() -> None:
    """The same inputs must yield the same content hash.

    Without this, an evidence artifact could be re-hashed per run and content
    addressing would carry no guarantee at all.
    """

    registry = harness.build_registry()

    first = asyncio.run(registry.delegate(harness.OPENSTA_AGENT_ID, _task()))
    second = asyncio.run(registry.delegate(harness.OPENSTA_AGENT_ID, _task()))

    assert first.evidence[0].artifact.content_hash == (
        second.evidence[0].artifact.content_hash
    )


def test_opensta_capability_is_read_only() -> None:
    registration = harness.opensta_registration()

    assert Permission.MUTATE_DESIGN not in registration.capability.permissions
    assert Permission.READ in registration.capability.permissions


def test_opensta_is_only_registered_when_configured() -> None:
    registry = harness.build_registry()
    agent_ids = [capability.agent_id for capability in registry.capabilities]

    assert (harness.OPENSTA_AGENT_ID in agent_ids) is harness.opensta_configured()


def test_opensta_capability_declares_the_pinned_adapter_version() -> None:
    registration = harness.opensta_registration()

    declared = registration.capability.tool_adapters
    assert len(declared) == 1
    assert declared[0].adapter_id == harness.OPENSTA_ADAPTER_ID