"""
WEFT Orchestration — State Schema for LangGraph.

The LangGraph StateGraph passes a ``MissionState`` between nodes.
State fields are kept JSON-serialisable (no dataclasses / custom
objects) so the graph can deep-copy between steps.
"""

from typing import Any, Optional, TypedDict


class MissionState(TypedDict):
    """State propagated through the WEFT LangGraph mission lifecycle.

    Flow::

        plan_mission → execute_tasks → aggregate_evidence → generate_summary

    The ``mission`` dict holds all mission + task state.  ``events``
    accumulates structured lifecycle events for persistence and SSE.
    """

    mission: dict
    """The mission object — see :func:`orchestration.mission.new_mission`.

    Contains:
        mission_id, objective, status, tasks (list[dict]),
        evidence, summary, confidence, error, work_dir,
        created_at, updated_at, completed_at
    """

    events: list[dict]
    """Accumulated lifecycle events.

    Each event is a dict with: event_id, event_type, mission_id,
    timestamp, data.  Flushed to ``mission_events`` table at
    mission completion.
    """

    status: str
    """Top-level shorthand.  Mirrors ``mission.status`` for convenience."""

    error: Optional[str]
    """Non-nil when the mission has failed."""


def new_mission_state(mission: dict) -> MissionState:
    """Factory: create a fresh MissionState from a mission dict."""
    return MissionState(
        mission=mission,
        events=[],
        status=mission.get("status", "created"),
        error=None,
    )
