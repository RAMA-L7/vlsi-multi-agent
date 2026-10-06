from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from ..contracts.capability import AgentCapability, ToolAdapterCapability


class AdapterInvocationError(RuntimeError):
    """Raised when a tool cannot be run or returns unusable output.

    This is deliberately distinct from a contract violation. A missing binary or
    an unreadable Liberty file is an environment problem, and reporting it as a
    malformed contract would send the reader looking in the wrong place.
    """


@dataclass(frozen=True, slots=True)
class AdapterObservation:
    """What a tool reported, before any judgement is layered on top.

    An observation is a fact extracted from tool output. It is not a finding and
    it does not assert that the design is good or bad. Interpretation belongs to
    the specialist that consumes these, which keeps the numeric facts auditable
    independently of any conclusion drawn from them.
    """

    adapter_id: str
    tool_version: str
    summary: str
    measurements: tuple[tuple[str, str], ...] = ()
    details: tuple[str, ...] = ()


@runtime_checkable
class ToolAdapter(Protocol):
    """The boundary every EDA tool integration must present.

    Implementing this is what allows one agent capability to run against
    OpenSTA today and against a commercial tool later. The specialist never
    learns which tool produced the observation, because
    :class:`AdapterObservation` names the adapter rather than leaking the tool's
    own report format into the contracts.
    """

    capability: ToolAdapterCapability

    def supported_agent_outcomes(self) -> tuple[str, ...]:
        """Return the requested outcomes this adapter can inform."""

    def available(self) -> bool:
        """Report whether the underlying tool is usable on this host.

        An adapter whose tool is absent must say so rather than fail on use, so
        that routing can exclude it deterministically before any task is bound to
        it. This is what allows the registry to keep working on a machine that
        has no EDA tools at all.
        """

    def invoke(self, **kwargs: str) -> AdapterObservation:
        """Run the tool and return what it reported.

        Raises :class:`AdapterInvocationError` if the tool cannot be run or its
        output cannot be understood. It must never raise a contract error: this
        layer knows nothing about ``TaskContract``.
        """


def require_adapter_supported(
    capability: AgentCapability,
    adapter_id: str,
) -> ToolAdapterCapability:
    """Return the capability's declaration of ``adapter_id``.

    Raises ``KeyError`` when the capability does not declare the adapter, which
    catches the mistake of writing a handler for a tool the capability never
    claimed. Claiming an adapter in a capability is what makes it eligible for a
    task's approved tools, so an undeclared adapter would fail routing anyway;
    failing loudly at construction localises the error to the mistake.
    """

    for adapter in capability.tool_adapters:
        if adapter.adapter_id == adapter_id:
            return adapter
    raise KeyError(
        f"capability {capability.agent_id} does not declare adapter {adapter_id}",
    )