# Architecture Readiness Review: WEFT v2 Platform Architecture Specification

**Reviewer:** Principal Software Architect  
**Document Version:** Draft v0.2  
**Date:** 2026-07-30  

---

## Review Summary

| Dimension | Verdict |
|---|---|
| **Scope** | All 20 sections evaluated across technical architecture dimensions |
| **Overall Score** | **68/100** — Solid conceptual foundation with critical gaps |
| **Risk Rating** | **HIGH** — Production-grade for single-user only; multi-team use blocked by security and isolation gaps |
| **Estimated Architecture Debt** | ~18,500 lines / ~27 weeks engineering |

### Key Findings

| Severity | Count |
|---|---|
| CRITICAL | 4 |
| HIGH | 8 |
| MEDIUM | 6 |
| LOW | 2 |

---

## 1. Internal Consistency

**Severity: MEDIUM**

The document has two structural consistency problems:

1. **Layer vs Section ambiguity.** Section 2 defines 16 layers, but the rest of the document doesn't consistently map sections to layers. The "Memory Layer" is Section 11 but also appears inside Section 10 (Evidence Fabric). The "Event System" is Section 12 but also referenced as an internal detail of the API Layer. Some tier-2 items (Knowledge Platform, LLM Gateway) are called "layers" in the diagram but "platforms" in their headings.

2. **Current/future blur.** Every section intermixes "as currently implemented" with "future additions" without a clear visual distinction. A reader can't tell at a glance what exists versus what's aspirational. The appendix B mapping helps but is buried at the end.

**Recommendation:**  
- Add a visual convention throughout: ✅ for existing, 🔮 for future (already used in Appendix B — apply it to all sections).  
- Rename the tier-2 sections to match the layer taxonomy: "Knowledge Platform" → "Knowledge Layer," "LLM Platform" → "LLM Gateway Layer."

**Suggested architecture change:** Produce a "current-state vs target-state" matrix as a front-matter reference table.

---

## 2. Layer Boundaries

**Severity: HIGH**

The layered architecture diagram shows 16 layers stacked vertically, but the document then describes a containment hierarchy (Planning and Worker layers sit "inside" the Orchestration layer functionally). This is a **stacked vs nested** contradiction:

- The diagram shows Planning Layer as a peer of the Worker Layer
- Current code has planning as a LangGraph *node* inside the orchestration layer
- Future planning (LLM-based, template-based) would logically be separate, but the migration path from "node inside orchestration" to "separate layer" is not described

Additionally, **no formal API contracts between layers** are defined anywhere. The document says "layers communicate through defined interfaces" but never specifies what those interfaces are for most layer pairs. For example:
- How does Presentation Layer discover available worker types? Through the API — but which endpoints, what schema?
- How does the Orchestration Layer invoke the Knowledge Platform? Direct import or through the API? Through the LLM Gateway?

**Recommendation:**  
- Define a formal interface contract (method signatures, error semantics, schema) for each inter-layer boundary.  
- Clarify which layers are *logical* (compile-time separation) vs *process-level* (run-time separation).  
- Add a layer-dependency diagram showing allowed import directions.

**Suggested architecture change:** Produce a `LAYER_CONTRACTS.md` that specifies, for each pair of adjacent layers, the exact interface between them. This becomes the canonical reference that prevents boundary violations during implementation.

---

## 3. Separation of Concerns

**Severity: HIGH**

Several modules have too many responsibilities:

**`orchestration/mission.py`** does everything: mission lifecycle, task management, DAG resolution, evidence aggregation, confidence calculation, and summary generation. This is 6 distinct concerns in one file. When any one of these needs to change (e.g., adding a new evidence aggregation strategy), the file is touched for a reason unrelated to its core purpose.

**`weft-dashboard/server.py`** serves static files, hosts REST API routes, runs agent subprocesses, handles persistence, and manages mission orchestration. This monolithic server will be a bottleneck as the platform grows.

**`WorkerRegistry`** mixes registration (CRUD), health tracking, capability discovery, and task routing — four concerns with different change velocities and different consumers.

**Recommendation:**  
- Split `mission.py` into focused modules: `lifecycle.py` (state machine only), `graph.py` (DAG), `evidence.py` (aggregation), `confidence.py` (scoring), `summary.py` (reporting).  
- Decompose the monolithic server into separate services or at minimum separate router modules.  
- Extract capability discovery from WorkerRegistry into a `CapabilityMatcher` service.

**Suggested architecture change:** Apply the interface-segregation principle to every module that currently exports more than 5 public functions. Each module should have one reason to change.

---

## 4. Dependency Direction

**Severity: CRITICAL**

The statement "No layer imports from a sibling layer — all cross-layer communication flows through the API or event bus" **contradicts the actual code**.

In the current implementation:
- `graph.py` imports directly from `mission.py`, `supervisor.py`, `worker_registry.py` — these are all "Orchestration" siblings
- `orchestration/__init__.py` imports from every module, creating a hub that tightly couples the entire package
- Workers (`synthesis_worker.py`) import from `base_worker.py` — correct, but also directly import the agent module, which is outside the package
- The dashboard server imports directly from `orchestration` — not through any API layer

