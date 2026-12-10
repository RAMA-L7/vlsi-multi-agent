"""
WEFT Worker Registry — register, discover, route, and monitor workers.

Extension point for future agents::

    from orchestration.worker_registry import get_registry
    from orchestration.workers.my_worker import MyWorker
    get_registry().register(MyWorker)

Capabilities & health
---------------------
Each worker declares its ``required_inputs`` — task field keys it
needs to operate.  The registry uses these for auto-routing.

Health is tracked per worker: consecutive failures mark a worker
as **unhealthy**, preventing dispatch until reset.
"""

from datetime import datetime, timezone
from typing import Any, Optional

from orchestration.workers.base_worker import BaseWorker

# ── Health thresholds ───────────────────────────────────────────────────

_MAX_CONSECUTIVE_FAILURES = 3
"""Number of consecutive failures before a worker is marked unhealthy."""


class WorkerRegistry:
    """Registry of all WEFT Domain Workers."""

    def __init__(self):
        self._workers: dict[str, type[BaseWorker]] = {}
        self._metadata: dict[str, dict] = {}
        self._health: dict[str, dict] = {}

    # ── Registration ──────────────────────────────────────────────────────

    def register(
        self,
        worker_class: type[BaseWorker],
        metadata: Optional[dict] = None,
    ) -> None:
        """Register a worker class by its ``worker_id``."""
        wid = worker_class.worker_id
        self._workers[wid] = worker_class

        # Merge class-provided metadata with caller-provided overrides
        base = worker_class.worker_metadata()
        base["required_inputs"] = getattr(worker_class, "required_inputs", [])
        base["timeout_hint"] = getattr(worker_class, "timeout_hint_seconds", 300)
        can_handle_fn = getattr(worker_class, "can_handle", None)
        base["can_handle_desc"] = (can_handle_fn.__doc__ or "") if can_handle_fn else ""
        if metadata:
            base.update(metadata)
        self._metadata[wid] = base

        # Initialise health record
        self._health.setdefault(wid, {
            "is_healthy": True,
            "consecutive_failures": 0,
            "total_runs": 0,
            "success_count": 0,
            "failure_count": 0,
            "last_success": None,
            "last_failure": None,
        })

    # ── Lookup ────────────────────────────────────────────────────────────

    def get_worker(self, worker_id: str) -> type[BaseWorker]:
        """Return the worker class for *worker_id*.

        Raises ``KeyError`` if not registered.
        """
        if worker_id not in self._workers:
            msg = f"Worker '{worker_id}' is not registered.  "
            msg += f"Available: {', '.join(sorted(self._workers))}"
            raise KeyError(msg)
        return self._workers[worker_id]

    def has_worker(self, worker_id: str) -> bool:
        """Return True if *worker_id* is registered."""
        return worker_id in self._workers

    def list_workers(self) -> list[dict]:
        """Return metadata for every registered worker."""
        out = []
        for wid in sorted(self._workers):
            entry = dict(self._metadata.get(wid, {}))
            entry["health"] = dict(self._health.get(wid, {}))
            out.append(entry)
        return out

    # ── Capability discovery ──────────────────────────────────────────────

    def find_workers_for_task(self, task: dict) -> list[str]:
        """Return all worker_ids that ``can_handle()`` *task*.

        Results are ordered: explicit ``worker_id`` match first,
        then ``agent_id`` match, then ``can_handle()`` detection.
        """
        explicit = task.get("worker_id") or task.get("agent_id")
        if explicit and explicit in self._workers:
            return [explicit]

        matched = []
        for wid, cls in self._workers.items():
            if hasattr(cls, "can_handle") and cls.can_handle(task):
                matched.append(wid)
        return matched

    def can_handle(self, task: dict) -> Optional[str]:
        """Return the single best worker_id, or None."""
        candidates = self.find_workers_for_task(task)
        return candidates[0] if candidates else None

    def get_capabilities(self, worker_id: str) -> dict:
        """Return capability metadata for a specific worker."""
        base = dict(self._metadata.get(worker_id, {}))
        base["health"] = dict(self._health.get(worker_id, {}))
        return base

    # ── Health tracking ──────────────────────────────────────────────────

    def record_success(self, worker_id: str) -> None:
        """Record a successful run for *worker_id*."""
        h = self._health.setdefault(worker_id, {})
        h["consecutive_failures"] = 0
        h["total_runs"] = h.get("total_runs", 0) + 1
        h["success_count"] = h.get("success_count", 0) + 1
        h["last_success"] = datetime.now(timezone.utc).isoformat()
        h["is_healthy"] = True

    def record_failure(self, worker_id: str) -> None:
        """Record a failed run for *worker_id*."""
        h = self._health.setdefault(worker_id, {})
        h["consecutive_failures"] = h.get("consecutive_failures", 0) + 1
        h["total_runs"] = h.get("total_runs", 0) + 1
        h["failure_count"] = h.get("failure_count", 0) + 1
        h["last_failure"] = datetime.now(timezone.utc).isoformat()
        if h["consecutive_failures"] >= _MAX_CONSECUTIVE_FAILURES:
            h["is_healthy"] = False

    def is_healthy(self, worker_id: str) -> bool:
        """Return True if *worker_id* is healthy for dispatch."""
        h = self._health.get(worker_id, {})
        return h.get("is_healthy", True)

    def reset_health(self, worker_id: str) -> None:
        """Manually reset health for *worker_id*."""
        if worker_id in self._health:
            self._health[worker_id] = {
                "is_healthy": True,
                "consecutive_failures": 0,
                "total_runs": self._health[worker_id].get("total_runs", 0),
                "success_count": self._health[worker_id].get("success_count", 0),
                "failure_count": self._health[worker_id].get("failure_count", 0),
                "last_success": None,
                "last_failure": None,
            }

    def get_health(self, worker_id: str) -> dict:
        """Return the full health record for *worker_id*."""
        return dict(self._health.get(worker_id, {"is_healthy": True}))


# ── Module-level singleton ──────────────────────────────────────────────

_registry: Optional[WorkerRegistry] = None


def get_registry() -> WorkerRegistry:
    """Return the singleton WorkerRegistry (lazily initialised)."""
    global _registry
    if _registry is None:
        _registry = WorkerRegistry()
    return _registry


def ensure_default_workers() -> None:
    """Register built-in workers if not already registered.

    All 10 specialist agents are real deterministic workers (no stubs):
    synthesis, STA, constraint, physical verification, ECO, PnR, DFT, LEC,
    power integrity and signoff evidence. The flow orchestrator is the
    LangGraph mission engine itself (orchestration/), not a worker.
    """
    reg = get_registry()
    from orchestration.workers.synthesis_worker import SynthesisWorker
    from orchestration.workers.constraint_worker import ConstraintWorker
    from orchestration.workers.sta_worker import STAWorker
    from orchestration.workers.physverif_worker import PhysVerifWorker
    from orchestration.workers.eco_worker import ECOWorker
    from orchestration.workers.pnr_worker import PnRWorker
    from orchestration.workers.dft_worker import DFTWorker
    from orchestration.workers.lec_worker import LECWorker
    from orchestration.workers.power_worker import PowerWorker
    from orchestration.workers.signoff_worker import SignoffWorker

    for worker_cls in (SynthesisWorker, ConstraintWorker, STAWorker,
                       PhysVerifWorker, ECOWorker, PnRWorker, DFTWorker,
                       LECWorker, PowerWorker, SignoffWorker):
        if not reg.has_worker(worker_cls.worker_id):
            reg.register(worker_cls)
