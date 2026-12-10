"""
WEFT Orchestration Events — structured event emission.

Every lifecycle transition in a Mission produces a structured event.
Events are accumulated in the LangGraph state and can drive SSE
projections in a future phase.
"""

import uuid
from datetime import datetime, timezone
from typing import Any, Optional

# ── Event types ─────────────────────────────────────────────────────────

MISSION_CREATED = "mission.created"
MISSION_PLANNING = "mission.planning"
MISSION_STARTED = "mission.started"
MISSION_COMPLETED = "mission.completed"
MISSION_FAILED = "mission.failed"
MISSION_CANCELLED = "mission.cancelled"

TASK_STARTED = "task.started"
TASK_COMPLETED = "task.completed"
TASK_FAILED = "task.failed"
TASK_RETRYING = "task.retrying"
TASK_SKIPPED = "task.skipped"

EVIDENCE_AGGREGATED = "evidence.aggregated"
SUMMARY_GENERATED = "summary.generated"
CONFIDENCE_CALCULATED = "confidence.calculated"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_event(
    event_type: str,
    mission_id: str,
    data: Optional[dict] = None,
) -> dict:
    """Create a structured orchestration event dict."""
    return {
        "event_id": f"evt-{uuid.uuid4().hex[:12]}",
        "event_type": event_type,
        "mission_id": mission_id,
        "timestamp": _now(),
        "data": data or {},
    }


def emit(events: list[dict], event_type: str, mission_id: str,
         data: Optional[dict] = None) -> list[dict]:
    """Append a new event to *events* and return the updated list."""
    events.append(new_event(event_type, mission_id, data))
    return events