This means the **entire codebase is a single Python package with unrestricted internal imports**. The layered architecture exists on paper but is not enforced in code.

**Recommendation:**  
- Enforce dependency direction with a linter (`import-lint`, `pylint` with custom rules, or `sourcery`).  
- Define allowed import paths explicitly: `presentation → api → orchestration → workers/skills/tools`. No importing upward.  
- Move the orchestration API to a formal interface class rather than package-level imports.

**Suggested architecture change:** Restructure into Python namespace packages with strict `__init__.py`-level re-exports, and add a `pre-commit` hook step that rejects direct sibling imports.

---

## 5. Extensibility

**Severity: MEDIUM**

The document promises "pluggable everything" but has significant gaps:

1. **Event type extensibility.** Adding a new event type currently requires modifying `events.py`. There is no event-type registry or plugin mechanism.
2. **Aggregation strategy.** The evidence aggregation logic is hardcoded in `mission.py`. A worker that wants custom aggregation logic needs to modify core orchestration code.
3. **Confidence formula.** The `0.7^N` penalty is hardcoded. Teams with different risk tolerances cannot customize it without patching core code.
4. **Graph nodes.** Adding a new lifecycle phase (e.g., `human_approval`) requires modifying `graph.py`. There is no hook/middleware system for injecting nodes.

**Recommendation:**  
- Introduce a plugin registry for extension points: event types, aggregation strategies, confidence formulas, graph nodes.  
- Define extension interfaces (Python ABCs or Protocol classes) for each extension point.  
- Document the extension mechanism explicitly with examples.

**Suggested architecture change:** Add a `weft_extensions` entry-point group (Python packaging standard) where plugins declare their extension type, and a discovery mechanism that loads them at startup.

---

## 6. Plugin Architecture

**Severity: HIGH**

The document describes plugin-based workers but stops short of critical details:

1. **Isolation.** Workers run in the same Python process via `ThreadPoolExecutor`. A buggy worker (infinite loop, memory leak, segfault in C extension) takes down the entire mission engine.
2. **Dependency conflicts.** Worker A requires `pandas==1.5`, Worker B requires `pandas==2.0`. In the same process, this conflicts. No venv/container isolation strategy is described.
3. **Loading mechanism.** "Entry-point discovery" is mentioned but not specified beyond a `pyproject.toml` example. There is no description of how the platform handles worker load errors, invalid entry points, or version mismatches.
4. **Removal.** How is a worker uninstalled? What happens to in-flight tasks for a worker being removed? Graceful shutdown is not addressed.

**Recommendation:**  
- Design a container-per-worker-type isolation model (Docker or at minimum subprocess-per-worker).  
- Specify worker dependency declarations (`requires-python`, `dependencies`, `tool-versions`) as part of the registration schema.  
- Define worker lifecycle hooks: `on_load`, `on_unload`, `on_task_timeout`, `on_crash`.  
- Add an explicit worker deactivation protocol (drain → stop → remove).

**Suggested architecture change:** Move from `ThreadPoolExecutor` (current) to a `WorkerRuntime` abstraction that can be backed by a subprocess (default), a container (production), or a remote host (distributed). The registry dispatches through this abstraction rather than directly instantiating workers.

---

## 7. Scalability

**Severity: CRITICAL**

The architecture has a fundamental scalability ceiling:

1. **Single process.** All LangGraph state, all worker execution, the API server, and the dashboard run in one Python process. This process can use at most one CPU at a time (Python GIL) for compute-heavy work. The ThreadPoolExecutor helps with I/O-bound workers but not CPU-bound ones.
2. **SQLite.** SQLite is a single-writer database. Even with WAL mode, concurrent mission submissions will serialize on writes. With 3+ teams submitting missions, write contention becomes a bottleneck.
3. **In-memory state.** LangGraph state lives in process memory. If the process restarts (deployment, crash), all running missions are lost. There is no checkpointing or state recovery.
4. **SSE/WebSocket per-server.** Real-time connections are tied to a specific server instance. Any multi-instance deployment (even 2 replicas) breaks SSE for half the clients.

**Recommendation:**  
- Identify the **scale seams** where the architecture will split. The document says "Local-First, Scale-Out Later" which is fine — but it must describe *where* the seams will be.  
- Migrate from SQLite to PostgreSQL before any multi-user deployment.  
- Add LangGraph checkpointing (persistent state between graph steps) for recovery.  
- Use Redis Pub/Sub or a message broker for cross-instance event distribution.

**Suggested architecture change:** Design the architecture in three tiers: Tier 1 (single process, current), Tier 2 (separate worker processes + PostgreSQL, Phase 10), Tier 3 (distributed workers + message queue, post-roadmap). Document the exact configuration changes and deployment topology changes for each tier transition.

---

## 8. Failure Isolation

