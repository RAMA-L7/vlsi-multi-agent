# VLSI Flow Orchestrator — implemented as the WEFT mission engine

The flow orchestrator (README agent #11, "cross-stage task routing &
evidence reconciliation") is **not** a separate agent folder with its own
adapter. It is the LangGraph mission engine in [`../orchestration/`](../orchestration/):

- `orchestration/supervisor.py` — deterministic mission planner (no LLM):
  goal → task DAG targeting registered workers.
- `orchestration/graph.py` — 4-node LangGraph lifecycle
  (plan → execute → aggregate evidence → summary) with retries/timeouts.
- `orchestration/worker_registry.py` — registers all 10 specialist workers.
- `orchestration/mission.py` — lifecycle, DAG (Kahn), evidence aggregation
  with deduplication, confidence scoring.
- `orchestration/persistence.py` — SQLite mission/evidence persistence.
- `weft.py run --goal goal.json` — the single-engineer entry point.

This folder is retained as the architectural home/documentation pointer so
the agent roster (10 specialists + orchestrator) maps 1:1 onto the tree.
