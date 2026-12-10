"""
WEFT Mission — lifecycle, task management, evidence aggregation.

A **Mission** is a top-level orchestration unit.  It holds:
  • A structured goal (objective)
  • One or more **tasks**, each targeting a registered worker
  • A dependency graph among tasks
  • Aggregated evidence from every completed worker
  • Lifecycle state (created → planning → in_progress → completed | failed)

Every mission function operates on plain dicts so they flow
through the LangGraph StateGraph without serialisation issues.
"""

import copy
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MISSION_STATUS_CREATED = "created"
MISSION_STATUS_PLANNING = "planning"
MISSION_STATUS_IN_PROGRESS = "in_progress"
MISSION_STATUS_COMPLETED = "completed"
MISSION_STATUS_FAILED = "failed"
MISSION_STATUS_CANCELLED = "cancelled"

TASK_STATUS_PENDING = "pending"
TASK_STATUS_RUNNING = "running"
TASK_STATUS_COMPLETED = "completed"
TASK_STATUS_FAILED = "failed"
TASK_STATUS_SKIPPED = "skipped"

VALID_MISSION_STATUSES = {
    MISSION_STATUS_CREATED, MISSION_STATUS_PLANNING,
    MISSION_STATUS_IN_PROGRESS, MISSION_STATUS_COMPLETED,
    MISSION_STATUS_FAILED, MISSION_STATUS_CANCELLED,
}
VALID_TASK_STATUSES = {
    TASK_STATUS_PENDING, TASK_STATUS_RUNNING,
    TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, TASK_STATUS_SKIPPED,
}

# ---------------------------------------------------------------------------
# Factory helpers
# ---------------------------------------------------------------------------


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_mission(
    mission_id: Optional[str] = None,
    objective: Optional[str] = None,
    work_dir: str = ".",
) -> dict:
    """Create a fresh mission dict.

    Args:
        mission_id: Stable identifier (auto-generated if omitted).
        objective: Human-readable goal.
        work_dir: Working directory for relative-path resolution.

    Returns:
        A mission dict with ``created`` status and no tasks.
    """
    return {
        "mission_id": mission_id or f"mission-{uuid.uuid4().hex[:12]}",
        "objective": objective,
        "status": MISSION_STATUS_CREATED,
        "tasks": [],        # list[dict] — see new_task()
        "evidence": {
            "findings": [],
            "total_findings": 0,
            "regressions": 0,
            "improvements": 0,
        },
        "summary": None,
        "confidence": 0.0,
        "error": None,
        "work_dir": work_dir,
        "created_at": _now(),
        "updated_at": _now(),
        "completed_at": None,
    }


def new_task(
    worker_id: str,
    task_id: Optional[str] = None,
    depends_on: Optional[list[str]] = None,
    task_input: Optional[dict] = None,
    max_retries: int = 2,
    timeout_seconds: int = 300,
) -> dict:
    """Create a task dict for a mission.

    Args:
        worker_id: The registered worker that should execute this task.
        task_id: Stable identifier (auto-generated if omitted).
        depends_on: List of task_ids that must complete first.
        task_input: Worker-specific input (JobPackage subset).
        max_retries: How many times to retry on failure.
        timeout_seconds: Max wall-clock time per attempt.

    Returns:
        A task dict with ``pending`` status.
    """
    return {
        "task_id": task_id or f"task-{uuid.uuid4().hex[:8]}",
        "worker_id": worker_id,
        "status": TASK_STATUS_PENDING,
        "depends_on": depends_on or [],
        "input": task_input or {},
        "result": None,
        "error": None,
        "started_at": None,
        "completed_at": None,
        "duration_ms": None,
        "retry_count": 0,
        "max_retries": max_retries,
        "timeout_seconds": timeout_seconds,
    }

# ---------------------------------------------------------------------------
# Lifecycle transitions (mutate in-place & return the dict)
# ---------------------------------------------------------------------------


def transition_mission(mission: dict, new_status: str) -> dict:
    """Transition a mission to *new_status*, updating timestamps."""
    assert new_status in VALID_MISSION_STATUSES, f"Invalid mission status: {new_status}"
    mission["status"] = new_status
    mission["updated_at"] = _now()
    if new_status in (MISSION_STATUS_COMPLETED, MISSION_STATUS_FAILED, MISSION_STATUS_CANCELLED):
        mission["completed_at"] = _now()
    return mission


