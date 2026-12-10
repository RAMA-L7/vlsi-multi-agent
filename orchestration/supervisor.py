"""
WEFT Supervisor — mission planner node.

The Supervisor analyses an incoming goal and produces an execution
**plan**: a set of tasks with dependency edges targeting registered
workers.

Planning is deterministic (no LLM):

  1. If the goal specifies ``worker_id`` — single-task plan.
  2. If it specifies ``worker_ids`` (plural) — multi-task plan,
     all independent (parallel).
  3. Explicit ``tasks`` list in the goal is passed through as-is.
  4. Otherwise, ask the registry to discover capable workers.

Every task gets per-task timeout and retry budget from the registry's
capability metadata or the goal's ``resource_budget``.
"""

from typing import Any, Optional

from orchestration.mission import (
    MISSION_STATUS_PLANNING,
    MISSION_STATUS_FAILED,
    TASK_STATUS_PENDING,
    add_task,
    new_task,
    transition_mission,
)
from orchestration.events import emit as _emit
from orchestration.events import (
    MISSION_PLANNING,
    MISSION_FAILED,
    TASK_SKIPPED,
)
from orchestration.schemas import MissionState
from orchestration.worker_registry import get_registry


def plan_mission_node(state: MissionState) -> dict:
    """LangGraph node: translate the goal into a task plan.

    Reads ``state["mission"]`` and populates its ``tasks`` list.
    Returns state updates (mutations applied via LangGraph reducer).
    """
    mission: dict = state["mission"]
    goal: dict = state.get("goal", mission.get("_goal", {}))
    registry = get_registry()
    events: list = state.get("events", [])

    transition_mission(mission, MISSION_STATUS_PLANNING)
    _emit(events, MISSION_PLANNING, mission["mission_id"],
          {"goal_keys": list(goal.keys())})

    # ── Strategy 1: explicit tasks list ───────────────────────────────
    explicit_tasks = goal.get("tasks") or mission.get("_goal", {}).get("tasks")
    if explicit_tasks:
        for t_def in explicit_tasks:
            task = new_task(
                worker_id=t_def["worker_id"],
                task_id=t_def.get("task_id"),
                depends_on=t_def.get("depends_on", []),
                task_input=t_def.get("input", {}),
                max_retries=t_def.get("max_retries", 2),
                timeout_seconds=t_def.get("timeout_seconds", 300),
            )
            add_task(mission, task)
        return _planned(mission, events)

    # ── Strategy 2: single worker ─────────────────────────────────────
    worker_id = goal.get("worker_id") or goal.get("agent_id")
    if worker_id:
        if not registry.has_worker(worker_id):
            return _fail(mission, events, f"Unknown worker: {worker_id}")
        budget = goal.get("resource_budget", {})
        task = new_task(
            worker_id=worker_id,
            task_input=_task_input_from_goal(goal),
            max_retries=budget.get("retries", 2),
            timeout_seconds=budget.get("runtime_seconds", 300),
        )
        add_task(mission, task)
        return _planned(mission, events)

    # ── Strategy 3: multiple workers ──────────────────────────────────
    worker_ids = goal.get("worker_ids", [])
    if worker_ids:
        unknown = [w for w in worker_ids if not registry.has_worker(w)]
        if unknown:
            return _fail(mission, events, f"Unknown workers: {unknown}")
        for wid in worker_ids:
            task = new_task(
                worker_id=wid,
                task_input=_task_input_from_goal(goal),
            )
            add_task(mission, task)
        return _planned(mission, events)

    # ── Strategy 4: auto-discover ─────────────────────────────────────
    candidates = registry.find_workers_for_task(goal)
    if not candidates:
        available = registry.list_workers()
        return _fail(
            mission, events,
            f"No worker could handle this goal. "
            f"Available: {[w['worker_id'] for w in available]}",
        )

    # Check health: skip unhealthy workers
    healthy = []
    for wid in candidates:
        if registry.is_healthy(wid):
            healthy.append(wid)
        else:
            _emit(events, TASK_SKIPPED, mission["mission_id"],
                    {"worker_id": wid, "reason": "worker unhealthy"})

    if not healthy:
        return _fail(mission, events,
                     "All candidate workers are unhealthy")

    for wid in healthy:
        task = new_task(
            worker_id=wid,
            task_input=_task_input_from_goal(goal),
        )
        add_task(mission, task)

    return _planned(mission, events)


def _task_input_from_goal(goal: dict) -> dict:
    """Extract the worker-relevant subset of the goal.

    Strips orchestration-only fields so the worker gets a clean
    JobPackage-like dict.
    """
    skip_keys = {"worker_id", "worker_ids", "tasks", "resource_budget"}
    return {k: v for k, v in goal.items() if k not in skip_keys}


def _planned(mission: dict, events: list) -> dict:
    """Return state update after successful planning."""
    return {
        "mission": mission,
        "events": events,
        "status": mission["status"],
        "error": None,
    }


def _fail(mission: dict, events: list, msg: str) -> dict:
    """Return state update after planning failure."""
    transition_mission(mission, MISSION_STATUS_FAILED)
    mission["error"] = msg
    _emit(events, MISSION_FAILED, mission["mission_id"],
          {"reason": msg})
    return {
        "mission": mission,
        "events": events,
        "status": MISSION_STATUS_FAILED,
        "error": msg,
    }
