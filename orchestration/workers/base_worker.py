"""
WEFT Base Worker — contract that every Domain Worker must satisfy.

Each worker:
  • Has a stable **worker_id** used for routing.
  • Accepts a **JobPackage**-like dict.
  • Returns an **EvidenceBundle**-like dict.
  • Can be invoked standalone OR through the WEFT Supervisor.
"""

from abc import ABC, abstractmethod
from typing import Any, Optional


class BaseWorker(ABC):
    """Abstract base for all WEFT Domain Workers."""

    # ── Class-level metadata (set on subclasses) ──────────────────────────

    worker_id: str = ""
    """Stable routing key (e.g. ``'synthesis-regression-agent'``)."""

    worker_name: str = ""
    """Human-readable label (e.g. ``'Synthesis Regression Agent'``)."""

    description: str = ""
    """One-line summary of what this worker does."""

    # ── Runtime ──────────────────────────────────────────────────────────

    def __init__(self, task: dict, work_dir: str = "."):
        self.task = task
        self.work_dir = work_dir

    @abstractmethod
    def run(self) -> dict:
        """Execute the worker and return its EvidenceBundle / result dict."""

    # ── Optional helpers ──────────────────────────────────────────────────

    @classmethod
    def can_handle(cls, task: dict) -> bool:
        """Return True if this worker can process *task*.

        Override when the worker should auto-detect based on
        task content instead of relying on explicit ``worker_id``.
        """
        return False

    @classmethod
    def worker_metadata(cls) -> dict:
        """Return a metadata dict for the registry."""
        return {
            "worker_id": cls.worker_id,
            "worker_name": cls.worker_name,
            "description": cls.description,
        }