def transition_task(task: dict, new_status: str, **extra) -> dict:
    """Transition a task to *new_status*, optionally setting extra fields."""
    assert new_status in VALID_TASK_STATUSES, f"Invalid task status: {new_status}"
    task["status"] = new_status
    now = _now()
    if new_status == TASK_STATUS_RUNNING:
        task["started_at"] = now
    elif new_status in (TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, TASK_STATUS_SKIPPED):
        task["completed_at"] = now
    for k, v in extra.items():
        task[k] = v
    return task

# ---------------------------------------------------------------------------
# Task helpers
# ---------------------------------------------------------------------------


def find_task(mission: dict, task_id: str) -> Optional[dict]:
    """Return the task dict with *task_id*, or None."""
    for t in mission.get("tasks", []):
        if t["task_id"] == task_id:
            return t
    return None


def add_task(mission: dict, task: dict) -> dict:
    """Append a task to the mission's task list (in-place)."""
    mission.setdefault("tasks", []).append(task)
    mission["updated_at"] = _now()
    return mission


def tasks_by_status(mission: dict, status: str) -> list[dict]:
    """Return all tasks with the given status."""
    return [t for t in mission.get("tasks", []) if t["status"] == status]


def is_mission_complete(mission: dict) -> bool:
    """Return True if every task has reached a terminal status."""
    for t in mission.get("tasks", []):
        if t["status"] not in (TASK_STATUS_COMPLETED, TASK_STATUS_FAILED, TASK_STATUS_SKIPPED):
            return False
    return True


def has_any_task_failed(mission: dict) -> bool:
    """Return True if any task ended with failed status."""
    return bool(tasks_by_status(mission, TASK_STATUS_FAILED))

# ---------------------------------------------------------------------------
# Dependency resolution
# ---------------------------------------------------------------------------


def get_ready_tasks(mission: dict) -> list[dict]:
    """Return tasks whose dependencies are all satisfied.

    A task is ready when:
      1. Its status is ``pending`` (not yet started).
      2. Every task in ``depends_on`` has status ``completed``.

    Returns tasks sorted by insertion order (stable).
    """
    all_tasks = mission.get("tasks", [])
    lookup = {t["task_id"]: t for t in all_tasks}

    ready = []
    for t in all_tasks:
        if t["status"] != TASK_STATUS_PENDING:
            continue
        deps_met = all(
            lookup.get(dep, {}).get("status") == TASK_STATUS_COMPLETED
            for dep in t.get("depends_on", [])
        )
        if deps_met:
            ready.append(t)
    return ready


def topological_task_order(mission: dict) -> list[str]:
    """Return task_ids in dependency order (topological sort).

    Simple Kahn's algorithm.  Raises ``ValueError`` on cycle.
    """
    all_tasks = mission.get("tasks", [])
    task_ids = [t["task_id"] for t in all_tasks]
    deps = {t["task_id"]: set(t.get("depends_on", [])) for t in all_tasks}

    # Remove self-references and missing refs
    for tid, dd in deps.items():
        dd.discard(tid)
        dd.intersection_update(task_ids)

    in_degree = {tid: len(dd) for tid, dd in deps.items()}
    queue = [tid for tid, deg in in_degree.items() if deg == 0]
    order = []

    while queue:
        tid = queue.pop(0)
        order.append(tid)
        for other in task_ids:
            if tid in deps.get(other, set()):
                deps[other].discard(tid)
                in_degree[other] -= 1
                if in_degree[other] == 0:
                    queue.append(other)

    if len(order) != len(task_ids):
        raise ValueError("Cycle detected in task dependency graph")

    return order


def detect_deadlock(mission: dict) -> Optional[str]:
    """Return an error message if the mission is deadlocked, else None.

    Three deadlock patterns:
      1. Pending task waits for a **failed** task.
      2. Pending task waits for a **missing** task.
      3. The pending-task subgraph contains a **cycle** (circular deps).
    """
    pending = tasks_by_status(mission, TASK_STATUS_PENDING)
    if not pending:
        return None
    ready = get_ready_tasks(mission)
    if not ready:
        dep_list = []

        # Check 1 + 2: failed / missing deps
        for t in pending:
            for dep in t.get("depends_on", []):
                dt = find_task(mission, dep)
                if not dt:
                    dep_list.append(f"{t['task_id']} waits for missing task '{dep}'")
                elif dt["status"] == TASK_STATUS_FAILED:
                    dep_list.append(f"{t['task_id']} waits for failed task {dep}")

        # Check 3: cycle among pending tasks
        pending_ids = {t["task_id"] for t in pending}
        sub_deps: dict[str, set[str]] = {
            t["task_id"]: set(t.get("depends_on", [])) & pending_ids
            for t in pending
        }
        in_degree = {tid: len(dd) for tid, dd in sub_deps.items()}
        queue = [tid for tid, deg in in_degree.items() if deg == 0]
        sorted_count = 0
        while queue:
            tid = queue.pop(0)
            sorted_count += 1
            for other in pending_ids:
                if tid in sub_deps.get(other, set()):
                    in_degree[other] -= 1
                    if in_degree[other] == 0:
                        queue.append(other)
        if sorted_count != len(pending_ids):
            cycle_nodes = [tid for tid in pending_ids if in_degree.get(tid, 0) > 0]
            dep_list.append(f"Circular dependency among: {', '.join(sorted(cycle_nodes))}")

        if not dep_list:
            return None  # waiting on in-progress tasks — normal
        return f"Deadlock: no ready tasks. {'; '.join(dep_list)}"
    return None

