"""
WEFT Supervisor — unit tests for mission lifecycle, task graph,
evidence aggregation, confidence, health, and capability discovery.

Run with::

    cd Orchestrator_project
    python -m pytest vlsi-multi-agent-system/orchestration/tests/test_supervisor.py -v

Or::

    python -m pytest orchestration/tests/test_supervisor.py -v
"""

import json
import os
import sys
import time
from pathlib import Path

# Ensure the project root is on sys.path
_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent  # -> vlsi-multi-agent-system/
sys.path.insert(0, str(_PROJECT_ROOT))

import pytest

from orchestration.mission import (
    MISSION_STATUS_CREATED,
    MISSION_STATUS_PLANNING,
    MISSION_STATUS_IN_PROGRESS,
    MISSION_STATUS_COMPLETED,
    MISSION_STATUS_FAILED,
    TASK_STATUS_PENDING,
    TASK_STATUS_RUNNING,
    TASK_STATUS_COMPLETED,
    TASK_STATUS_FAILED,
    TASK_STATUS_SKIPPED,
    add_task,
    aggregate_evidence,
    calculate_confidence,
    detect_deadlock,
    find_task,
    generate_summary,
    get_ready_tasks,
    has_any_task_failed,
    is_mission_complete,
    new_mission,
    new_task,
    tasks_by_status,
    topological_task_order,
    transition_mission,
    transition_task,
)
from orchestration.worker_registry import WorkerRegistry, ensure_default_workers, get_registry


# ======================================================================
# 1. Mission lifecycle
# ======================================================================


class TestMissionLifecycle:
    def test_new_mission_has_created_status(self):
        m = new_mission("test-001", "Test objective")
        assert m["mission_id"] == "test-001"
        assert m["objective"] == "Test objective"
        assert m["status"] == MISSION_STATUS_CREATED
        assert m["tasks"] == []
        assert m["evidence"]["total_findings"] == 0
        assert m["confidence"] == 0.0

    def test_transition_through_all_statuses(self):
        m = new_mission("lifecycle-test")
        assert m["status"] == MISSION_STATUS_CREATED

        transition_mission(m, MISSION_STATUS_PLANNING)
        assert m["status"] == MISSION_STATUS_PLANNING

        transition_mission(m, MISSION_STATUS_IN_PROGRESS)
        assert m["status"] == MISSION_STATUS_IN_PROGRESS
        assert m["completed_at"] is None  # not terminal

        transition_mission(m, MISSION_STATUS_COMPLETED)
        assert m["status"] == MISSION_STATUS_COMPLETED
        assert m["completed_at"] is not None

    def test_transition_to_failed_sets_completed_at(self):
        m = new_mission("fail-test")
        transition_mission(m, MISSION_STATUS_FAILED)
        assert m["status"] == MISSION_STATUS_FAILED
        assert m["completed_at"] is not None

    def test_invalid_status_raises(self):
        m = new_mission("invalid-test")
        with pytest.raises(AssertionError):
            transition_mission(m, "nonexistent")

    def test_add_task_appends_to_mission(self):
        m = new_mission("add-task-test")
        t = new_task("synthesis-regression-agent")
        add_task(m, t)
        assert len(m["tasks"]) == 1
        assert m["tasks"][0]["worker_id"] == "synthesis-regression-agent"
        assert m["tasks"][0]["status"] == TASK_STATUS_PENDING

    def test_find_task_by_id(self):
        m = new_mission("find-test")
        t1 = new_task("worker-a", task_id="task-a")
        t2 = new_task("worker-b", task_id="task-b")
        add_task(m, t1)
        add_task(m, t2)
        assert find_task(m, "task-a")["worker_id"] == "worker-a"
        assert find_task(m, "task-nonexistent") is None

    def test_tasks_by_status(self):
        m = new_mission("status-filter")
        t1 = new_task("worker-a", task_id="t1")
        t2 = new_task("worker-b", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={}, error=None)
        assert len(tasks_by_status(m, TASK_STATUS_PENDING)) == 1
        assert len(tasks_by_status(m, TASK_STATUS_COMPLETED)) == 1


# ======================================================================
# 2. Task dependency graph
# ======================================================================


