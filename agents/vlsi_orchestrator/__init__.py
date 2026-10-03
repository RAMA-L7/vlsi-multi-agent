"""ADK-discoverable package for the VLSI flow orchestrator.

ADK's agent loader looks for a module-level ``root_agent`` in
``agents/vlsi_orchestrator/agent.py``. See
google.adk.cli.utils.agent_loader for the search order.
"""

from . import agent  # noqa: F401

__all__ = ["agent"]