**Severity: CRITICAL**

The current architecture provides almost no failure isolation:

1. **No process boundary.** A segfault in an EDA tool wrapper, an infinite loop in a worker, or an OOM in a skill — all crash the single Python process, taking down every running mission and the API.
2. **No bulkhead.** A slow worker (e.g., waiting on a license checkout) blocks the ThreadPoolExecutor thread, reducing parallelism for all other workers in the same mission and potentially other missions.
3. **No circuit breaker.** If the LLM Gateway is returning 429s, every worker that calls it will retry simultaneously, making the rate-limit situation worse. No upstream circuit breaker or bulkhead pattern is described.
4. **No timeout cascade.** When a task times out, its dependent tasks are notified (they become "blocked on dependency"), but there is no escalation path — no notification, no automatic retry of the upstream task.
5. **Stub workers.** The "blocked" status returned by stubs (ConstraintWorker, STAWorker) does not trigger failure logic — the mission progresses as if nothing is wrong. This masks real gaps in coverage.

**Recommendation:**  
- Implement process-per-worker isolation (at minimum subprocess, ideally container).  
- Add circuit breakers to all external dependencies (LLM providers, tool binaries, databases).  
- Implement a timeout escalation chain: timeout → warning event → retry → escalation event → human notification.  
- Have stub workers explicitly fail tasks rather than returning "blocked" — a failed task is visible, a "blocked" one disappears into the evidence.

**Suggested architecture change:** Extract the `_run_worker()` function from `graph.py` into a `WorkerExecutor` service that manages per-worker subprocess lifecycle, timeout enforcement, and resource limits. The LangGraph dispatcher talks to the `WorkerExecutor`, not to worker classes directly.

---

## 9. Security

**Severity: CRITICAL**

The security section is entirely aspirational — there is zero security in the current codebase:

1. **No authentication.** Any user with network access to port 8080 can create missions, view results, and access the admin API.
2. **No authorization.** There is no concept of users, roles, or permissions.
3. **No secrets management.** API keys for LLM providers would need to be in environment variables or config files, in plaintext.
4. **No encryption.** No TLS, no data-at-rest encryption. The SQLite file is readable by anyone with filesystem access.
5. **No input validation boundary.** The `/api/missions` endpoint accepts arbitrary JSON that is passed directly to worker constructors. A malicious input could trigger arbitrary code execution in a worker.
6. **Tool Gateway RCE risk.** The "custom script" adapter (Section 7.3) runs arbitrary binaries. Without sandboxing, this is a remote code execution vulnerability from the API.
7. **No audit logging** for security events (who did what, when).
8. **No network isolation.** In K8s deployment, there are no NetworkPolicies shown.

**Recommendation:**  
- Add authentication as Phase 1.5 (immediate, before any multi-user deployment). JWT-based auth with API key fallback is sufficient.  
- Add input validation at the API layer (Pydantic models for all endpoints) before data reaches workers.  
- Sandbox the Tool Gateway with per-invocation temp directories and optional container execution.  
- Never allow "custom script" execution without explicit opt-in from an admin.  
- Add TLS support to the uvicorn configuration.

**Suggested architecture change:** Security needs to be elevated from Section 13 (buried at the back) to **Architecture Principle #0**. Every feature decision from this point forward must pass the question: "Does this preserve the security properties of the system?" Add a security review gate to every Phase in the roadmap.

---

## 10. Data Flow

**Severity: MEDIUM**

1. **Finding identity is fragile.** Deduplication by `finding_id` assumes workers generate stable, unique IDs across runs. If a worker uses random UUIDs, every run produces unique finding IDs and dedup is useless. If a worker reuses IDs incorrectly, genuine new findings could be silently dropped.
2. **No data ownership model.** The document says findings are "aggregated from workers" but doesn't specify what happens when two workers report the same finding with different confidences. The current approach (highest confidence wins) could discard a carefully-curated finding from an expert worker.
3. **No data retention policy.** Evidence accumulates without bound. After 10,000 missions, the evidence graph will be millions of nodes. No archival, no summarization, no TTL.
4. **Negative evidence.** There is no way to record "we checked and found nothing wrong" — which is arguably the most important result in tapeout. The absence of findings is not the same as negative evidence.

**Recommendation:**  
- Standardize finding ID generation: either deterministic IDs (content-hash-based) or platform-assigned IDs.  
- Add a finding conflict resolution strategy: explicit per-worker priority, not just max confidence.  
- Define data lifecycle policies: raw artifact retention, finding retention, mission archival.  
- Add a "checked_and_verified" finding type that records deliberate absence of issues.

**Suggested architecture change:** Introduce an `EvidenceController` service that mediates all finding writes — it assigns IDs, resolves conflicts according to policy, enforces schema, and records negative evidence alongside positive findings.

---

## 11. Mission Lifecycle

**Severity: MEDIUM**