class TestTaskDependencyGraph:
    def test_single_task_ready_immediately(self):
        m = new_mission("single-ready")
        t = new_task("worker-a", task_id="only-task")
        add_task(m, t)
        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "only-task"

    def test_task_with_unmet_dep_not_ready(self):
        m = new_mission("unmet-dep")
        t1 = new_task("worker-a", task_id="task-1")
        t2 = new_task("worker-b", task_id="task-2", depends_on=["task-1"])
        add_task(m, t1)
        add_task(m, t2)
        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "task-1"

    def test_task_becomes_ready_after_dep_completes(self):
        m = new_mission("dep-resolve")
        t1 = new_task("worker-a", task_id="task-1")
        t2 = new_task("worker-b", task_id="task-2", depends_on=["task-1"])
        add_task(m, t1)
        add_task(m, t2)

        # Complete task-1
        transition_task(t1, TASK_STATUS_COMPLETED, result={}, error=None)
        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "task-2"

    def test_chain_of_dependencies(self):
        m = new_mission("chain-dep")
        ids = [f"task-{i}" for i in range(4)]
        tasks = []
        for i, tid in enumerate(ids):
            deps = [ids[i - 1]] if i > 0 else []
            t = new_task("worker", task_id=tid, depends_on=deps)
            add_task(m, t)
            tasks.append(t)

        # Only the first task is ready
        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "task-0"

        # Complete first three
        for i in range(3):
            transition_task(tasks[i], TASK_STATUS_COMPLETED, result={}, error=None)

        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "task-3"

    def test_diamond_dependency(self):
        """   t1
             /  \
           t2   t3
             \  /
              t4   """
        m = new_mission("diamond")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2", depends_on=["t1"])
        t3 = new_task("w", task_id="t3", depends_on=["t1"])
        t4 = new_task("w", task_id="t4", depends_on=["t2", "t3"])
        for t in [t1, t2, t3, t4]:
            add_task(m, t)

        # Wave 1: only t1
        assert len(get_ready_tasks(m)) == 1
        transition_task(t1, TASK_STATUS_COMPLETED, result={}, error=None)

        # Wave 2: t2 and t3 (parallel)
        ready = get_ready_tasks(m)
        assert len(ready) == 2
        assert {r["task_id"] for r in ready} == {"t2", "t3"}

        transition_task(t2, TASK_STATUS_COMPLETED, result={}, error=None)
        transition_task(t3, TASK_STATUS_COMPLETED, result={}, error=None)

        # Wave 3: t4
        ready = get_ready_tasks(m)
        assert len(ready) == 1
        assert ready[0]["task_id"] == "t4"

    def test_topological_sort(self):
        m = new_mission("topo")
        t1 = new_task("w", task_id="a")
        t2 = new_task("w", task_id="b", depends_on=["a"])
        t3 = new_task("w", task_id="c", depends_on=["a"])
        t4 = new_task("w", task_id="d", depends_on=["b", "c"])
        for t in [t1, t2, t3, t4]:
            add_task(m, t)
        order = topological_task_order(m)
        assert order.index("a") < order.index("b")
        assert order.index("a") < order.index("c")
        assert order.index("b") < order.index("d")
        assert order.index("c") < order.index("d")

    def test_cycle_detection(self):
        m = new_mission("cycle")
        t1 = new_task("w", task_id="a", depends_on=["b"])
        t2 = new_task("w", task_id="b", depends_on=["a"])
        add_task(m, t1)
        add_task(m, t2)
        with pytest.raises(ValueError, match="Cycle detected"):
            topological_task_order(m)

    def test_is_complete_true_when_all_done(self):
        m = new_mission("complete-check")
        t1 = new_task("w", task_id="a")
        t2 = new_task("w", task_id="b", depends_on=["a"])
        add_task(m, t1)
        add_task(m, t2)
        assert not is_mission_complete(m)
        transition_task(t1, TASK_STATUS_COMPLETED, result={}, error=None)
        assert not is_mission_complete(m)
        transition_task(t2, TASK_STATUS_COMPLETED, result={}, error=None)
        assert is_mission_complete(m)

    def test_deadlock_detection(self):
        m = new_mission("deadlock")
        t1 = new_task("w", task_id="a", depends_on=["b"])
        t2 = new_task("w", task_id="b", depends_on=["a"])  # cycle
        add_task(m, t1)
        add_task(m, t2)
        # No task is ready → deadlock
        assert detect_deadlock(m) is not None

    def test_no_deadlock_when_pending_deps_in_progress(self):
        m = new_mission("no-deadlock")
        t1 = new_task("w", task_id="a")
        t2 = new_task("w", task_id="b", depends_on=["a"])
        add_task(m, t1)
        add_task(m, t2)
        # t1 is running — t2 waits. Not a deadlock
        transition_task(t1, TASK_STATUS_RUNNING)
        assert detect_deadlock(m) is None