# ---------------------------------------------------------------------------
# Evidence aggregation
# ---------------------------------------------------------------------------


def aggregate_evidence(mission: dict) -> dict:
    """Collect findings from all completed task results into unified evidence.

    Deduplicates by finding ``id`` (latest per finding_id wins).
    Also sums regression / improvement counts across workers.

    Mutates ``mission["evidence"]`` in-place and returns it.
    """
    seen: dict[str, dict] = {}
    regressions = 0
    improvements = 0

    for t in mission.get("tasks", []):
        result = t.get("result") or {}
        worker_id = t["worker_id"]

        for finding in result.get("findings", []):
            fid = finding.get("id", finding.get("finding_id"))
            if fid and (fid not in seen or finding.get("confidence", 0) > seen[fid].get("confidence", 0)):
                finding["_source_worker"] = worker_id
                seen[fid] = finding

        summary = result.get("summary") or {}
        regressions += summary.get("regressions_detected", 0)
        improvements += summary.get("improvements_detected", 0)

    findings = sorted(seen.values(), key=lambda f: (
        {"high": 0, "medium": 1, "low": 2, "info": 3}.get(f.get("severity", ""), 4),
        -f.get("confidence", 0),
    ))

    evidence = {
        "findings": findings,
        "total_findings": len(findings),
        "regressions": regressions,
        "improvements": improvements,
        "_aggregated_from": [t["task_id"] for t in mission.get("tasks", [])
                             if t["status"] == TASK_STATUS_COMPLETED],
    }
    mission["evidence"] = evidence
    return evidence

# ---------------------------------------------------------------------------
# Confidence
# ---------------------------------------------------------------------------


def calculate_confidence(mission: dict) -> float:
    """Compute overall mission confidence from all completed task results.

    Formula:
      - Each completed worker's confidence contributes equally.
      - Failed tasks reduce overall confidence by 30 % per failure.
      - No completed tasks → 0.0.
    """
    completed = tasks_by_status(mission, TASK_STATUS_COMPLETED)
    failed = tasks_by_status(mission, TASK_STATUS_FAILED)

    if not completed:
        return 0.0

    confidences = []
    for t in completed:
        result = t.get("result") or {}
        c = result.get("confidence", {})
        if isinstance(c, dict):
            confidences.append(c.get("value", 0.7))
        elif isinstance(c, (int, float)):
            confidences.append(c)
        else:
            confidences.append(0.7)

    avg = sum(confidences) / len(confidences)
    penalty = 0.7 ** len(failed)
    return round(avg * penalty, 4)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def generate_summary(mission: dict) -> str:
    """Generate a concise human-readable mission summary."""
    status = mission["status"]
    tasks = mission.get("tasks", [])
    evidence = mission.get("evidence", {})

    total = len(tasks)
    n_completed = len(tasks_by_status(mission, TASK_STATUS_COMPLETED))
    n_failed = len(tasks_by_status(mission, TASK_STATUS_FAILED))
    n_skipped = len(tasks_by_status(mission, TASK_STATUS_SKIPPED))

    workers_used = sorted(set(t["worker_id"] for t in tasks))
    findings = evidence.get("total_findings", 0)
    regressions = evidence.get("regressions", 0)
    confidence = mission.get("confidence", 0.0)

    lines = [f"Mission {mission['mission_id']}: {status}"]
    if mission.get("objective"):
        lines.append(f"  Objective: {mission['objective']}")
    lines.append(f"  Workers: {', '.join(workers_used)} ({n_completed}/{total} completed)")
    if n_failed:
        lines.append(f"  Failed: {n_failed} task(s)")
    if n_skipped:
        lines.append(f"  Skipped: {n_skipped} task(s)")
    lines.append(f"  Findings: {findings} (regressions: {regressions})")
    lines.append(f"  Confidence: {confidence:.2%}")

    return "\n".join(lines)