1. **No watchdog timer.** A mission can remain in `planning` or `in_progress` indefinitely if a worker hangs or the dispatcher gets stuck. The `max_waves=100` bound helps but is a safety valve, not a timeout.
2. **Cancellation is unimplemented.** Section 4.6 describes future cancellation but the current state machine only has 6 states — no `cancelling` intermediate state. There is no mechanism to signal a running worker to stop.
3. **No conflict resolution.** Two simultaneous API calls for the same mission (e.g., cancel and resume) could race. No optimistic locking or state-machine guards.
4. **Recovery is undefined.** Section 4.8 describes recovery in general terms but doesn't specify which failures are transient vs permanent, how recovery state is persisted, or what happens to dependent tasks when an upstream task is being recovered.

**Recommendation:**  
- Add a `mission_timeout_seconds` field (default: 1 hour). Emit a warning event at 80% of timeout.  
- Implement cancellation with a two-phase protocol: (1) emit `mission.cancelling` event, (2) signal each running task to stop, (3) transition to `cancelled`.  
- Add optimistic concurrency control: include a `version` field on the mission dict and reject stale updates.  
- Define explicit failure categories (transient, permanent, unknown) with recovery actions for each.

**Suggested architecture change:** Replace the flat mission dict with a formal `MissionAggregate` object that encapsulates state transitions and enforces invariants. The LangGraph state should hold this aggregate rather than a bare dict.

---

## 12. Worker Lifecycle

**Severity: MEDIUM**

1. **No worker version pinning.** Missions do not specify `worker_version` constraints. A mission that ran successfully yesterday could fail today because a worker update changed behavior.
2. **Stub worker confusion.** The ConstraintWorker and STAWorker return `status: "blocked"` and `confidence: 0.0`. These tasks are marked `completed` (task status transitions to `completed` in `_execute_tasks`), not `failed`. This means the mission considers them successful, confidence drops artificially, and the evidence shows zero findings — a misleading signal.
3. **No worker maintenance window.** Workers that require database migration, model download, or license check-out have no way to signal "I need maintenance, don't dispatch to me." The health system only handles consecutive failures.
4. **No rolling upgrades.** When a worker version changes, there is no mechanism for gradual rollout (run 10% of tasks on new version, 90% on old) or rollback.

**Recommendation:**  
- Add `worker_version` to task input, validated at dispatch time against available worker versions.  
- Change stub workers to either (a) raise an exception (task fails), or (b) be excluded from task routing entirely. Do not let them complete as "blocked."  
- Add a `worker_maintenance` event type and a `maintenance_mode` state to the worker lifecycle.  
- Define a version compatibility matrix and a graceful deprecation policy.

**Suggested architecture change:** The Worker Registry should enforce a compatibility contract at registration time: every worker version must declare which mission schema versions it supports. The dispatcher rejects tasks with unsupported version combinations.

---

## 13. Evidence Model

**Severity: HIGH**

1. **No canonical finding identity.** The current code uses `finding_id` from the worker's result. The document adds `id` (from the `mission.py` evidence aggregation). These are not the same thing, and the dedup logic treats them interchangeably (`fid = finding.get("id", finding.get("finding_id"))`). This is fragile.
2. **Evidence graph in memory only.** NetworkX (Section 18.7) is in-memory. On a 1M-finding graph, the serialization/deserialization cost to/from SQLite at every graph query will be prohibitive. No query engine, no indexes, no graph partitioning.
3. **Confidence formula is arbitrary.** The `0.7^N` penalty has no empirical basis. Why 0.7? Why exponential? What does a confidence of 0.34 actually *mean* in terms of tapeout risk? Without calibration against real outcomes, confidence is theater.
4. **No evidence provenance for aggregated data.** The `_aggregated_from` field tracks which task IDs contributed, but there's no field-level provenance — which worker contributed which finding, which artifact backs which assertion.

**Recommendation:**  
- Standardize on a single finding identity scheme: content-addressed (hash of worker_id + finding_type + key parameters), assigned by the platform, not the worker.  
- Replace in-memory NetworkX with SQLAlchemy + PostgreSQL adjacency list (with recursive CTEs for graph traversal) or migrate to a native graph database (Neo4j) if evidence scale demands it.  
- Calibrate the confidence formula against real historical data before treating it as a decision signal. Publish confidence calibration curves.  
- Add field-level provenance tracking (each finding field records its source artifact SHA-256 and worker_id).

**Suggested architecture change:** Make the Evidence Fabric a standalone service with its own database, API, and schema. It becomes responsible for finding identity, deduplication, provenance, and query. The Mission layer writes to and reads from it through a well-defined interface — not through `mission.py` dict manipulation.

---

## 14. Knowledge Platform

**Severity: MEDIUM**