# ======================================================================
# 3. Evidence aggregation
# ======================================================================


class TestEvidenceAggregation:
    def test_empty_mission_returns_empty_evidence(self):
        m = new_mission("empty-evidence")
        ev = aggregate_evidence(m)
        assert ev["total_findings"] == 0
        assert ev["findings"] == []

    def test_aggregates_findings_from_completed_tasks(self):
        m = new_mission("agg-test")
        t1 = new_task("worker-a", task_id="t1")
        add_task(m, t1)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [
                {"id": "F001", "severity": "high", "confidence": 0.9,
                 "description": "Timing regression", "metric": "wns",
                 "baseline_value": -10, "candidate_value": -25, "delta": -15},
                {"id": "F002", "severity": "medium", "confidence": 0.7,
                 "description": "Area increase", "metric": "area",
                 "baseline_value": 100, "candidate_value": 110, "delta": 10},
            ],
            "summary": {"regressions_detected": 1, "improvements_detected": 0},
        })
        ev = aggregate_evidence(m)
        assert ev["total_findings"] == 2
        assert ev["regressions"] == 1

    def test_deduplicates_by_finding_id(self):
        m = new_mission("dedup-test")
        t1 = new_task("worker-a", task_id="t1")
        t2 = new_task("worker-a", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [{"id": "F001", "severity": "high", "confidence": 0.9}],
            "summary": {"regressions_detected": 1, "improvements_detected": 0},
        })
        transition_task(t2, TASK_STATUS_COMPLETED, result={
            "findings": [{"id": "F001", "severity": "high", "confidence": 0.8}],
            "summary": {"regressions_detected": 0, "improvements_detected": 0},
        })
        ev = aggregate_evidence(m)
        # Latest confidence wins — 0.9 vs 0.8 → 0.9 kept
        assert ev["total_findings"] == 1
        assert ev["findings"][0]["confidence"] == 0.9

    def test_regressions_sum_across_tasks(self):
        m = new_mission("regr-sum")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [{"id": "F1"}],
            "summary": {"regressions_detected": 2, "improvements_detected": 1},
        })
        transition_task(t2, TASK_STATUS_COMPLETED, result={
            "findings": [{"id": "F2"}],
            "summary": {"regressions_detected": 1, "improvements_detected": 0},
        })
        ev = aggregate_evidence(m)
        assert ev["regressions"] == 3
        assert ev["improvements"] == 1

    def test_findings_sorted_by_severity_then_confidence(self):
        m = new_mission("sort-test")
        t = new_task("w", task_id="t1")
        add_task(m, t)
        transition_task(t, TASK_STATUS_COMPLETED, result={
            "findings": [
                {"id": "F3", "severity": "low", "confidence": 0.5},
                {"id": "F1", "severity": "high", "confidence": 0.9},
                {"id": "F2", "severity": "medium", "confidence": 0.7},
            ],
            "summary": {"regressions_detected": 0, "improvements_detected": 0},
        })
        ev = aggregate_evidence(m)
        assert ev["findings"][0]["id"] == "F1"  # high first
        assert ev["findings"][1]["id"] == "F2"  # medium second
        assert ev["findings"][2]["id"] == "F3"  # low third


# ======================================================================
# 4. Mission confidence
# ======================================================================


