"""
WEFT LangGraph — StateGraph for mission orchestration.

Graph topology::

    entry → plan_mission
                │
                ▼
          execute_tasks  (single dispatcher node — uses registry)
                │
                ▼
          aggregate_evidence
                │
                ▼
          generate_summary  →  END

The ``execute_tasks`` node is the key abstraction: it dynamically
looks up workers from the **registry** rather than hardcoding edges.
New workers are added by registering them — no graph changes needed.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any

from langgraph.graph import END, StateGraph

from orchestration.events import emit as _emit
from orchestration.events import (
    MISSION_STARTED,
    MISSION_COMPLETED,
    MISSION_FAILED,
    TASK_STARTED,
    TASK_COMPLETED,
    TASK_FAILED,
    TASK_RETRYING,
    EVIDENCE_AGGREGATED,
    SUMMARY_GENERATED,
    CONFIDENCE_CALCULATED,
)
from orchestration.mission import (
    MISSION_STATUS_CREATED,
    MISSION_STATUS_IN_PROGRESS,
    MISSION_STATUS_COMPLETED,
    MISSION_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_RUNNING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    aggregate_evidence,
    calculate_confidence,
    detect_deadlock,
    find_task,
    generate_summary,
    get_ready_tasks,
    has_any_task_failed,
    is_mission_complete,
    transition_mission,
    transition_task,
)
from orchestration.schemas import MissionState, new_mission_state
from orchestration.supervisor import plan_mission_node
from orchestration.worker_registry import ensure_default_workers, get_registry

# ---------------------------------------------------------------------------
# Node: plan_mission
# ---------------------------------------------------------------------------


def _plan_mission(state: MissionState) -> dict:
    """Supervisor: plan the mission."""
    return plan_mission_node(state)


# ---------------------------------------------------------------------------
# Node: execute_tasks
# ---------------------------------------------------------------------------


def _execute_tasks(state: MissionState) -> dict:
    """Execute all tasks respecting their dependency DAG.

    Architecture:
      - Single node dispatches to any worker via the registry.
      - Ready tasks (dependencies met) run in parallel via
        ``ThreadPoolExecutor``.
      - Retries, timeouts, and health recording are handled here.
      - The node loops through waves until every task has reached
        a terminal state.
    """
    mission: dict = state["mission"]
    events: list = state.get("events", [])
    registry = get_registry()
    work_dir = mission.get("work_dir", ".")

    # If mission has no tasks after planning, fail immediately
    if not mission.get("tasks"):
        transition_mission(mission, MISSION_STATUS_FAILED)
        mission["error"] = "No tasks were planned"
        _emit(events, MISSION_FAILED, mission["mission_id"],
              {"reason": "no tasks"})
        return {"mission": mission, "events": events,
                "status": MISSION_STATUS_FAILED, "error": "No tasks"}

    # Mark mission in-progress on first execution
    if mission["status"] != MISSION_STATUS_IN_PROGRESS:
        transition_mission(mission, MISSION_STATUS_IN_PROGRESS)
        _emit(events, MISSION_STARTED, mission["mission_id"],
              {"task_count": len(mission["tasks"])})

    # Process waves until complete or deadlocked
    max_waves = 100  # safety bound
    wave = 0

    while not is_mission_complete(mission) and wave < max_waves:
        wave += 1

        # Check for deadlock
        deadlock = detect_deadlock(mission)
        if deadlock:
            transition_mission(mission, MISSION_STATUS_FAILED)
            mission["error"] = deadlock
            _emit(events, MISSION_FAILED, mission["mission_id"],
                  {"reason": deadlock})
            return {"mission": mission, "events": events,
                    "status": MISSION_STATUS_FAILED, "error": deadlock}

        ready = get_ready_tasks(mission)
        if not ready:
            break  # all pending tasks are waiting on dependencies

        # Run this wave in parallel
        with ThreadPoolExecutor(max_workers=len(ready)) as pool:
            future_to_tid = {}
            for task in ready:
                # Mark running
                transition_task(task, TASK_STATUS_RUNNING)
                _emit(events, TASK_STARTED, mission["mission_id"],
                      {"task_id": task["task_id"],
                       "worker_id": task["worker_id"],
                       "attempt": task.get("retry_count", 0) + 1})

                # Submit to thread pool
                future = pool.submit(
                    _run_worker,
                    worker_id=task["worker_id"],
                    task_input=task.get("input", {}),
                    work_dir=work_dir,
                    timeout=task.get("timeout_seconds", 300),
                )
                future_to_tid[future] = task["task_id"]

            # Collect results as they complete
            for future in as_completed(future_to_tid):
                tid = future_to_tid[future]
                task = find_task(mission, tid)
                try:
                    result = future.result(timeout=task.get("timeout_seconds", 300))
                    transition_task(task, TASK_STATUS_COMPLETED,
                                    result=result,
                                    error=None)
                    registry.record_success(task["worker_id"])
                    _emit(events, TASK_COMPLETED, mission["mission_id"],
                          {"task_id": tid,
                           "worker_id": task["worker_id"],
                           "findings": len(result.get("findings", []))})
                except Exception as exc:
                    _handle_task_failure(mission, task, events, registry, exc)

    # After all waves, check overall outcome
    if has_any_task_failed(mission):
        # Don't fail the whole mission if some tasks completed
        pass

    return {"mission": mission, "events": events, "status": mission["status"]}


def _run_worker(worker_id: str, task_input: dict,
                work_dir: str, timeout: int) -> dict:
    """Look up a worker from the registry, instantiate, and run.

    This is the indirection that makes the graph extensible:
    any registered worker can be dispatched without code changes.
    """
    import importlib

    registry = get_registry()
    worker_cls = registry.get_worker(worker_id)
    worker = worker_cls(task_input, work_dir)
    return worker.run()


def _handle_task_failure(mission: dict, task: dict, events: list,
                         registry, exception: Exception) -> None:
    """Handle a task failure with optional retry."""
    tid = task["task_id"]
    retry_count = task.get("retry_count", 0)
    max_retries = task.get("max_retries", 2)

    if retry_count < max_retries:
        # Retry
        task["retry_count"] = retry_count + 1
        transition_task(task, TASK_STATUS_PENDING,
                        started_at=None, completed_at=None,
                        error=str(exception)[:500])
        _emit(events, TASK_RETRYING, mission["mission_id"],
              {"task_id": tid,
               "attempt": retry_count + 1,
               "max_retries": max_retries,
               "error": str(exception)[:200]})
    else:
        # Give up
        transition_task(task, TASK_STATUS_FAILED,
                        error=str(exception)[:1000])
        registry.record_failure(task["worker_id"])
        _emit(events, TASK_FAILED, mission["mission_id"],
              {"task_id": tid,
               "worker_id": task["worker_id"],
               "error": str(exception)[:500]})


# ---------------------------------------------------------------------------
# Node: aggregate_evidence
# ---------------------------------------------------------------------------


def _aggregate_evidence(state: MissionState) -> dict:
    """Collect evidence from all completed workers."""
    mission: dict = state["mission"]
    events: list = state.get("events", [])

    evidence = aggregate_evidence(mission)
    _emit(events, EVIDENCE_AGGREGATED, mission["mission_id"],
          {"total_findings": evidence.get("total_findings", 0),
           "regressions": evidence.get("regressions", 0)})

    return {"mission": mission, "events": events}


# ---------------------------------------------------------------------------
# Node: generate_summary
# ---------------------------------------------------------------------------


def _generate_summary(state: MissionState) -> dict:
    """Transition to terminal status, compute confidence, build summary."""
    mission: dict = state["mission"]
    events: list = state.get("events", [])

    # Terminal status first
    if has_any_task_failed(mission):
        transition_mission(mission, MISSION_STATUS_FAILED)
        _emit(events, MISSION_FAILED, mission["mission_id"],
              {"reason": "one or more tasks failed"})
    else:
        transition_mission(mission, MISSION_STATUS_COMPLETED)
        _emit(events, MISSION_COMPLETED, mission["mission_id"],
              {"findings": mission.get("evidence", {}).get("total_findings", 0)})

    # Confidence (based on terminal results)
    confidence = calculate_confidence(mission)
    mission["confidence"] = confidence
    _emit(events, CONFIDENCE_CALCULATED, mission["mission_id"],
          {"confidence": confidence})

    # Summary (generated after status set so it reflects final state)
    summary = generate_summary(mission)
    mission["summary"] = summary
    _emit(events, SUMMARY_GENERATED, mission["mission_id"],
          {"summary": summary[:200]})

    return {
        "mission": mission,
        "events": events,
        "status": mission["status"],
        "error": mission.get("error"),
    }


# ---------------------------------------------------------------------------
# Build & compile
# ---------------------------------------------------------------------------

_GRAPH: StateGraph | None = None
_COMPILED_APP = None


def _build_graph() -> StateGraph:
    """Build the WEFT mission lifecycle StateGraph."""
    graph = StateGraph(MissionState)

    graph.add_node("plan_mission", _plan_mission)
    graph.add_node("execute_tasks", _execute_tasks)
    graph.add_node("aggregate_evidence", _aggregate_evidence)
    graph.add_node("generate_summary", _generate_summary)

    graph.set_entry_point("plan_mission")

    graph.add_edge("plan_mission", "execute_tasks")
    graph.add_edge("execute_tasks", "aggregate_evidence")
    graph.add_edge("aggregate_evidence", "generate_summary")
    graph.add_edge("generate_summary", END)

    return graph


def get_graph() -> StateGraph:
    """Return the singleton StateGraph (building it once)."""
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = _build_graph()
    return _GRAPH


def get_compiled_app():
    """Return the compiled LangGraph application (cached)."""
    global _COMPILED_APP
    if _COMPILED_APP is None:
        ensure_default_workers()
        _COMPILED_APP = get_graph().compile()
    return _COMPILED_APP


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def run_mission(goal: dict) -> MissionState:
    """Execute a goal through the WEFT LangGraph lifecycle.

    Args:
        goal: A dict describing what to achieve.
              May contain ``worker_id``, ``worker_ids``, ``tasks``,
              or just source fields for auto-discovery.

    Returns:
        Final MissionState with completed mission, evidence, and summary.
    """
    from orchestration.mission import new_mission

    app = get_compiled_app()
    mission = new_mission(
        mission_id=goal.get("mission_id") or goal.get("task_id"),
        objective=goal.get("objective") or goal.get("requested_outcome"),
        work_dir=goal.get("work_dir", "."),
    )
    mission["_goal"] = goal  # stash for the planner

    initial = new_mission_state(mission)
    final: MissionState = app.invoke(initial)
    return final