1. **Critical dependency for RAG, but optional in architecture.** The document lists the knowledge platform as a separate layer but also says "a vector store is optional for RAG." If RAG is used by any worker, the vector store becomes a hard dependency. There's no graceful degradation path.
2. **No freshness guarantees.** Knowledge ingested at revision N might be stale by revision N+5. The document mentions versioning but doesn't specify how workers know which knowledge version to query. A worker answering a question about an outdated constraint produces incorrect results.
3. **Ingestion pipeline is single-path.** The diagram shows a linear pipeline (Parser → Chunker → Embedding → Vector DB). Real VLSI knowledge requires different strategies per document type (semantic for specs, keyword for SDC, structured for Liberty). A single pipeline will fail on some types.
4. **RAG latency is unbounded.** A worker that queries the RAG pipeline cannot bound the response time. If the LLM back-end is slow, the worker waits. No timeout or fallback path is defined.

**Recommendation:**  
- Make the vector store a required dependency for any deployment that uses RAG-capable workers. Document the exact configuration.  
- Tie knowledge versions to design revisions: when a design revision is created, snapshot the relevant knowledge. Workers specify which revision's knowledge to query.  
- Design a multi-pipeline ingestion system with router: document type → selected parser → selected chunker → selected embedding model.  
- Add a per-query timeout and a fallback path (keyword-only search → cached answer → graceful error) to the RAG pipeline.

**Suggested architecture change:** Split Knowledge Platform into two tiers: Tier 1 (document store + keyword search — always available, no external deps) and Tier 2 (vector embeddings + RAG — requires vector DB + LLM). Workers can opt into Tier 2 but must handle its absence gracefully.

---

## 15. Tool Gateway

**Severity: HIGH**

1. **No license management.** EDA tools use license servers (FlexNet, LM-X, etc.). A tool invocation can hang waiting for a license checkout. The gateway has no license reservation, queue, or timeout escalation path. This will be the #1 production issue.
2. **No tool version resolution.** Worker A requires OpenROAD >= 8.0, Worker B requires < 8.0. The gateway has no mechanism to resolve this. Multiple versions cannot coexist without multiple installations.
3. **No output streaming.** The gateway returns a complete `ToolResult` after the tool exits. For long-running tools (synthesis, P&R), users wait minutes/hours without any intermediate feedback. The document mentions WebSocket streaming (Section 12.5) but the gateway doesn't support it.
4. **Custom script adapter is an RCE vector.** Arbitrary binary execution from an API call, even with input validation, is a security risk. No capability restrictions, no resource limits.

**Recommendation:**  
- Add a license pool abstraction to the Tool Gateway: acquire license (timeout if unavailable), run tool, release license. Emit events for license wait time.  
- Add per-tool version resolution: `tool_id + version_constraint → resolved binary path`. Maintain a tool registry with multiple versions installed.  
- Implement streaming mode: tool stdout/stderr lines → Tool Gateway → WebSocket hub → dashboard, with configurable buffer size.  
- Restrict the custom script adapter: only run scripts from a configured scripts directory, only with explicit admin approval, with resource limits enforced.

**Suggested architecture change:** The Tool Gateway should become an independent service (separate process at minimum) with its own process pool, license manager, and artifact store. The API server talks to it via gRPC or REST, not direct subprocess calls.

---

## 16. LLM Abstraction

**Severity: MEDIUM**

1. **Model routing is static.** The routing table (Section 9.4) shows hardcoded fallback chains. In production, routing should be dynamic based on real-time data: current latency per provider, error rates, cost budgets, quota availability. A static config will be wrong moments after deployment.
2. **Cost tracking is read-only.** The document tracks cost per request/mission/worker but doesn't specify any cost *enforcement*. What happens when a worker exceeds its per-mission LLM budget? The cost tracking is informative, not actionable.
3. **No content safety.** There's no mention of content moderation before sending prompts to LLMs or displaying responses. For an engineering platform, this may be acceptable, but a sentence acknowledging the choice (and any applicable data privacy regulations) is needed.
4. **Structured output retry could be expensive.** "Auto-retry with validation error feedback" (Section 9.6) could loop many times if the model struggles with a complex schema. Each retry costs time and money. No max retry bound is specified.
5. **Context caching strategy is undefined.** Section 9.10 mentions context caching (useful for large system prompts) but doesn't distinguish between Anthropic's server-side prompt caching (which requires specific header support) and local response caching. These are very different mechanisms.

**Recommendation:**  
- Design a dynamic routing system with pluggable strategies (latency-optimized, cost-optimized, availability-optimized) and live metrics feedback.  
- Add budget enforcement: when cost exceeds per-mission or per-worker threshold, the gateway returns a `budget_exceeded` error instead of forwarding to the LLM.  
- Explicitly state the data privacy stance: "Prompts may be sent to third-party LLM providers. No proprietary design data should be included in prompts" (or add a local-only enforcement option).  
- Bound structured output retries (recommend: max 3).  
- Specify which caching mechanism applies to which scenario, with configuration flags.

**Suggested architecture change:** The LLM Gateway should expose a readiness endpoint that reports current provider health. The Model Router subscribes to health events and adjusts routing tables dynamically — no config reload needed.

---

## 17. Event Architecture

**Severity: HIGH**