class TestMissionConfidence:
    def test_no_completed_tasks_returns_zero(self):
        m = new_mission("no-conf")
        assert calculate_confidence(m) == 0.0

    def test_single_task_confidence(self):
        m = new_mission("single-conf")
        t = new_task("w", task_id="t1")
        add_task(m, t)
        transition_task(t, TASK_STATUS_COMPLETED, result={
            "findings": [{"id": "F1"}],
            "confidence": {"value": 0.85},
        })
        conf = calculate_confidence(m)
        assert conf == pytest.approx(0.85, rel=0.01)

    def test_average_confidence_across_tasks(self):
        m = new_mission("avg-conf")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [], "confidence": {"value": 0.9},
        })
        transition_task(t2, TASK_STATUS_COMPLETED, result={
            "findings": [], "confidence": {"value": 0.7},
        })
        conf = calculate_confidence(m)
        assert conf == pytest.approx(0.8, rel=0.01)

    def test_failed_tasks_penalize_confidence(self):
        m = new_mission("penalty-conf")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [], "confidence": {"value": 0.9},
        })
        transition_task(t2, TASK_STATUS_FAILED, error="fail")
        conf = calculate_confidence(m)
        # 0.9 * 0.7^1 = 0.63
        assert conf == pytest.approx(0.63, rel=0.01)

    def test_multiple_failures_increase_penalty(self):
        m = new_mission("multi-fail-conf")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2")
        t3 = new_task("w", task_id="t3")
        add_task(m, t1)
        add_task(m, t2)
        add_task(m, t3)
        transition_task(t1, TASK_STATUS_COMPLETED, result={
            "findings": [], "confidence": {"value": 0.9},
        })
        transition_task(t2, TASK_STATUS_FAILED, error="fail")
        transition_task(t3, TASK_STATUS_FAILED, error="fail")
        conf = calculate_confidence(m)
        # 0.9 * 0.7^2 = 0.441
        assert conf == pytest.approx(0.441, rel=0.01)


# ======================================================================
# 5. Mission summary
# ======================================================================


class TestMissionSummary:
    def test_summary_contains_mission_id_and_status(self):
        m = new_mission("summary-test", "Do the thing")
        transition_mission(m, MISSION_STATUS_COMPLETED)
        m["confidence"] = 0.85
        s = generate_summary(m)
        assert "summary-test" in s
        assert "completed" in s
        assert "Do the thing" in s

    def test_summary_includes_worker_count(self):
        m = new_mission("worker-summary")
        t1 = new_task("synthesis-regression-agent", task_id="t1")
        t2 = new_task("constraint-intent-agent", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_COMPLETED, result={"findings": []})
        transition_task(t2, TASK_STATUS_COMPLETED, result={"findings": []})
        transition_mission(m, MISSION_STATUS_COMPLETED)
        m["confidence"] = 0.75
        aggregate_evidence(m)
        s = generate_summary(m)
        assert "synthesis" in s
        assert "constraint" in s


# ======================================================================
# 6. Task lifecycle
# ======================================================================


class TestTaskLifecycle:
    def test_new_task_has_pending_status(self):
        t = new_task("synthesis-regression-agent", task_id="my-task")
        assert t["task_id"] == "my-task"
        assert t["status"] == TASK_STATUS_PENDING
        assert t["retry_count"] == 0
        assert t["max_retries"] == 2

    def test_task_transition_to_running_sets_started_at(self):
        t = new_task("w", task_id="run-test")
        transition_task(t, TASK_STATUS_RUNNING)
        assert t["status"] == TASK_STATUS_RUNNING
        assert t["started_at"] is not None

    def test_task_transition_to_completed_sets_completed_at(self):
        t = new_task("w", task_id="done-test")
        transition_task(t, TASK_STATUS_RUNNING)
        transition_task(t, TASK_STATUS_COMPLETED, result={"status": "ok"}, error=None)
        assert t["status"] == TASK_STATUS_COMPLETED
        assert t["completed_at"] is not None
        assert t["result"] == {"status": "ok"}

    def test_task_transition_to_failed_sets_error(self):
        t = new_task("w", task_id="fail-test")
        transition_task(t, TASK_STATUS_RUNNING)
        transition_task(t, TASK_STATUS_FAILED, error="Something broke")
        assert t["status"] == TASK_STATUS_FAILED
        assert "Something broke" in t["error"]


# ======================================================================
# 7. Worker Registry — capabilities & health
# ======================================================================


