"""
WEFT Orchestration — LangGraph-based mission lifecycle engine.

Public API::

    run_mission(goal)          — execute a goal through the mission lifecycle
    get_registry()             — access the Worker Registry (health, capabilities)
    ensure_default_workers()   — register built-in workers

    # Persistence
    init_mission_schema()
    save_mission(mission)
    load_mission(mission_id)
    list_missions(limit, status)

    # Mission helpers
    new_mission(...)
    new_task(...)
"""

from orchestration.graph import get_compiled_app, run_mission
from orchestration.mission import new_mission, new_task
from orchestration.persistence import (
    delete_mission,
    get_mission_stats,
    init_mission_schema,
    list_events,
    list_missions,
    load_mission,
    save_event,
    save_mission,
)
from orchestration.schemas import MissionState, new_mission_state
from orchestration.worker_registry import ensure_default_workers, get_registry

__all__ = [
    "run_mission",
    "get_compiled_app",
    "get_registry",
    "ensure_default_workers",
    "MissionState",
    "new_mission_state",
    "new_mission",
    "new_task",
    "init_mission_schema",
    "save_mission",
    "load_mission",
    "list_missions",
    "delete_mission",
    "save_event",
    "list_events",
    "get_mission_stats",
]