1. **In-memory event bus loses events on restart.** The current event system accumulates events in a list in the LangGraph state. If the process crashes between `emit()` and `save_event()`, events are lost. Even with persistence, events in transit (not yet flushed) are gone.
2. **SSE is single-server only.** SSE connections are bound to the server process that handled the initial HTTP request. Behind a load balancer, a client reconnecting after server restart may land on a different instance and miss events.
3. **No event schema versioning.** Event types are strings. If the `data` payload format changes (e.g., adding a required field), older consumers break silently. There's no schema registry, no backward-compatibility checks.
4. **No event ordering guarantee.** Events are ordered within a mission (appended to `state["events"]`) but there's no global ordering. Cross-mission analytics require timestamp-based ordering, which is unreliable with clock skew.
5. **No subscription filtering.** SSE clients receive all events or events filtered by mission_id. There's no content-based filtering (e.g., "only errors," "only my teams' missions").

**Recommendation:**  
- Add a write-ahead log for events before they enter the LangGraph state. Persist events synchronously, then emit asynchronously.  
- Use a pub/sub bridge for SSE distribution in multi-instance deployments: server A publishes to Redis → server B receives and forwards to its SSE connection.  
- Add an event schema registry with versioned schemas and a consumer compatibility check.  
- Add filtering options to the SSE endpoint: `event_type`, `severity`, `worker_id`, `design_id`.

**Suggested architecture change:** Extract event management from the orchestration package into a standalone `EventStore` service with its own database connection, schema registry, and subscription management. The LangGraph nodes write events to the `EventStore` but don't own the event list themselves.

---

## 18. Deployment Architecture

**Severity: HIGH**

1. **K8s manifests are placeholders.** The document includes illustrative YAML snippets but no real deployment configurations: no ConfigMaps for environment-specific config, no PVC templates for database persistence, no HPA for autoscaling, no PodDisruptionBudget for HA, no NetworkPolicy for isolation.
2. **No CI/CD pipeline.** There's no mention of how WEFT itself is built, tested, and deployed. The roadmap says "Phase 10: Production Deployments" as if it's a single milestone, but CI/CD should be in place from Phase 2 onward.
3. **No environment strategy.** Dev/staging/production environments are not discussed. How do you test a new worker version without affecting production? How do you validate a mission engine upgrade?
4. **No database migration strategy for multi-user deployments.** Alembic is mentioned for PostgreSQL migrations, but there's no schema migration for the SQLite → PostgreSQL transition, no rollback plan, no zero-downtime migration approach.
5. **No backup/recovery procedure.** For a platform that stores mission evidence and artifacts, losing the database is catastrophic. No backup strategy, no RPO/RTO targets.

**Recommendation:**  
- Create complete, production-ready K8s manifests as part of the deployment documentation, not as placeholders.  
- Establish CI/CD from Phase 2: a GitHub Actions workflow that runs tests, builds containers, and deploys to a dev environment.  
- Define a 3-environment strategy (dev, staging, prod) with promotion gates.  
- Document the database migration path: export SQLite → seed PostgreSQL → Alembic migrations → dual-write verification → cutover.  
- Define backup strategy: automated daily DB snapshots, artifact store replication, recovery runbook with RTO/RPO targets.

**Suggested architecture change:** Add a `deploy/` directory at the project root with environment-specific subdirectories (`deploy/dev/`, `deploy/staging/`, `deploy/prod/`), each containing complete, validated configurations. The CI/CD pipeline uses these configurations directly — no manual "docs-to-config" translation.

---

## 19. Developer Experience

**Severity: MEDIUM**

1. **SDK and CLI are Phase 10 items.** The Python SDK and CLI are scheduled at the very end of the roadmap. This means for the first 12+ months, every interaction with WEFT requires either the dashboard UI or raw API calls. This creates a poor developer experience and discourages automation.
2. **No worker scaffolding tool.** The "2 hours to new worker" success criterion has no supporting tooling. No cookiecutter template, no `weft worker init` command, no example worker to fork. Two hours is unrealistic without these.
3. **No local dev mode for workers.** A developer building a new worker needs to start the entire WEFT server stack to test their worker. There's no "worker standalone" mode that runs a worker outside the platform with mock dependencies.
4. **No documentation strategy.** The document mentions "self-documenting" as a principle but the only documentation artifacts are a few SKILL.md files and this architecture document. No API docs, no developer guide for new workers, no tutorials.
5. **No error message quality standard.** Error messages currently propagate raw Python exceptions (e.g., `str(exception)[:500]`). Users see stack traces and implementation details, not actionable error messages.

**Recommendation:**  
- Move SDK and CLI from Phase 10 to Phase 2. A minimal Python SDK (`weft.Client(url, api_key)`) and a basic CLI (`weft run goal.json`) are essential for early adoption.  
- Create a worker cookiecutter template before onboarding the second worker developer.  
- Support standalone worker execution: `python my_worker.py --standalone --input test_fixture.json` runs outside the platform and produces a result file.  
- Adopt a docs-as-code strategy: API docs auto-generated from FastAPI, a developer guide in the repo, tested examples as part of CI.  
- Implement an error message standard: every public endpoint returns structured errors with user-facing messages, error codes, and links to documentation.