class TestWorkerRegistry:
    def test_register_and_list_workers(self):
        reg = WorkerRegistry()
        assert reg.list_workers() == []

        # Create a minimal mock worker
        class MockWorker:
            worker_id = "mock-agent"
            worker_name = "Mock Agent"
            description = "For testing"

            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

            @classmethod
            def can_handle(cls, task):
                return task.get("type") == "mock"

        reg.register(MockWorker)
        workers = reg.list_workers()
        assert len(workers) == 1
        assert workers[0]["worker_id"] == "mock-agent"

    def test_get_worker_returns_class(self):
        reg = WorkerRegistry()

        class MockWorker:
            worker_id = "mock"
            worker_name = "Mock"
            description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

        reg.register(MockWorker)
        cls = reg.get_worker("mock")
        assert cls == MockWorker

    def test_get_unknown_worker_raises_keyerror(self):
        reg = WorkerRegistry()
        with pytest.raises(KeyError):
            reg.get_worker("nonexistent")

    def test_has_worker(self):
        reg = WorkerRegistry()

        class MockWorker:
            worker_id = "mock"; worker_name = "Mock"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

        reg.register(MockWorker)
        assert reg.has_worker("mock")
        assert not reg.has_worker("nope")

    def test_find_workers_by_explicit_id(self):
        reg = WorkerRegistry()

        class WA:
            worker_id = "a"; worker_name = "A"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}
            @classmethod
            def can_handle(cls, task):
                return True

        class WB:
            worker_id = "b"; worker_name = "B"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}
            @classmethod
            def can_handle(cls, task):
                return False

        reg.register(WA)
        reg.register(WB)

        # Explicit worker_id
        assert reg.can_handle({"worker_id": "a"}) == "a"
        assert reg.can_handle({"agent_id": "b"}) == "b"

    def test_find_workers_by_can_handle(self):
        reg = WorkerRegistry()

        class MockWorker:
            worker_id = "mock"; worker_name = "Mock"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}
            @classmethod
            def can_handle(cls, task):
                return task.get("type") == "mock"

        reg.register(MockWorker)
        assert reg.can_handle({"type": "mock"}) == "mock"
        assert reg.can_handle({"type": "other"}) is None

    def test_health_initial_state(self):
        reg = WorkerRegistry()

        class MW:
            worker_id = "hw"; worker_name = "HW"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

        reg.register(MW)
        h = reg.get_health("hw")
        assert h["is_healthy"] is True
        assert h["consecutive_failures"] == 0
        assert h["total_runs"] == 0

    def test_health_success_resets_failures(self):
        reg = WorkerRegistry()

        class MW:
            worker_id = "hw"; worker_name = "HW"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

        reg.register(MW)
        reg.record_failure("hw")
        reg.record_failure("hw")
        assert reg.get_health("hw")["consecutive_failures"] == 2
        reg.record_success("hw")
        assert reg.get_health("hw")["consecutive_failures"] == 0

    def test_health_becomes_unhealthy_after_3_failures(self):
        reg = WorkerRegistry()

        class MW:
            worker_id = "hw"; worker_name = "HW"; description = ""
            @classmethod
            def worker_metadata(cls):
                return {"worker_id": cls.worker_id, "worker_name": cls.worker_name}

        reg.register(MW)
        reg.record_failure("hw")
        assert reg.is_healthy("hw") is True
        reg.record_failure("hw")
        assert reg.is_healthy("hw") is True
        reg.record_failure("hw")
        assert reg.is_healthy("hw") is False

    def test_is_healthy_returns_true_for_unknown_worker(self):
        reg = WorkerRegistry()
        assert reg.is_healthy("unknown") is True

    def test_ensure_default_workers_registers_builtins(self):
        # Reset the singleton for this test
        import orchestration.worker_registry as wr_mod
        wr_mod._registry = None
        reg = get_registry()
        ensure_default_workers()
        workers = reg.list_workers()
        ids = {w["worker_id"] for w in workers}
        assert "synthesis-regression-agent" in ids
        assert "constraint-intent-agent" in ids
        assert "sta-closure-agent" in ids


# ======================================================================
# 8. Has-any-task-failed helper
# ======================================================================


class TestHasAnyTaskFailed:
    def test_no_tasks_returns_false(self):
        m = new_mission("no-tasks")
        assert not has_any_task_failed(m)

    def test_all_completed_returns_false(self):
        m = new_mission("all-good")
        t = new_task("w", task_id="t1")
        add_task(m, t)
        transition_task(t, TASK_STATUS_COMPLETED, result={}, error=None)
        assert not has_any_task_failed(m)

    def test_one_failed_returns_true(self):
        m = new_mission("one-bad")
        t1 = new_task("w", task_id="t1")
        t2 = new_task("w", task_id="t2")
        add_task(m, t1)
        add_task(m, t2)
        transition_task(t1, TASK_STATUS_FAILED, error="fail")
        transition_task(t2, TASK_STATUS_COMPLETED, result={}, error=None)
        assert has_any_task_failed(m)


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