**Suggested architecture change:** Add a `weft/` Python package at the project root (the SDK) that all platform components use internally and external consumers can pip-install. This prevents the common anti-pattern where the internal API differs from the public API.

---

## 20. Testability

**Severity: HIGH**

1. **No integration test infrastructure.** The 47 unit tests test the mission engine in isolation, but there are no integration tests that exercise the full stack (API → LangGraph → Registry → Worker → Persistence → Evidence). The 14 E2E tests are a start, but what do they cover?
2. **No worker test harness.** Testing a worker requires either (a) the real EDA tools, or (b) mocking at the wrong level. There's no test fixture framework for workers, no standard way to provide mock tool outputs, no way to assert on the evidence bundle produced.
3. **No contract tests.** With 16 layers, there are 15 inter-layer boundaries. None have contract tests. When the Mission Layer changes its evidence format, nothing catches the breakage until the Evidence Explorer dashboard breaks.
4. **No performance/load tests.** The success criterion "P95 < 200ms for all API endpoints" has no test infrastructure to verify it. No benchmark suite, no regression gate.
5. **Mission replay is described as a feature but not used for testing.** Replay could be a powerful testing tool: run mission on old input, compare against recorded output, detect regressions. But this is only described as a UI feature, not a testing strategy.

**Recommendation:**  
- Create an integration test suite that runs against a real (but ephemeral) WEFT instance: start server, create mission, verify lifecycle, check persistence.  
- Build a worker test harness that provides mock tool outputs and validates the worker's EvidenceBundle against the result schema.  
- Add contract tests for each inter-layer boundary using a tool like Pact or at minimum schema-based assertions.  
- Add a performance test suite using locust or k6, run as part of CI with regression gates.  
- Use mission replay as a regression testing tool: after each platform change, replay a set of reference missions and verify bit-identical output.

**Suggested architecture change:** Create a `tests/` directory structure that mirrors the project structure itself: `tests/unit/`, `tests/integration/`, `tests/contract/`, `tests/performance/`, and `tests/replay/`. Each has its own conftest.py with appropriate fixtures and markers.

---

## Architecture Score

| Category | Score | Rationale |
|---|---|---|
| Completeness | 70/100 | All 20 sections present but depth varies wildly (Vision: thorough, Security: placeholder) |
| Internal Consistency | 65/100 | Layer diagram vs section naming mismatch; current/future blur |
| Practicality | 60/100 | Some sections (Security, Deployment, Scalability) are aspirational with no migration path |
| Innovation | 80/100 | Evidence-first approach, mission lifecycle, and layer separation are well-conceived |
| **Overall** | **68/100** | **Solid conceptual foundation with critical gaps in security, deployment, and failure isolation** |

---

## Risk Assessment

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **R1: Security breach (no auth)** | High | Critical | Add authentication before any multi-user deployment |
| **R2: Process crash kills all missions** | Medium | Critical | Extract workers to subprocess isolation |
| **R3: LLM cost overrun** | Medium | High | Add budget enforcement, not just tracking |
| **R4: EDA tool license starvation** | High | High | Add license pool to Tool Gateway |
| **R5: SSE breaks behind load balancer** | Medium | High | Add Redis pub/sub bridge |
| **R6: Finding dedup silently drops data** | Medium | Medium | Standardize finding identity scheme |
| **R7: Knowledge staleness misleads workers** | Medium | Medium | Version knowledge with design revisions |
| **R8: Data loss on process restart** | Medium | Critical | Add write-ahead log for events |
| **R9: SQLite write contention** | Medium | High | Migrate to PostgreSQL before multi-team use |
| **R10: Worker version incompatibility** | Medium | Medium | Add version pinning to missions |

**Overall Risk Rating: HIGH** — The architecture is well-suited for a single-developer local prototype but has unacceptable risks for production deployment. Security alone is a blocker.

---

## Technical Debt Estimate

| Category | Lines (est.) | Weeks (est.) | Description |
|---|---|---|---|
| **Missing security** | 3,000 | 3 | Auth, RBAC, secrets, encryption, audit |
| **Worker isolation** | 2,000 | 3 | Subprocess/container runtime, health, resource limits |
| **Tool Gateway with license mgmt** | 2,500 | 4 | Adapter framework, license pool, streaming, sandbox |
| **Event system with persistence** | 1,500 | 2 | Write-ahead log, SSE bridging, schema registry |
| **Database migration** | 1,000 | 2 | SQLite → PostgreSQL, Alembic, backup strategy |
| **Test infrastructure** | 2,000 | 3 | Integration tests, contract tests, worker harness |
| **SDK and CLI (moved from Phase 10)** | 1,500 | 2 | Python SDK, basic CLI, documentation |
| **CI/CD pipeline** | 500 | 1 | Build, test, deploy automation |
| **Developer tooling** | 1,000 | 2 | Worker scaffolding, standalone mode, error standards |
| **Evidence Fabric as service** | 3,000 | 4 | Extract from mission.py, standalone DB, query API |
| **Architecture enforcement** | 500 | 1 | Import linter, layer boundary checker |
| **Total estimated debt** | **~18,500** | **~27 weeks** | |

---

## Top 10 Architectural Improvements

1. **Security foundation.** Add authentication (JWT), RBAC, secrets management, TLS, and input validation to the API layer. This is non-negotiable before any multi-user use. *[Priority: Critical, Effort: 3 weeks]*

2. **Worker process isolation.** Extract worker execution from `ThreadPoolExecutor` into an abstract `WorkerRuntime` that supports subprocess backend (default) and container backend (production). Add resource limits and crash isolation. *[Priority: Critical, Effort: 3 weeks]*

3. **Standardize the Evidence service.** Replace `mission.py`'s in-place dict manipulation with a formal `EvidenceController` that owns finding identity, deduplication, provenance, and query. Use deterministic (content-addressed) finding IDs. *[Priority: High, Effort: 4 weeks]*

4. **Tool Gateway with license management.** Build the Tool Gateway as a standalone service with adapter registration, license pool management, output streaming, and per-invocation sandboxing. *[Priority: High, Effort: 4 weeks]*

5. **Event system with persistence.** Add a write-ahead log for mission events before in-memory buffering. Implement Redis pub/sub bridging for SSE distribution in multi-instance deployments. Add event schema versioning. *[Priority: High, Effort: 2 weeks]*

6. **Dynamic LLM Model Router.** Replace static routing tables with a dynamic router that responds to live provider health, latency, and cost data. Add budget enforcement (not just tracking). *[Priority: Medium, Effort: 3 weeks]*

7. **Enforce layer boundaries.** Add an import linter to the CI pipeline that rejects upward/diagonal imports. Restructure code into namespace packages with controlled exports. *[Priority: Medium, Effort: 1 week]*

8. **Contract test framework.** Define schema-based contracts for each inter-layer boundary. Add automated contract verification to CI. *[Priority: Medium, Effort: 2 weeks]*

9. **Knowledge versioning.** Tie knowledge snapshots to design revisions. Add per-query fallback paths for RAG pipeline failures. *[Priority: Medium, Effort: 3 weeks]*

10. **Developer experience: SDK + CLI + scaffolding.** Move these from Phase 10 to immediate. A minimal Python SDK, a functional CLI, and a worker cookiecutter template are prerequisites for platform adoption. *[Priority: High, Effort: 2 weeks]*

---

## Implementation Priorities — Next 6 Months

The roadmap should be reorganized from 10 phases (currently focused on feature delivery) into the following priority-pipeline, where each track advances independently:

```
Month 1-2: Security + Isolation (Gate: production-safe for single team)
  ├── Security: auth, RBAC, TLS, input validation
  ├── Worker isolation: subprocess runtime, crash isolation
  ├── SDK + CLI: minimal Python client, weft command
  └── CI/CD: test automation, Docker build, dev deployment

Month 2-4: Service Extraction (Gate: multi-process deployable)
  ├── Evidence Fabric as standalone service
  ├── Tool Gateway with license management
  ├── Event system with persistence + SSE bridging
  └── PostgreSQL migration prep

Month 4-6: Platform Maturation (Gate: multi-team production-ready)
  ├── Dynamic LLM Router with budget enforcement
  ├── Knowledge Platform: versioning + multi-pipeline ingestion
  ├── Contract tests + integration test suite
  ├── Developer tooling: worker scaffolding, standalone mode
  └── K8s deployment: complete manifests, HPA, backup strategy
```

**Key dependency:** Security infrastructure must be complete before any multi-user or network-exposed deployment. Everything else can be parallelized within the tracks.

---

## Summary

The WEFT v2 Architecture Specification is a **comprehensive and well-structured document** that correctly identifies the key architectural concerns for an evidence-first multi-agent platform. Its strengths are in the mission lifecycle, evidence model, worker abstraction, and layered thinking.

However, the document exhibits a **significant gap between its layered architecture ideal and the current monolithic reality**. The single-process design, absence of security, in-memory event bus, and lack of worker isolation are critical issues that must be addressed before WEFT can be considered production-ready.

The 10-phase roadmap is **optimistic in ordering** — it defers essential infrastructure (CI/CD, security, deployment) to Phase 10 while front-loading features (Skill Platform, UI). The revised priority pipeline above rearranges work to deliver a secure, isolatable core first, then add platform features on top.

**Bottom line:** The architecture is solid conceptually but needs a ~6-month focused investment in security, process isolation, and infrastructure before the feature roadmap in the document becomes viable for team-scale deployment. The document should be revised to reflect this dependency ordering, and the "Foundation" phase should be explicitly split into "Foundation — Features" (current) and "Foundation — Infrastructure" (Phase 1.5, proposed).

---

*End of Architecture Readiness Review*
