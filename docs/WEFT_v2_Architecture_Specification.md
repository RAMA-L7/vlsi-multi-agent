# WEFT v2 Platform Architecture Specification

**Workflow Evidence Fabric for Tapeout** — Enterprise-Grade AI Engineering Platform for Semiconductor Design Automation

| | |
|---|---|
| **Document Status** | Draft v0.2 |
| **Target Audience** | Platform engineers, worker developers, infrastructure teams |
| **Planning Horizon** | 12–24 months |
| **Current Codebase** | LangGraph v1.2.10, FastAPI, SQLite, deterministic synthesis worker |

---

## Table of Contents

1. [Vision](#section-1-vision)
2. [Layered Architecture](#section-2-layered-architecture)
3. [Core Objects](#section-3-core-objects)
4. [Mission Engine](#section-4-mission-engine)
5. [Worker Platform](#section-5-worker-platform)
6. [Skill Platform](#section-6-skill-platform)
7. [Tool Gateway](#section-7-tool-gateway)
8. [Knowledge Platform](#section-8-knowledge-platform)
9. [LLM Platform](#section-9-llm-platform)
10. [Evidence Fabric](#section-10-evidence-fabric)
11. [Memory](#section-11-memory)
12. [Event System](#section-12-event-system)
13. [Security](#section-13-security)
14. [Observability](#section-14-observability)
15. [UI Architecture](#section-15-ui-architecture)
16. [Deployment](#section-16-deployment)
17. [Project Structure](#section-17-project-structure)
18. [Technology Decisions](#section-18-technology-decisions)
19. [Roadmap](#section-19-roadmap)
20. [Architecture Diagrams](#section-20-architecture-diagrams)

---

## Section 1: Vision

### Mission

WEFT is an open, extensible orchestration platform for semiconductor design automation. It enables engineering teams to define, execute, and learn from multi-agent workflows that produce **verifiable evidence** at every stage of the silicon tapeout lifecycle.

### Vision

Every VLSI design decision — from synthesis constraints to STA closure — is backed by a **provable chain of evidence**: deterministic tools, AI-assisted planning, and human review, all woven into an auditable fabric that survives to tapeout and beyond.

### Design Philosophy

1. **Evidence First** — Every execution artifact is a first-class object with provenance, confidence, and traceability. Nothing is ephemeral.
2. **Deterministic by Default, AI by Explicit Choice** — Core engineering workflows (synthesis, STA, DRC) run deterministic pipelines. AI (LLMs, RAG) is layered on top only where it adds measurable value.
3. **Pluggable Everything** — Workers, skills, tools, LLM providers, and knowledge sources are all pluggable. The platform never hard-codes a provider.
4. **Local-First, Scale-Out Later** — Every component runs on a developer laptop. Kubernetes-scale deployment is an operational choice, not an architectural dependency.
5. **Fail Gracefully** — Every system boundary has a defined failure mode. Stub workers return structured "not implemented" responses. Timeouts have configurable retry policies. The platform never hangs.

### Core Principles

| Principle | Meaning |
|---|---|
| **No Black Boxes** | Every decision recorded as a trajectory with step-by-step reasoning. |
| **Vendor Neutral** | No single LLM, EDA tool, or cloud provider is required. All integrations are abstracted behind interfaces. |
| **Backward Compatible** | Existing workers (synthesis-regression-agent) continue to work unchanged as WEFT evolves. |
| **Incremental Adoption** | Teams adopt one worker at a time. The platform works with 1 worker or 100. |
| **Observable by Default** | Every mission, task, event, and evidence item is queryable via API and dashboard. |
| **Self-Documenting** | Schemas, contracts, and metadata are machine-readable and versioned alongside code. |

### Non-Goals

- WEFT is **not** a replacement for EDA tools (OpenROAD, Innovus, PrimeTime). It orchestrates them.
- WEFT is **not** an LLM application framework. It wraps LLM calls behind a gateway with fallbacks and cost tracking.
- WEFT is **not** a build system (Make, Bazel). Missions are higher-level workflows that may invoke builds.
- WEFT is **not** a database. The persistence layer uses SQLite/PostgreSQL for state; a vector store is optional for RAG.

### Success Criteria

| Criterion | Threshold |
|---|---|
| **Worker Count** | 20+ registered workers across 5+ VLSI domains |
| **Mission Reliability** | 99% of missions complete without human intervention |
| **Mean Time to New Worker** | < 2 hours from concept to registered worker |
| **Evidence Traceability** | Every finding links to source artifacts with SHA-256 provenance |
| **LLM Cost Control** | < $0.01 per mission (average), with per-model cost attribution |
| **Dashboard Latency** | P95 < 200ms for all API endpoints |
| **Adoption** | 3+ design teams using WEFT in production tapeout flows |

---

## Section 2: Layered Architecture

WEFT is organized into 16 layers, each with a single responsibility. Layers communicate through defined interfaces. No layer imports from a sibling layer — all cross-layer communication flows through the API or event bus.

```
┌─────────────────────────────────────────────────────────┐
│                    Presentation Layer                     │
│              (React SPA, CLI, VS Code Ext)               │
├─────────────────────────────────────────────────────────┤
│                      API Layer                           │
│         (FastAPI REST, SSE, WebSocket, GraphQL)          │
├─────────────────────────────────────────────────────────┤
│                    Mission Layer                          │
│            (Lifecycle, DAG, Aggregation)                  │
├─────────────────────────────────────────────────────────┤
│                 Orchestration Layer                       │
│     (LangGraph StateGraph, routing, scheduling)          │
├─────────┬─────────┬─────────┬─────────┬─────────────────┤
│ Planning│ Worker  │  Skill  │  Tool   │   Knowledge     │
│  Layer  │  Layer  │ Platform│ Gateway │   Platform      │
├─────────┴─────────┴─────────┴─────────┴─────────────────┤
│                  Evidence Fabric                          │
│         (Graph, Lineage, Provenance, Audit)              │
├─────────────────────────────────────────────────────────┤
│    Memory Layer    │    Policy Engine    │    Event Sys   │
├────────────────────┴────────────────────┴───────────────┤
│    LLM Gateway         │    Persistence Layer            │
│  (LiteLLM, fallbacks,  │  (SQLite/PostgreSQL, S3, cache) │
│   cost tracking)       │                                 │
├────────────────────────┴─────────────────────────────────┤
│                 Infrastructure Layer                       │
│     (Docker, K8s, secrets, networking, volumes)          │
└─────────────────────────────────────────────────────────┘
```

### 2.1 Presentation Layer

**Purpose:** Human interface to WEFT.

**Responsibilities:**
- Render mission dashboards, worker status, evidence explorer
- Provide real-time mission streaming via SSE/WebSocket
- Surface mission replay, agent graph visualization
- Host knowledge explorer (RAG search UI)
- Provide tool monitor (live EDA tool output)

**Interfaces:**
- All data fetched via REST API (FastAPI)
- Real-time updates via SSE (mission events) and WebSocket (tool output streaming)
- Static assets served by FastAPI or CDN

**Extension Points:**
- Plugin React components per worker type (worker-specific result renderers)
- Custom dashboard widgets registered at build time

**Failure Boundaries:**
- UI is read-only; API failures show toast notifications, never block user
- SSE reconnects automatically with exponential backoff

**Expected Technologies:** React 18+, TypeScript, Vite, React Router, Tailwind CSS, D3.js (graph visualization), Monaco Editor (SDC/log review)

### 2.2 API Layer

**Purpose:** Unified entry point for all platform capabilities.

**Responsibilities:**
- REST endpoints for missions, workers, evidence, knowledge, admin
- SSE endpoint for event streaming
- Authentication/authorization middleware
- Request validation, rate limiting, error standardization

**Interfaces:**
- FastAPI route handlers → Mission Layer, Worker Registry, Evidence Fabric
- Middleware hooks for auth, logging, tracing

**Extension Points:**
- Custom route handlers registered via plugin system
- Middleware stack extensible via FastAPI middleware pattern

**Failure Boundaries:**
- All errors return structured JSON (`{error, detail, request_id}`)
- 500s are caught, logged, and returned as 500 with correlation ID
- Downstream layer failures are translated to HTTP 503 with detail

**Expected Technologies:** FastAPI, Pydantic v2, uvicorn, gunicorn (prod)

### 2.3 Mission Layer

**Purpose:** Top-level orchestration unit — a Mission defines what to achieve and tracks end-to-end lifecycle.

**As currently implemented in `orchestration/mission.py`:**
- 6 mission statuses: `created → planning → in_progress → completed | failed | cancelled`
- Task dependency graph with DAG resolution (Kahn's algorithm)
- Evidence aggregation with finding deduplication
- Confidence calculation with failure penalty (0.7^N)
- Summary generation

**Responsibilities:**
- Mission lifecycle state machine
- Task dependency graph validation (cycle detection, deadlock detection)
- Evidence collection and aggregation from completed tasks
- Confidence scoring across all worker results
- Mission-level summary generation

**Interfaces:**
- `new_mission()`, `new_task()`, `transition_mission()`, `transition_task()` — lifecycle API
- `get_ready_tasks()`, `topological_task_order()` — scheduling API
- `aggregate_evidence()`, `calculate_confidence()` — evidence API
- `detect_deadlock()` — health API

**Dependencies:** None (pure dict operations, no external imports)

**Extension Points:**
- Custom aggregators for domain-specific evidence merging
- Custom confidence formulas per mission type

**Failure Boundaries:**
- Deadlock detection catches 3 patterns: failed deps, missing deps, cycles
- Non-terminal tasks prevent mission completion
- Error field captures first failure reason

**Expected Technologies:** Current implementation (no changes needed)

### 2.4 Orchestration Layer

**Purpose:** Execute the mission lifecycle through LangGraph state machine — the brain of WEFT.

**As currently implemented in `orchestration/graph.py`:**
- 4-node StateGraph: `plan_mission → execute_tasks → aggregate_evidence → generate_summary`
- ThreadPoolExecutor for parallel task execution within a wave
- Dynamic worker dispatch via registry (not hardcoded edges)
- Retry with configurable max_retries and reset-to-pending

**Responsibilities:**
- Graph-based execution of mission lifecycle
- Parallel task dispatch respecting dependency DAG
- Worker process isolation and lifecycle management
- Retry, timeout, and health tracking at the task level
- State propagation between lifecycle phases

**Interfaces:**
- `run_mission(goal) → MissionState`
- `get_compiled_app() → CompiledStateGraph`
- LangGraph StateGraph nodes as callable functions

**Dependencies:** LangGraph, orchestration.mission, orchestration.worker_registry

**Extension Points:**
- Additional graph nodes injected via middleware pattern
- Custom subgraphs for mission-type-specific logic
- Pre/post execution hooks at each graph node

**Failure Boundaries:**
- Wave loop bounded by max_waves=100 (safety bound)
- Per-task timeout via ThreadPoolExecutor timeout
- Deadlock detection per wave
- Task failure does not fail entire mission (partial completion supported)

**Expected Technologies:** LangGraph v1.2.10+ (current), Python 3.10+

### 2.5 Planning Layer

**Purpose:** Translate a high-level goal into an ordered set of tasks with dependency edges.

**As currently implemented in `orchestration/supervisor.py`:**
- 4 routing strategies: explicit tasks list, single worker, multiple workers, auto-discover via registry
- Health filtering (unhealthy workers are skipped with TASK_SKIPPED event)
- Per-task timeout and retry budget from goal or registry metadata

**Responsibilities:**
- Goal analysis → task decomposition
- Worker capability matching
- Dependency inference between tasks
- Resource budget allocation (timeout, retries, priority)

**Interfaces:**
- `plan_mission_node(state) → dict` (LangGraph node)
- `_task_input_from_goal(goal)` — clean worker input extraction

**Dependencies:** Worker Registry (capability discovery)

**Extension Points:**
- Custom planners for domain-specific scheduling (e.g., floorplan-optimized ordering)
- LLM-based planner for ambiguous goals (future)
- Template-based planning for common mission types (synthesis regression, STA sweep)

**Failure Boundaries:**
- Unknown workers → mission failure with descriptive error
- No capable workers → mission failure with available worker list
- Malformed goal → mission failure via exception boundary

**Expected Technologies:** Current implementation, future LLM planner via LiteLLM

### 2.6 Worker Layer

**Purpose:** Execute domain-specific engineering work. Each worker is a self-contained package.

**As currently implemented in `orchestration/workers/`:**
- `BaseWorker` ABC with `worker_id`, `worker_name`, `description`, `run()`, `can_handle()`, `worker_metadata()`
- `SynthesisWorker` — wraps existing deterministic `SynthesisRegressionAgent` (no subprocess)
- `ConstraintWorker` — stub returning structured "not implemented" response
- `STAWorker` — stub returning structured "not implemented" response
- Workers registered via `WorkerRegistry.register()`

**Responsibilities:**
- Accept a JobPackage-like input dict
- Execute domain-specific analysis (deterministic or AI-assisted)
- Return an EvidenceBundle-like result dict
- Declare capabilities, required inputs, and metadata

**Interfaces:**
- `BaseWorker.__init__(task: dict, work_dir: str)`
- `BaseWorker.run() → dict`
- `BaseWorker.can_handle(task) → bool`
- `BaseWorker.worker_metadata() → dict`

**Extension Points:**
- Register any subclass of BaseWorker — no supervisor changes needed
- Workers can be pip packages (plugin architecture, future)
- Hybrid workers: deterministic core + LLM enhancement via LLM Gateway

**Failure Boundaries:**
- Worker exception → task failed → retry (if retries remaining) → permanent failure
- Timeout → task failed → retry
- Stub workers return structured failures (not crashes)

**Expected Technologies:** Python 3.10+ (current), future polyglot via subprocess/container

### 2.7 Skill Platform

**Purpose:** Reusable, composable processing units that workers are built from.

**As currently prototyped in `agents/synthesis-regression-agent/skills/`:**
- `manifest-preflight/` — validate input manifests
- `qor-delta-analysis/` — QoR comparison between revisions
- `synthesis-log-normalizer/` — normalize synthesis log formats
- `hierarchical-regression-attribution/` — cross-reference SDC diff + warning diff + QoR
- `bounded-experiment-planning/` — experiment plan generation

**Responsibilities:**
- Encapsulate a single domain operation with defined inputs/outputs
- Declare JSON Schema for both input and output contracts
- Be independently testable (unit tests per skill)
- Be composable into worker pipelines

**Interfaces:**
- `SkillPackage.run(inputs: dict) → dict` (standardized interface)
- `SkillPackage.input_schema → dict` (JSON Schema)
- `SkillPackage.output_schema → dict` (JSON Schema)
- `SkillPackage.metadata → dict` (version, author, dependencies)

**Extension Points:**
- Skills can be shared across workers (e.g., manifest-preflight used by every worker)
- Skills can be chained: output of skill A → input of skill B
- Skills can be swapped without worker code changes (interface-based)

**Failure Boundaries:**
- Schema validation at skill boundary (reject invalid input/output)
- Skill timeout handled by caller worker
- Partial results supported for long-running skills

**Expected Technologies:** Python, JSON Schema, pytest (testing), pip (packaging)

### 2.8 Tool Gateway

**Purpose:** Unified interface for deterministic EDA tools and custom scripts.

**Responsibilities:**
- Abstract tool invocation (subprocess, container, remote API)
- Standardize input formatting (SDC, Tcl, JSON)
- Capture stdout/stderr, exit codes, timing
- Transform tool output into Evidence-compatible findings
- Provide file system isolation per tool invocation

**Interfaces:**
- `ToolGateway.run(tool_id: str, inputs: dict, work_dir: str) → ToolResult`
- `ToolResult` — `{stdout, stderr, exit_code, duration_ms, artifacts: [Artifact]}`

**Extension Points:**
- New tool adapters registered via `ToolGateway.register_adapter(tool_id, adapter_class)`
- Custom artifact parsers per tool type
- MCP (Model Context Protocol) adapters for AI-assisted tools

**Failure Boundaries:**
- Non-zero exit → failed ToolResult with stderr captured
- Timeout → ToolResult with `exit_code=-1` and timeout signal
- Missing tool binary → ToolResult with structured error

**Expected Technologies:** Python subprocess, Docker SDK, MCP protocol

### 2.9 Knowledge Platform

**Purpose:** Store, index, and retrieve VLSI engineering knowledge.

**Responsibilities:**
- Ingest documents (datasheets, PDK docs, design specs, ECO notes, Slack archives)
- Parse domain-specific formats (SDC, Tcl, Liberty, LEF/DEF, Verilog)
- Generate embeddings for semantic search
- RAG pipeline for LLM-enhanced retrieval
- Version knowledge alongside design revisions

**Interfaces:**
- `KnowledgeStore.ingest(document: Document) → KnowledgeId`
- `KnowledgeStore.search(query: str, filters: dict) → list[KnowledgeChunk]`
- `KnowledgeStore.get( knowledge_id) → Document`
- `RAGPipeline.query(question: str, context: list[KnowledgeChunk]) → Answer`

**Extension Points:**
- Custom parsers per document type (registered via parser plugin API)
- Embedding model swappable via configuration
- Vector database backend swappable

**Failure Boundaries:**
- Ingestion failure → error returned, document skipped
- RAG timeout → fallback to keyword-only search
- Vector DB unavailable → degrade to database-level search

**Expected Technologies:** LangChain/LlamaIndex (RAG orchestration), ChromaDB/Qdrant (vector store), sentence-transformers (embeddings), Unstructured.io (document parsing)

### 2.10 Evidence Fabric

**Purpose:** The persistent, queryable graph of all evidence produced by WEFT.

**Responsibilities:**
- Store every Finding with full provenance (source worker, task, mission, timestamp)
- Maintain artifact lineage (which revision → which tool → which finding)
- Support graph traversal (what findings depend on this artifact?)
- Provide confidence scoring and propagation
- Enable audit replay (reconstruct the state of any mission at any point)
- Support temporal queries (findings from last N runs, by date range)

**Interfaces:**
- `EvidenceGraph.add_finding(finding, provenance) → FindingId`
- `EvidenceGraph.trace(finding_id) → Lineage` (full provenance walk)
- `EvidenceGraph.query(filter) → list[Finding]`
- `EvidenceGraph.compare(mission_a, mission_b) → Diff` (mission comparison)

**Extension Points:**
- Custom evidence processors (aggregators, summarizers, anomaly detectors)
- External evidence ingestion (import findings from non-WEFT tools)
- Export to compliance formats

**Failure Boundaries:**
- Write failures are non-critical (mission completes without evidence persistence)
- Read failures degrade to in-memory evidence from mission state
- Graph integrity checked on read (missing nodes logged, not fatal)

**Expected Technologies:** NetworkX (in-memory graph), SQLite/PostgreSQL (persistent graph), JSON serialization for exchange

### 2.11 Memory Layer

**Purpose:** Contextual state shared across missions, workers, and sessions.

**Responsibilities:**
- Mission memory: current task state, intermediate results
- Worker memory: cached computations, reusable analysis
- Shared context: design-specific knowledge accumulated across missions
- Session memory: user-specific state (dashboards, filters, preferences)
- Persistent memory: knowledge that survives restarts

**Interfaces:**
- `MemoryStore.get(namespace, key) → Any`
- `MemoryStore.set(namespace, key, value, ttl) → None`
- `MemoryStore.delete(namespace, key) → None`
- `MemoryStore.search(namespace, query) → list`

**Extension Points:**
- Custom memory backends (Redis, PostgreSQL, in-memory)
- Namespace isolation policies per tenant/user

**Failure Boundaries:**
- Memory miss → returns None (not an error)
- Backend failure → cache disabled, operations continue
- TTL expiration → automatic cleanup

**Expected Technologies:** Redis (session/worker memory), SQLite/PostgreSQL (persistent memory), disk cache (artifact cache)

### 2.12 Policy Engine

**Purpose:** Enforce organizational rules across all WEFT operations.

**Responsibilities:**
- Approval workflows (human-in-the-loop gates)
- Resource quotas (max concurrent missions, per-user limits)
- Compliance rules (required evidence before tapeout signoff)
- Retention policies (evidence lifecycle, log rotation)
- Rate limiting on tool/LLM usage

**Interfaces:**
- `PolicyEngine.evaluate(action: str, context: dict) → PolicyResult`
- `PolicyEngine.register_policy(policy: Policy) → None`
- `PolicyEngine.list_policies() → list[Policy]`

**Extension Points:**
- Custom policies defined as Python classes or rule DSL
- Policy chaining (all policies must pass for action to proceed)
- External policy provider integration (Open Policy Agent)

**Failure Boundaries:**
- Policy engine unavailable → configurable default (deny or allow)
- Policy evaluation error → rejection with error detail
- Circular policy references → detection and rejection

**Expected Technologies:** Python (policy definitions), Open Policy Agent (future), Rule DSL (custom)

### 2.13 Event System

**Purpose:** Real-time event distribution across all WEFT components.

**Details in [Section 12](#section-12-event-system).**

### 2.14 LLM Gateway

**Purpose:** Abstraction layer over all LLM providers with cost tracking, fallbacks, and structured outputs.

**Details in [Section 9](#section-9-llm-platform).**

### 2.15 Persistence Layer

**Purpose:** Durable storage for all WEFT state.

**As currently implemented in `orchestration/persistence.py`:**
- SQLite with WAL mode
- `missions` table with JSON serialization for tasks/evidence
- `mission_events` table with event_type, data, timestamp
- `save_mission()` — UPSERT
- `load_mission()`, `list_missions()`, `delete_mission()`
- `get_mission_stats()` — aggregate statistics
- Shared database with existing dashboard tables

**Responsibilities:**
- Mission state persistence (CRUD)
- Event persistence
- Evidence storage
- User preferences and session state
- Schema migration management

**Interfaces:**
- `init_mission_schema()`, `save_mission()`, `load_mission()`, `list_missions()`, `delete_mission()`
- `save_event()`, `list_events()`
- `get_mission_stats()`

**Extension Points:**
- Database backend swappable via connection factory (SQLite → PostgreSQL)
- Migration system via Alembic for schema evolution
- Read replicas for dashboard queries

**Failure Boundaries:**
- Write failure → mission completes in-memory, persist queued for retry
- Connection failure → connection pooling retries with backoff
- Schema mismatch → detected at startup via migration check

**Expected Technologies:** SQLite (dev/single-user), PostgreSQL (production), Alembic (migrations), S3/MinIO (artifacts)

### 2.16 Infrastructure Layer

**Purpose:** Compute, networking, and storage for WEFT deployments.

**Details in [Section 16](#section-16-deployment).**

---

## Section 3: Core Objects

Every object in WEFT has a defined lifecycle, serialization format, and relationship to other objects. Objects are versioned and carry metadata.

### 3.1 Mission

**Purpose:** Top-level orcheration unit representing a goal to achieve.

**Lifecycle:** `created → planning → in_progress → completed | failed | cancelled`

**Fields (current):**
```
mission_id, objective, status, tasks, evidence,
summary, confidence, error, work_dir,
created_at, updated_at, completed_at
```

**Future additions:**
- `tags: list[str]` — free-form categorization
- `priority: int` — scheduling priority
- `owner: str` — user/team that created the mission
- `policy: list[str]` — attached policies
- `parent_mission_id: str` — for sub-mission hierarchy

**Relationships:**
- Has many Tasks (1:N)
- Has one Evidence summary (1:1)
- Has many Events (1:N)
- May have Parent Mission (N:1)

### 3.2 Task

**Purpose:** A single unit of work assigned to one worker.

**Lifecycle:** `pending → running → completed | failed | skipped`

**Fields (current):**
```
task_id, worker_id, status, depends_on, input, result,
error, started_at, completed_at, duration_ms,
retry_count, max_retries, timeout_seconds
```

**Future additions:**
- `artifacts: list[Artifact]` — produced during execution
- `trajectory_id: str` — reference to trajectory record
- `resource_usage: dict` — CPU/memory/disk usage
- `priority: int` — internal scheduling priority

**Relationships:**
- Belongs to one Mission (N:1)
- Depends on zero or more Tasks (N:M via depends_on)
- May produce many Artifacts (1:N)
- May produce one Trajectory (1:1)

### 3.3 Worker

**Purpose:** A registered executor that handles specific task types.

**Fields:**
```
worker_id, worker_name, description, version,
required_inputs, timeout_hint, capabilities,
dependencies (apt, pip, binary)
```

**Lifecycle:** `registered → active → unhealthy → deactivated`

**Relationships:**
- Registered in one WorkerRegistry (N:1)
- Executes many Tasks (1:N)
- Composed of many Skills (N:M)

### 3.4 Skill

**Purpose:** A reusable processing unit.

**Fields:**
```
skill_id, name, version, description, author,
input_schema (JSON Schema), output_schema (JSON Schema),
dependencies, tags
```

**Lifecycle:** `created → published → deprecated → removed`

**Relationships:**
- Used by many Workers (N:M)
- Consumes zero or more Tools (N:M)
- May produce Findings (1:N per invocation)

### 3.5 Tool

**Purpose:** A wrapper around an external deterministic executable.

**Fields:**
```
tool_id, name, version, type (openroad/yosys/calibre/script),
binary_path, supported_options, input_formats, output_formats
```

**Lifecycle:** `registered → available → deprecated → removed`

**Relationships:**
- Used by Skills and Workers (N:M)
- Produces Artifacts (1:N per invocation)

### 3.6 Evidence

**Purpose:** The aggregated result of a mission's execution.

**Fields (current):**
```
findings, total_findings, regressions, improvements,
_aggregated_from (task_ids)
```

**Future additions:**
- `confidence_distribution: dict` — per-worker confidence
- `timeline: list[Event]` — chronological event sequence
- `coverage: dict` — what was checked and what was missed

**Relationships:**
- Belongs to one Mission (1:1)
- Contains many Findings (1:N)

### 3.7 Finding

**Purpose:** A single observation or conclusion from a worker.

**Fields (current via existing schema):**
```
id, finding_id, worker_id, severity (high/medium/low/info),
confidence, title, description, category,
recommended_actions[], unresolved_risks[],
_source_worker (added during aggregation)
```

**Lifecycle:** `created → verified → acknowledged → resolved`

**Relationships:**
- Belongs to one Evidence/Mission (N:1)
- May reference many Artifacts (N:M)
- May reference a Trajectory (N:1)
- May be linked to other Findings (N:M via equivalence relation)

### 3.8 Artifact

**Purpose:** A content-addressed file or data blob produced during execution.

**Fields:**
```
artifact_id, sha256, name, content_type, size_bytes,
storage_path, producer (task_id/worker_id),
created_at, metadata
```

**Lifecycle:** `created → stored → archived → deleted`

**Relationships:**
- Produced by one Task/Worker (N:1)
- Consumed by zero or more Skills/Findings (N:M)
- Referenced by Evidence items for provenance

### 3.9 Trajectory

**Purpose:** A step-by-step record of how a worker reached its conclusions.

**As currently implemented in `trajectories/recorder.py` and `trajectories/verifier.py`:**
- Step recording with tool calls, reasoning, and intermediate states
- 7-check verification: tool loop, skipped step, hallucinated tool, evidence coverage, confidence threshold, critical steps, step sequence

**Fields:**
```
run_id, agent_id, status, verdict, step_count, steps[],
score, pass/fail, timestamps, verification_report
```

**Lifecycle:** `recorded → verified → archived`

**Relationships:**
- Belongs to one Task (1:1)
- Verified by TrajectoryVerifier (1:1 check)

### 3.10 Policy

**Purpose:** A rule that gates WEFT operations.

**Fields:**
```
policy_id, name, description, action (allow/deny/require_approval),
conditions, priority, enabled
```

**Lifecycle:** `created → enabled → disabled → archived`

**Relationships:**
- Attached to Missions, Tasks, Workers (N:M)

### 3.11 Rule

**Purpose:** A condition expression within a Policy.

**Fields:**
```
rule_id, field, operator (eq/neq/gt/lt/in/regex),
value, effect (allow/deny)
```

### 3.12 Context

**Purpose:** Shared design context passed between workers and missions.

**Fields:**
```
context_id, design_id, design_name, technology_node,
revision, tags, metadata
```

**Relationships:**
- Referenced by Missions, Tasks, Findings (N:M)

### 3.13 Memory

**Purpose:** Key-value state across scopes.

**Fields:**
```
namespace, key, value, ttl, created_at, updated_at
```

### 3.14 Knowledge

**Purpose:** An ingested document or knowledge chunk.

**Fields:**
```
knowledge_id, source, content_type, chunk_index, text,
embedding (vector), metadata, version, created_at
```

---

## Section 4: Mission Engine

### 4.1 Mission Lifecycle

The current 6-state lifecycle is the foundation:

```
        ┌─────────┐
        │ CREATED │  (new_mission)
        └────┬────┘
             │
        ┌────▼─────┐
        │ PLANNING │  (transition: planning)
        └────┬─────┘
             │
        ┌────▼─────────┐
        │ IN_PROGRESS  │  (transition: in_progress)
        └────┬─────────┘
             │
    ┌────────┼────────────┐
    │        │            │
┌───▼──┐ ┌──▼───┐   ┌────▼─────┐
│COMP. │ │FAILED│   │CANCELLED │  (terminal states)
└──────┘ └──────┘   └──────────┘
```

**Future additions:**
- `pending_approval` state — waiting for human gate
- `recovering` state — automatic recovery in progress
- `paused` state — suspended mid-execution
- `queued` state — waiting for resources

### 4.2 Planning

**Current:** Deterministic supervisor with 4 routing strategies (explicit tasks, single worker, multi-worker, auto-discover).

**Future:**
- **Template-based planning:** Pre-defined mission templates for common workflows (synthesis regression, STA sweep, DRC cleanup)
- **Heuristic planning:** Worker dependency inference based on input/output schemas
- **LLM planning (optional):** Decompose ambiguous goals into task graphs using structured output from LLM
- **Planning validation:** Mission plan checked against policy engine before execution

### 4.3 Scheduling

**Current:** Wave-based scheduling — ready tasks run in parallel, waves repeat until completion.

**Future:**
- **Priority scheduling:** Higher-priority tasks run before lower-priority tasks within same wave
- **Resource-aware scheduling:** Tasks queued until required resources (licenses, memory) available
- **Affinity scheduling:** Co-locate related tasks on same node for data locality
- **Distributed scheduling:** Tasks dispatched to remote workers via message queue

### 4.4 Parallel Execution

**Current:** `ThreadPoolExecutor` per wave with `as_completed()`.

**Future:**
- **Configurable executor:** ThreadPoolExecutor (default), ProcessPoolExecutor (isolation), Ray (distributed)
- **Dynamic wave sizing:** Wave size adapts to available resources
- **Result streaming:** Partial results available before wave completes
- **Backpressure:** Slow workers stall the wave after configurable threshold

### 4.5 Retry

**Current:** Per-task `max_retries` with reset-to-pending and exponential retry event emission.

**Future:**
- **Configurable backoff:** Linear, exponential, jitter options
- **Selective retry:** Retry only on specific error types (transient vs permanent)
- **Escalation retry:** Different worker or tool after N failed retries
- **Retry budget:** Mission-level retry budget shared across tasks

### 4.6 Cancellation

**Current:** No cancellation support.

**Future:**
- **Graceful cancellation:** Signal running tasks, wait for `cancel_timeout_seconds`, then force-stop
- **Cascade cancellation:** Cancel dependent tasks when upstream task cancelled
- **Checkpoint on cancel:** Save partial results from cancelled tasks
- **Cancellation policy:** Configurable behavior per task (abort, pause, complete current step)

### 4.7 Timeout

**Current:** Per-task `timeout_seconds` applied via ThreadPoolExecutor.

**Future:**
- **Mission-level timeout:** Hard deadline for entire mission
- **Staged timeout:** Different timeout per lifecycle phase
- **Timeout notification:** Event emitted before timeout (warning) and at timeout (failure)
- **Timeout escalation:** Attempt graceful stop before hard kill

### 4.8 Recovery

**Future:**
- **Automatic recovery:** Detect transient failures (network, OOM, license checkout) and retry with backoff
- **Stateful recovery:** Restore worker state from last checkpoint on restart
- **Partial recovery:** Re-run only failed tasks, not entire mission
- **Recovery limits:** Max recovery attempts per mission before human escalation

### 4.9 Rollback

**Future:**
- **Artifact rollback:** Revert to previous version of artifacts
- **Task rollback:** Re-run a completed task with different parameters
- **Mission rollback:** Reset mission state to a previous checkpoint
- **Rollback policies:** Guarded by policy engine (require approval for destructive rollback)

### 4.10 Human Approval

**Future:**
- **Approval gates:** Mission pauses at defined checkpoints until human approves
- **Notification:** Email/Slack/Webhook notification when approval needed
- **Approval dashboard:** Pending approvals in UI with full context
- **Timeout policy:** Auto-approve/auto-deny after configurable wait
- **Approval chains:** Multi-stage approval (peer review → manager → director)

### 4.11 Mission Replay

**Future:**
- **Deterministic replay:** Re-execute mission with same input + same workers → same result
- **Visual replay:** Step through mission execution in dashboard timeline
- **Comparison replay:** Replay with modified parameters and diff against original
- **Selective replay:** Replay individual tasks within a mission

### 4.12 Mission Comparison

**Future:**
- **Mission diff:** Compare two missions (same objective, different parameters)
- **Evidence diff:** Show added/removed/changed findings between missions
- **Confidence comparison:** Compare confidence trajectory across missions
- **Side-by-side dashboard:** Visual comparison in UI

### 4.13 Mission Confidence

**Current:** Weighted average of worker confidences, penalized by `0.7^N` per failed task.

**Future:**
- **Evidence-weighted confidence:** Findings with stronger evidence (more artifacts, higher reproducibility) weighted higher
- **Confidence decay:** Confidence degrades over time (older findings less reliable)
- **Confidence propagation:** Parent mission confidence derived from child mission confidences
- **Confidence threshold gates:** Missions below confidence threshold require human review

---

## Section 5: Worker Platform

### 5.1 Architecture

Workers are **self-contained packages** that implement the `BaseWorker` interface. They are discovered, loaded, and executed by the Worker Registry — never imported directly by the Supervisor.

```
                    ┌────────────────────┐
                    │     Supervisor      │
                    │  (planner + graph)  │
                    └────────┬───────────┘
                             │ dispatches via worker_id
                    ┌────────▼───────────┐
                    │  Worker Registry    │
                    │  (lookup, health,   │
                    │   capabilities)     │
                    └────────┬───────────┘
                             │ instantiates
                    ┌────────▼───────────┐
                    │    BaseWorker       │
                    │  (abstract contract)│
                    └────┬───────────┬───┘
                         │           │
               ┌─────────▼───┐ ┌─────▼────────┐
               │ Synthesis   │ │ Constraint    │
               │ Worker      │ │ Worker (stub) │
               └─────────────┘ └──────────────┘
```

### 5.2 Worker Interface

**Current (`BaseWorker`):**
```python
class BaseWorker(ABC):
    worker_id: str          # Stable routing key
    worker_name: str        # Human-readable label
    description: str        # One-line summary

    def __init__(self, task: dict, work_dir: str): ...
    def run(self) -> dict: ...  # Abstract
    def can_handle(cls, task: dict) -> bool: ...  # Optional
    def worker_metadata(cls) -> dict: ...  # Metadata for registry
```

**Future additions to the interface:**
- `capabilities() → list[str]` — structured capability declarations
- `required_tools() → list[str]` — EDA tools this worker needs
- `required_skills() → list[str]` — skills this worker composes
- `schema_input() → dict` — JSON Schema for expected task input
- `schema_output() → dict` — JSON Schema for result output
- `version() → str` — worker version for compatibility checks
- `health_check() → HealthStatus` — liveness probe
- `shutdown() → None` — graceful shutdown hook

### 5.3 Capabilities

**Future:**
- **Capability registry:** Structured declarations like `["synthesis.regression", "qor.delta", "timing.analysis"]`
- **Capability queries:** `find_workers_for_capability("synthesis.regression") → list[Worker]`
- **Capability composition:** Workers declare composed capabilities (uses skill A + tool B)
- **Capability matching:** Best-fit matching (worker with most matching capabilities selected)

### 5.4 Health

**Current:** Consecutive failures tracking, unhealthy after 3 failures, recorded per worker.

**Future:**
- **Liveness probe:** Periodic health check invocation
- **Readiness probe:** Can worker accept work now (resource check)
- **Health history:** Time-series of health state changes
- **Health notifications:** Events emitted on health threshold crossing
- **Auto-recovery:** Attempt worker reset after cool-down period

### 5.5 Versioning

**Future:**
- **Semantic versioning:** `major.minor.patch` for all workers
- **Version compatibility:** Registry rejects tasks if worker version incompatible with mission
- **Side-by-side versions:** Multiple versions of same worker registered simultaneously
- **Version migration:** Automatic task routing to compatible version
- **Deprecation policy:** Workers marked deprecated N versions before removal

### 5.6 Lifecycle

**Future:**
```
registered → active → unhealthy → deactivated
                ↓
           deprecated → removed
```

Transitions:
- `registered` → `active`: On first successful health check
- `active` → `unhealthy`: After 3 consecutive failures
- `unhealthy` → `active`: After successful manual reset or auto-recovery
- `unhealthy` → `deactivated`: After extended unhealthy period (configurable)
- `active` → `deprecated`: Marked for removal
- `deprecated` → `removed`: After deprecation period expires

### 5.7 Discovery

**Current:** Module-level imports in `ensure_default_workers()`.

**Future:**
- **Entry-point discovery:** Workers declare entry points in `pyproject.toml` (Python packaging standard)
- **Directory scanning:** Registry scans configured directories for worker modules
- **Remote discovery:** Workers register via API from remote deployments
- **Registry events:** Worker registered/deprecated/removed events on event bus

### 5.8 Registration

**Current:** `WorkerRegistry.register(worker_class, metadata)` with class-level metadata and health initialization.

**Future:**
- **Schema-based registration:** Worker declares input/output JSON Schema on registration
- **Capability registration:** Worker's capability list indexed for query
- **Dependency registration:** Worker's tool/skill dependencies tracked for scheduling
- **Weighted registration:** Workers can specify priority weight for task routing

### 5.9 Dependencies

**Future:**
- **System dependencies:** `apt_packages`, `binary_paths` declared per worker
- **Python dependencies:** Declared via standard `install_requires` or `pyproject.toml`
- **Tool dependencies:** Required EDA tools checked at registration time
- **Version constraints:** Minimum/maximum versions for each dependency
- **Dependency resolution:** Automatic install via package manager on registration

### 5.10 Plugin-Based Worker Architecture

**Future design:**

Workers are pip-installable packages. The platform discovers them via:

1. **Entry points** in `pyproject.toml`:
   ```toml
   [project.entry-points."weft.workers"]
   sta-closure = "weft_workers.sta:STAWorker"
   ```

2. **Plugin directory** scanning (`workers.d/` or configured path)

3. **Remote registration** via `POST /api/workers/register`

The platform never imports workers directly. All worker code is loaded through the Worker Registry's discovery mechanism. This means:
- Workers can be developed in separate repositories
- Workers can be installed without restarting the supervisor
- Workers can be written by third parties without modifying WEFT core

---

## Section 6: Skill Platform

### 6.1 Architecture

Skills are the building blocks of workers. A worker is a directed acyclic graph of skills:

```
Worker.run()
    ├── Skill A (validate input)
    ├── Skill B (transform data)
    ├── Skill C (analyze)
    │   ├── Tool X (subprocess)
    │   └── Tool Y (subprocess)
    └── Skill D (aggregate results → EvidenceBundle)
```

### 6.2 Skill Packages

**Future `SkillPackage` interface:**
```python
class SkillPackage:
    skill_id: str
    name: str
    version: str
    input_schema: dict  # JSON Schema
    output_schema: dict  # JSON Schema

    def run(self, inputs: dict, context: SkillContext) -> dict: ...
    def validate(self, inputs: dict) -> list[str]: ...
```

### 6.3 Schemas

Every skill declares:
- **Input schema:** JSON Schema specifying expected inputs
- **Output schema:** JSON Schema specifying guaranteed outputs
- **Configuration schema:** JSON Schema for skill configuration

Schemas are used for:
- **Static validation:** Input/output checked before/after skill execution
- **Skill chaining:** Output schema of skill A matched against input schema of skill B
- **Worker composition:** Worker declares which skills it chains and how
- **Documentation:** Schemas rendered in skill catalog

### 6.4 Inputs and Outputs

Inputs and outputs are JSON-serializable dicts (same contract as existing workers):
- Inputs reference task data, artifacts, and configuration
- Outputs produce findings, artifacts, and metadata
- Both carry content-addressed artifact references

### 6.5 Versioning

Skills follow semantic versioning:
- **Major:** Breaking schema changes
- **Minor:** New capabilities, backward-compatible
- **Patch:** Bug fixes, no schema changes

Version resolution:
- Workers declare `skill_name >= X, < Y` constraints
- Platform resolves compatible versions at registration time
- Multiple versions can coexist

### 6.6 Testing

Every skill should have:
- **Unit tests:** Test skill in isolation with mock dependencies
- **Schema conformance tests:** Auto-generated from input/output schemas
- **Integration tests:** Test skill with real tool dependencies
- **Fixture-based testing:** Pre-recorded inputs/outputs for deterministic test

Test infrastructure:
- `SkillTestRunner` — runs a skill against test cases, validates outputs against schema
- `SkillBenchmark` — measures skill execution time, memory, output quality
- `SkillRegression` — ensures skill behavior does not regress across versions

### 6.7 Marketplace Readiness

For future skill sharing across teams/orgs:
- **Skill catalog:** Browsable list of skills with schemas, descriptions, versions
- **Dependency graph:** Skills declare dependencies on other skills
- **Compatibility matrix:** Which worker types can use which skills
- **Usage metrics:** Download count, success rate, average execution time
- **Review process:** Optional code review gate before publishing

---

## Section 7: Tool Gateway

### 7.1 Architecture

The Tool Gateway provides a **unified interface** to deterministic EDA tools. Every tool invocation goes through the gateway, which handles:
- Process lifecycle (start, monitor, timeout, kill)
- Input/output file management
- Exit code interpretation
- Artifact capture (stdout, stderr, generated files)
- Structured result formatting

### 7.2 Unified Interface

```python
class ToolGateway:
    def run(
        self,
        tool_id: str,
        inputs: dict,
        work_dir: str,
        timeout: int = 300,
        env: Optional[dict] = None,
    ) -> ToolResult: ...

@dataclass
class ToolResult:
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int
    artifacts: list[Artifact]
    error: Optional[str] = None
```

### 7.3 Tool Adapters

Each EDA tool has an adapter that handles:
- **Binary resolution** (find tool in PATH, container, or remote)
- **Input formatting** (generate Tcl scripts, SDC files, config files)
- **Output parsing** (extract metrics from reports, logs)
- **Error interpretation** (map exit codes + stderr patterns to structured errors)

Supported tools (future):

| Tool | Domain | Adapter Pattern |
|---|---|---|
| OpenROAD | Synthesis, P&R | Subprocess + Tcl generation |
| Yosys | Synthesis | Subprocess + script generation |
| OpenSTA | Static Timing | Subprocess + Tcl generation |
| PrimeTime | Static Timing | Subprocess + Tcl generation |
| Innovus | P&R | Subprocess + Tcl generation |
| Genus | Synthesis | Subprocess + Tcl generation |
| Calibre | DRC/LVS | Subprocess + rule deck generation |
| Custom scripts | Any | Configurable subprocess |

### 7.4 Tool Registration

Tools are registered with the gateway:
```python
gateway.register_adapter(
    tool_id="openroad",
    adapter_class=OpenROADAdapter,
    version=">=8.0",
    binary_name="openroad",
)
```

### 7.5 Sandboxing

Each tool invocation runs in isolation:
- **Working directory:** Per-invocation temp directory
- **File system:** Input files copied in, output files collected out
- **Process:** Tool process runs in subprocess group for clean kill
- **Container:** Optional Docker container per tool type
- **Resource limits:** CPU/memory limits via cgroups or container runtime

### 7.6 Result Processing

Raw tool output is transformed into structured results:
- stdout/stderr → captured as artifacts
- Structured reports → parsed into metric dicts
- Log files scanned for warnings/errors → WEFT findings
- Runtime metrics → execution telemetry

### 7.7 MCP Compatibility

The gateway should support the **Model Context Protocol** for AI-assisted tools:
- MCP tools registered as first-class WEFT tools
- Tool descriptions exposed to LLM via MCP for autonomous planning
- Tool call results returned in MCP-compatible format
- Future: MCP-compatible EDA tools from third-party vendors

---

## Section 8: Knowledge Platform

### 8.1 Architecture

```
                    ┌─────────────────────┐
                    │     RAG Pipeline     │
                    └────┬──────────┬──────┘
                         │          │
               ┌─────────▼──┐  ┌────▼──────────┐
               │  Vector DB  │  │ Keyword Index  │
               │ (semantic)  │  │ (lexical)      │
               └─────────┬──┘  └────┬──────────┘
                         │          │
               ┌─────────▼──────────▼──────────┐
               │      Knowledge Store            │
               │  (ingestion, version, storage)   │
               └────────────────────────────────┘
```

### 8.2 Document Ingestion

Documents enter the knowledge platform through ingestors:

| Source | Format | Ingestor |
|---|---|---|
| PDK documentation | PDF, HTML | PDF parser + chunker |
| Design specifications | Markdown, Confluence | Markdown parser |
| SDC constraints | Text | SDC parser |
| Liberty timing libs | .lib | Liberty parser |
| LEF/DEF | Text | LEF/DEF parser |
| ECO notes | Text, Email | Generic text parser |
| Engineering logs | Text, Slack | Text chunker |
| Tool reports | .rpt, .log | Report parser (per tool) |

### 8.3 Parsers

Parsers extract structured content from domain-specific formats:
- **SDC parser:** Extract constraint types, clock definitions, exceptions
- **Liberty parser:** Extract timing arcs, cell definitions, operating conditions
- **Log parser:** Extract warnings, errors, metrics with line references
- **Report parser:** Extract tables, key-value pairs from tool reports

### 8.4 Embeddings

Documents are chunked and embedded for semantic search:
- **Chunking strategy:** Hierarchical (document → section → paragraph), overlap-aware
- **Embedding model:** Sentence transformers (`all-MiniLM-L6-v2` or better), swappable
- **Metadata embedding:** Chunk metadata (source, page, section) embedded alongside text
- **Batch processing:** Ingestion pipeline batches for efficiency

### 8.5 Vector Database

**Backend options (swappable):**
- **ChromaDB:** Local-first, good for development, no server needed
- **Qdrant:** Production-quality, supports filtering, high performance
- **PGVector:** PostgreSQL extension, reuse existing Postgres infrastructure

**Index features:**
- Metadata filtering (filter by document source, date range, tool type)
- Hybrid search (vector + keyword with configurable weighting)
- Collection-per-design (isolate design-specific knowledge)

### 8.6 RAG Pipeline

```
User Question
    │
    ▼
┌─────────────────┐
│ Query Expansion  │ ← also search related terms, synonyms
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Retrieve Top-K  │ ← hybrid: vector + keyword
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Rerank + Filter │ ← relevance scoring, dedup
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  Context Build   │ ← assemble into LLM prompt context
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│  LLM Answer      │ ← via LLM Gateway
└─────────────────┘
```

### 8.7 Knowledge Versioning

Knowledge is versioned alongside design revisions:
- **Document versioning:** Each ingested document version tracked
- **Knowledge base versioning:** Snapshot of entire knowledge base per design revision
- **Temporal queries:** "What did we know about this block in April 2025?"
- **Diff:** Compare knowledge bases across versions (what was added/removed)

### 8.8 Engineering Context

The knowledge platform preserves engineering context:
- Design hierarchy (block → sub-block → cell)
- Revision history (which changes introduced which constraints)
- Decision rationale (why a particular constraint value or floorplan choice)
- Tool configuration (which tool versions and options were used)

### 8.9 Artifact References

Knowledge chunks reference artifacts:
- Technical specification → links to design documents
- Tool output → links to specific lines in log/report files
- Finding → links to supporting evidence in knowledge base

---

## Section 9: LLM Platform

### 9.1 Architecture

The LLM Gateway provides a **single interface** to all LLM providers:

```
                    ┌──────────────────────┐
                    │    Worker / Skill     │
                    └──────────┬───────────┘
                               │ llm.query(prompt, model_hint)
                    ┌──────────▼───────────┐
                    │     LLM Gateway       │
                    │                       │
                    │  ┌─────────────────┐  │
                    │  │  Model Router    │──┤──→ Provider-specific costs
                    │  └────────┬────────┘  │
                    │           │           │
                    │  ┌────────▼────────┐  │
                    │  │  LiteLLM Core   │  │
                    │  └────────┬────────┘  │
                    └───────────┼───────────┘
                                │
        ┌───────────┬───────────┼───────────┬───────────┐
        │           │           │           │           │
    ┌───▼───┐  ┌───▼───┐  ┌───▼───┐  ┌───▼───┐  ┌───▼───┐
    │OpenAI  │  │Claude │  │Gemini │  │Ollama │  │  ...  │
    └───────┘  └───────┘  └───────┘  └───────┘  └───────┘
```

### 9.2 LLM Gateway Interface

```python
class LLMGateway:
    async def query(
        self,
        prompt: str,
        system: Optional[str] = None,
        model_hint: Optional[str] = None,
        structured_output: Optional[Type[BaseModel]] = None,
        temperature: float = 0.0,
        max_tokens: int = 4096,
    ) -> LLMResponse: ...

@dataclass
class LLMResponse:
    content: str
    model: str
    provider: str
    cost: float
    duration_ms: int
    tokens_in: int
    tokens_out: int
    finish_reason: str
    structured: Optional[BaseModel] = None
```

### 9.3 Provider Support

| Provider | Support | Use Case |
|---|---|---|
| LiteLLM | Primary abstraction | Universal provider hub |
| OpenAI (GPT-4o, o3) | Via LiteLLM | General reasoning, structured output |
| Anthropic (Claude Opus 4.8, Sonnet 5) | Via LiteLLM | Long context, tool use, analysis |
| Gemini | Via LiteLLM | Multi-modal, document understanding |
| Groq | Via LiteLLM | Low-latency inference |
| Ollama | Via LiteLLM | Local LLMs, offline use, data privacy |
| vLLM | Via LiteLLM | Self-hosted open-source models |
| Qwen | Via LiteLLM | Open-source alternatives |
| DeepSeek | Via LiteLLM | Cost-effective reasoning |

### 9.4 Model Routing

The Model Router selects the best provider+model for each request:

**Routing factors:**
- **Latency requirement:** `fast` → Groq/Ollama, `accurate` → Claude/GPT-4o
- **Cost budget:** `cheap` → DeepSeek/Qwen, `unlimited` → Claude Opus
- **Context window:** `long` → Claude (200K), `short` → any
- **Structured output:** `required` → GPT-4o (function calling), Claude (tool use)
- **Availability:** Fallback chain if primary provider is rate-limited or down
- **User preference:** Per-request model hint overrides

**Fallback chains:**
```
Primary:    claude-opus-4.8  →  gpt-4o  →  claude-sonnet-5  →  local/llama
Cost:       deepseek-chat    →  qwen    →  gemini-flash
Local:      ollama/llama3    →  ollama/mistral  →  ollama/qwen
```

### 9.5 Prompt Management

- **Template system:** Jinja2 templates for standardized prompt patterns
- **Versioned prompts:** Prompts versioned alongside code
- **Prompt testing:** Parameterized prompt evaluation against test cases
- **Prompt registry:** Central store of all prompt templates with metadata
- **Prompt chaining:** Multi-step prompts (decompose → analyze → synthesize)

### 9.6 Structured Outputs

- **JSON Schema mode:** Guarantee LLM output conforms to schema
- **Pydantic integration:** Define output models in code, generate schema automatically
- **Retry on malformed:** Auto-retry with validation error feedback
- **Confidence extraction:** Extract confidence from structured output

### 9.7 Fallbacks

- **Provider fallback:** If provider A fails, try provider B
- **Model fallback:** If model A fails (context overflow, rate limit), try model B
- **Graceful degradation:** If all LLM providers fail, return deterministic fallback
- **Cache fallback:** If LLM unavailable, use cached response for identical prompts

### 9.8 Retries

- **Exponential backoff:** `1s → 2s → 4s → 8s` max 3 retries
- **Selective retry:** Retry only on transient errors (429, 503, timeout)
- **Zero retry:** Do not retry on validation errors, content policy violations
- **Retry budget:** Configurable per mission/worker

### 9.9 Cost Tracking

- **Per-request cost:** Track token usage and cost per LLM request
- **Per-mission cost:** Aggregate costs across all LLM calls in a mission
- **Per-worker cost:** Track which workers consume the most LLM budget
- **Per-model cost:** Compare costs across providers and models
- **Cost alerts:** Configurable thresholds for cost spikes
- **Budget limits:** Hard caps on LLM spend per mission/day/user

### 9.10 Prompt Caching

- **Cache identical prompts:** Same prompt → same response (configurable TTL)
- **Semantic caching:** Similar prompts → cached response if similarity above threshold
- **Context caching:** Cache system prompts and large context across requests
- **Cache invalidation:** Version-based, time-based, explicit purge

---

## Section 10: Evidence Fabric

### 10.1 Architecture

The Evidence Fabric is the **persistent, queryable graph** connecting all WEFT objects:

```
    Mission 1 ──┬── Task A ──┬── Worker X ──┬── Skill 1 ──┬── Tool OpenROAD
                │            │               │              └── Artifact (log)
                │            │               │              └── Artifact (report)
                │            │               └── Skill 2 ──┬── ... 
                │            │                              
                │            └── Finding 1 ──┬── Artifact A (provenance)
                │                            └── Artifact B (provenance)
                │
                ├── Task B ──┬── Worker Y ──┬── Finding 2
                │            │               └── Finding 3
                │            │
                └── Evidence (aggregated from Findings 1, 2, 3)
                     └── Summary
```

### 10.2 Evidence Graph

The evidence graph is a **directed acyclic graph** where:
- **Nodes** represent Missions, Tasks, Workers, Findings, Artifacts, Skills, Tools
- **Edges** represent relationships: `produced_by`, `depends_on`, `references`, `aggregated_from`
- **Properties** on edges store relationship metadata (timestamp, confidence, role)

**Storage:**
- In-memory: NetworkX DiGraph for traversal and query
- Persistent: SQLite/PostgreSQL adjacency tables, JSON for export
- Query: Graph pattern matching (find all findings from tool X in mission Y)

### 10.3 Artifact Lineage

Every artifact has a full lineage:
```
Artifact SHA-256: a1b2c3d4e5...
├── Produced by: Task "synthesis-compare" @ 2025-07-15T10:30:00Z
├── Worker: synthesis-regression-agent v1.2.0
├── Input artifacts:
│   ├── baseline/manifest.json (SHA-256: f6e5d4c3b2a1...)
│   ├── candidate/manifest.json (SHA-256: 1a2b3c4d5e6f...)
│   └── QoR reports (3 files)
├── Tool invocations:
│   ├── OpenROAD v8.1 (stdout SHA-256: ...)
│   └── Custom script: compare_qor.py
└── Consumed by:
    └── Finding "clock_skew_increased" 
```

### 10.4 Traceability

Traceability means following the evidence chain in both directions:
- **Forward:** Mission → Task → Worker → Tool → Artifact
- **Backward:** Finding → Evidence → Task → Mission → Goal
- **Lateral:** Finding ↔ related Findings (same design, same revision, same type)

### 10.5 Confidence

**Current:** Weighted average with failure penalty.

**Future confidence model:**
- **Per-finding confidence:** Each finding has its own confidence (0.0–1.0)
- **Confidence factors:** Worker accuracy history, artifact integrity (SHA match), tool exit code, LLM confidence (if applicable)
- **Confidence propagation:** Downstream consumers inherit confidence from upstream producers (with optional boost/decay)
- **Confidence aggregation:** Combined confidence from multiple evidence sources (max, avg, weighted)

### 10.6 Provenance

Provenance answers: "Where did this result come from?"
- **Who:** Which worker produced it (worker_id + version)
- **What:** Which mission and task (mission_id + task_id)
- **When:** Timestamp of creation
- **How:** Which tools, inputs, and parameters
- **Why:** Which objective or requirement triggered it

### 10.7 Audit History

The audit log records every state change:
- **Created:** Mission created, task started
- **Modified:** Task state changed, evidence updated
- **Read:** Who accessed which results (optional, for compliance)
- **Deleted:** Mission purged, artifact archived

Each audit entry includes: timestamp, actor (user or system), action, target object, before/after state (for critical changes), correlation ID.

### 10.8 Replay

**Mission replay** uses the evidence fabric to reconstruct execution:
1. Load mission from persistence
2. Verify all referenced artifacts exist
3. Compare against recorded result (deterministic check)
4. Visualize in dashboard as timeline

**Partial replay:** Rerun specific tasks within a mission while keeping other task results cached.

---

## Section 11: Memory

### 11.1 Architecture

Memory in WEFT is **namespace-scoped key-value storage** with TTL:

```
Memory Layer
├── Mission Memory (namespace: "mission:<id>")
│   ├── Current task state
│   ├── Intermediate results
│   └── Error context
├── Worker Memory (namespace: "worker:<id>")
│   ├── Cached computations
│   ├── Design-specific state
│   └── Tool connection pools
├── Shared Context (namespace: "context:<design_id>")
│   ├── Design metadata
│   ├── Cross-mission state
│   └── Accumulated knowledge
├── Session Memory (namespace: "session:<user_id>")
│   ├── UI state
│   ├── Filter preferences
│   └── Recent activity
└── Persistent Memory (namespace: "persistent:<key>")
    ├── Long-lived state
    ├── Configuration
    └── Global settings
```

### 11.2 Mission Memory

**Scope:** Lifetime of a single mission.

**Contents:**
- Current task dependency state
- Intermediate evidence before final aggregation
- Worker-specific state passed between lifecycle phases
- Error context for failed tasks

**Storage:** In-memory (MissionState dictionaries), optional Redis for persistence.

### 11.3 Worker Memory

**Scope:** Lifetime of a worker instance, or cached across invocations.

**Contents:**
- Parsed design data (reuse across skills within a run)
- Cached tool results (same input → same output)
- Connection pools to tools/databases

**Storage:** Worker instance attributes (ephemeral), Redis (cross-invocation cache).

### 11.4 Shared Context

**Scope:** Design-level, survives across missions for the same design.

**Contents:**
- Design metadata (technology node, revision, block hierarchy)
- Historical findings and their resolution status
- Cross-mission state ("was this analysis already done?")
- Engineering decisions and rationale

**Storage:** PostgreSQL (persistent), Redis (fast access).

### 11.5 Session Memory

**Scope:** User session, survives across page loads within TTL.

**Contents:**
- Dashboard filters and sorting preferences
- Recently viewed missions and findings
- UI state (collapsed sections, tab selection)

**Storage:** Browser local storage, or Redis with session ID cookie.

### 11.6 Persistent Memory

**Scope:** Indefinite, survives restarts.

**Contents:**
- Worker registration state
- Configuration and policies
- User preferences
- System-wide state

**Storage:** PostgreSQL / SQLite.

---

## Section 12: Event System

### 12.1 Architecture

```
                     ┌──────────────────────────┐
                     │       Event Producers      │
                     │  (Mission, Worker, Tool,   │
                     │   Registry, Gateway)       │
                     └────────────┬───────────────┘
                                  │ emit(event)
                     ┌────────────▼───────────────┐
                     │        Event Bus            │
                     │  (in-memory + optional MQ)  │
                     └────┬──────┬──────┬─────────┘
                          │      │      │
              ┌───────────┘      │      └───────────┐
              │                  │                  │
     ┌────────▼───────┐  ┌──────▼──────┐  ┌───────▼────────┐
     │   Persistence   │  │  SSE Stream  │  │ WebSocket Hub   │
     │  (mission_events│  │  (dashboard)  │  │ (real-time UI)  │
     │   table)        │  │              │  │                 │
     └────────────────┘  └─────────────┘  └─────────────────┘
              │
     ┌────────▼───────┐
     │   Notifications  │   (email, Slack, webhook)
     └────────────────┘
```

### 12.2 Event Types

**Current (`orchestration/events.py`):**
```
mission.created, mission.planning, mission.started,
mission.completed, mission.failed, mission.cancelled,
task.started, task.completed, task.failed, task.retrying, task.skipped,
evidence.aggregated, summary.generated, confidence.calculated
```

**Future additions:**
```
worker.registered, worker.deprecated, worker.removed,
worker.health_changed, worker.capability_added,
policy.evaluated, policy.violated,
knowledge.ingested, knowledge.updated,
llm.requested, llm.completed, llm.failed, llm.fallback,
tool.invoked, tool.completed, tool.failed, tool.timeout,
user.login, user.action, approval.requested, approval.granted, approval.denied
```

### 12.3 Event Bus

**In-memory bus** (default, no external dependency):
- Publisher-subscriber pattern
- Event filtering by type, source, mission_id
- Async delivery to subscribers

**Message Queue** (optional, for distributed deployments):
- RabbitMQ or Redis Streams
- Persistent event queue
- Consumer groups for load-balanced processing
- At-least-once delivery guarantee

### 12.4 SSE (Server-Sent Events)

**Purpose:** Stream mission lifecycle events to dashboard and CLI.

**Implementation:**
- `GET /api/events?mission_id=...` → SSE stream
- Auto-reconnect with `Last-Event-ID` for resuming
- Event types match mission lifecycle states
- Heartbeat every 30s to keep connection alive

### 12.5 WebSocket

**Purpose:** Bi-directional real-time communication for tool output, mission control.

**Implementation:**
- `WS /api/ws` — multiplexed WebSocket for tool output streaming
- Workers can push intermediate results via WebSocket
- Dashboard can send control commands (cancel, pause)
- Auto-reconnect with exponential backoff

### 12.6 Notifications

- **Email:** Mission completion, failure, approval request (via SMTP or SendGrid)
- **Slack:** Key events to configured channels (via webhook)
- **Webhook:** Custom HTTP callbacks for any event type
- **Desktop:** System notifications via native push

### 12.7 Streaming

Tool output streaming:
- Worker stdout/stderr streamed in near-real-time
- Dashboard shows live tool output per task
- Artifact bytes streamed for download before full completion

---

## Section 13: Security

### 13.1 Authentication

- **API Key:** Simple key-based auth for machine-to-machine
- **JWT:** Token-based auth for interactive users
- **OAuth2/OpenID Connect:** Enterprise SSO (Okta, Azure AD, Google)
- **Local users:** Built-in user database for small deployments
- **Session management:** Token refresh, revocation, expiry

### 13.2 Authorization

- **Role-based access control (RBAC):** Roles assigned to users
- **Roles:** `admin`, `engineer`, `viewer`, `worker` (service account)
- **Resource-level permissions:** Which missions, workers, designs a user can access
- **Action-level permissions:** Who can create/run/cancel/approve missions

### 13.3 RBAC Model

| Role | Missions | Workers | Evidence | Admin |
|---|---|---|---|---|
| Admin | CRUD | CRUD | Read | Full |
| Engineer | Create, Run | Read | Read | None |
| Viewer | Read | Read | Read | None |
| Worker (Service) | Read assigned | Run self | Write own | None |

### 13.4 Secrets

- **Secret store:** Encrypted storage for API keys, license servers, credentials
- **Backend options:** HashiCorp Vault, environment variables, encrypted config file
- **Secret scoping:** Per-provider, per-worker, per-environment
- **Secret rotation:** Support for rotating secrets without downtime
- **Audit:** All secret access logged

### 13.5 Audit

- **Immutable audit log:** All security-relevant events recorded
- **Event types:** Login, logout, permission change, secret access, mission admin actions
- **Storage:** Append-only table with timestamp ordering
- **Retention:** Configurable retention policy (90 days default, 7 years for compliance)
- **Review:** Audit log viewer in dashboard

### 13.6 Approval Workflows

- **Human gates:** Sensitive missions require approval before execution
- **Multi-stage approval:** Chain of approvers for critical workflows
- **Approval context:** Mission details, estimated cost, expected outcomes
- **Timeout:** Approval request expires after configurable period
- **Escalation:** Unresolved approvals escalate to next-level approver

---

## Section 14: Observability

### 14.1 Architecture

```
                    ┌──────────────────────────┐
                    │     WEFT Application       │
                    │  (auto-instrumented)        │
                    └────────────┬───────────────┘
                                 │
              ┌──────────────────┼──────────────────┐
              │                  │                  │
     ┌────────▼───────┐  ┌──────▼──────┐  ┌───────▼────────┐
     │    Logging      │  │   Metrics    │  │    Tracing      │
     │  (structured,   │  │ (Prometheus) │  │ (OpenTelemetry) │
     │   JSON format)  │  │             │  │                 │
     └────────────────┘  └─────────────┘  └─────────────────┘
              │                  │                  │
              └──────────────────┼──────────────────┘
                                 │
                    ┌────────────▼───────────────┐
                    │      Observability Backend   │
                    │  (Grafana + Loki/Tempo)      │
                    └────────────────────────────┘
                                 │
                    ┌────────────▼───────────────┐
                    │      Monitoring & Alerts     │
                    │  (Grafana Alerting)          │
                    └────────────────────────────┘
```

### 14.2 Logging

**Current:** Python `print()` and `logging` in server.

**Future:**
- **Structured JSON logging:** All logs in JSON format with consistent fields
- **Log levels:** `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL`
- **Correlation IDs:** Every log entry tied to mission_id + task_id + correlation_id
- **Centralized aggregation:** Loki or ELK stack for log search

### 14.3 Tracing

- **Distributed tracing:** OpenTelemetry for end-to-end request tracing
- **Span per operation:** Each mission phase, task execution, tool invocation is a span
- **Trace context:** Propagated across threads, processes, and network calls
- **Service map:** Auto-generated dependency graph between WEFT components

### 14.4 Metrics

- **Prometheus metrics exported at `GET /api/metrics`**
- **Mission metrics:**
  - `weft_missions_total{status}` — mission count by status
  - `weft_mission_duration_ms` — histogram of mission durations
  - `weft_tasks_total{status,worker}` — task count by status and worker
  - `weft_task_duration_ms{worker}` — histogram of task durations
  - `weft_findings_total{severity,worker}` — finding count
  - `weft_confidence{worker}` — average confidence per worker
- **System metrics:**
  - `weft_workers_active` — number of registered/active workers
  - `weft_llm_cost_total{provider,model}` — accumulated LLM cost
  - `weft_llm_latency_ms{provider}` — histogram of LLM latency
  - `weft_tool_invocations_total{tool,exit_code}` — tool usage
  - `weft_api_latency_ms{endpoint}` — API endpoint latency
  - `weft_events_emitted_total{type}` — event bus throughput

### 14.5 Health

- **Health endpoint:** `GET /api/health` — liveness probe
- **Readiness endpoint:** `GET /api/ready` — readiness probe
- **Component health:** Per-component status (DB, registry, LLM gateway, tool gateway)
- **Dependency health:** External service health (LLM providers, EDA tools, license servers)
- **Startup checks:** Database connectivity, schema version, worker registration

### 14.6 OpenTelemetry

- **SDK:** OpenTelemetry Python SDK auto-instrumentation
- **Exporters:** OTLP exporter to Grafana Tempo, Loki, Prometheus
- **Manual instrumentation:** Custom spans for mission lifecycle, task dispatch, evidence aggregation
- **Context propagation:** W3C Trace Context across all services

### 14.7 Mission Analytics

- **Success rate:** Missions completed vs failed over time
- **Duration trends:** Mission duration by type, worker, design
- **Bottleneck analysis:** Which tasks/workers take the longest
- **Failure analysis:** Most common failure modes by worker and tool
- **Cost trending:** LLM cost by provider, mission type, user
- **Adoption metrics:** Active users, missions per day, workers deployed

---

## Section 15: UI Architecture

### 15.1 Architecture

```
React SPA
├── App Shell
│   ├── Navigation (sidebar)
│   ├── Header (user, notifications)
│   └── Layout (content area)
├── Route: /missions
│   ├── MissionList
│   └── MissionDetail
│       ├── TaskGraph
│       ├── EvidencePanel
│       └── ReplayTimeline
├── Route: /workers
│   ├── WorkerList
│   └── WorkerDetail
│       ├── HealthPanel
│       ├── RunHistory
│       └── Capabilities
├── Route: /evidence
│   ├── EvidenceGraph
│   ├── FindingList
│   └── ArtifactViewer
├── Route: /knowledge
│   ├── KnowledgeSearch
│   └── DocumentViewer
├── Route: /tools
│   ├── ToolMonitor
│   └── TaskLogViewer
├── Route: /admin
│   ├── UserManagement
│   ├── PolicyEditor
│   └── AuditLog
└── Shared Components
    ├── MissionStatusBadge
    ├── TaskDAGView
    ├── ConfidenceGauge
    ├── FindingCard
    ├── ArtifactLink
    ├── Timeline
    ├── SSEIndicator
    └── ThemeToggle
```

### 15.2 Mission Dashboard

- **Mission list:** Filterable, sortable table of all missions
- **Mission detail:** Task DAG visualization, evidence summary, confidence gauge
- **Live mission:** Real-time task status updates via SSE
- **Mission comparison:** Side-by-side view of two missions

### 15.3 Worker Dashboard

- **Worker list:** All registered workers with health status, version, capabilities
- **Worker detail:** Health history, run history, skill composition
- **Worker registration:** Form to register new workers
- **Worker health:** Time-series chart of health events

### 15.4 Evidence Explorer

- **Evidence graph:** Interactive D3.js graph of evidence relationships
- **Finding list:** Filterable, searchable list with severity highlighting
- **Finding detail:** Full provenance chain, related artifacts, confidence breakdown
- **Artifact viewer:** Inline viewer for text artifacts (logs, reports, SDC files)

### 15.5 Mission Replay

- **Timeline view:** Chronological replay of mission execution
- **State snapshots:** Mission state at each lifecycle phase
- **Step through:** Manual step-through with keyboard controls
- **Diff mode:** Replay two versions side-by-side

### 15.6 Agent Graph

- **LangGraph visualization:** Live StateGraph with current node highlighted
- **Node detail:** Click on node to see current state
- **Execution path:** Highlighted path through the graph
- **History:** Step back through previous node states

### 15.7 Knowledge Explorer

- **Search bar:** Semantic + keyword search across all knowledge
- **Results:** Relevance-ranked results with source attribution
- **Document viewer:** Embedded document viewer with highlighting
- **Knowledge graph:** Related documents navigation

### 15.8 Tool Monitor

- **Live tool output:** Streaming stdout/stderr from running tools
- **Tool history:** Past tool invocations with exit codes and duration
- **Tool logs:** Searchable log viewer with severity highlighting
- **Resource usage:** CPU/memory timeline per tool invocation

### 15.9 UI Implementation Notes

- **Tech stack:** React 18+, TypeScript, Vite, React Router v6, Tailwind CSS
- **State management:** React Query (server state), Zustand (client state)
- **Visualization:** D3.js (graphs), Recharts (charts), React Flow (task DAG)
- **Real-time:** EventSource (SSE), WebSocket
- **Editor:** Monaco Editor (SDC/log/code review)
- **Theme:** Dark mode default, light mode toggle

---

## Section 16: Deployment

### 16.1 Deployment Targets

| Target | Use Case | Complexity |
|---|---|---|
| Local | Development, single-user | Minimal |
| Docker | Team deployment, CI/CD | Low |
| Kubernetes | Production, multi-team | Medium |
| Cloud (AWS/GCP/Azure) | Enterprise, managed | High |

### 16.2 Local Deployment

**Current:** Single process, SQLite file, no external dependencies.

**Future:** Same simplicity, with optional services:
```
weft                          # CLI entry point
weft server                   # Start dashboard + API
weft run <goal>               # CLI mission execution
weft workers list             # List registered workers
weft workers install <pkg>    # Install a worker package
weft mission <id>             # Show mission detail
```

### 16.3 Docker Deployment

```yaml
# docker-compose.yml (future)
services:
  weft-server:
    build: .
    ports: ["8080:8080"]
    volumes: ["weft-data:/data"]
    environment:
      - WEFT_DB_PATH=/data/dashboard.db
      - WEFT_LLM_CONFIG=/config/llm.yaml

  weft-worker:
    build: ./workers/synthesis
    depends_on: [weft-server]
    # Registration via environment or startup script

  redis:
    image: redis:7
    volumes: ["redis-data:/data"]
```

### 16.4 Kubernetes Deployment

```yaml
# k8s deployment (future)
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: weft-server
spec:
  replicas: 2
  selector:
    matchLabels: { app: weft-server }
  template:
    spec:
      containers:
      - name: server
        image: weft/server:latest
        ports:
        - containerPort: 8080
        env:
        - name: WEFT_DB_PATH
          value: /data/dashboard.db
        volumeMounts:
        - mountPath: /data
          name: weft-data
---
apiVersion: v1
kind: Service
metadata:
  name: weft-server
spec:
  selector: { app: weft-server }
  ports:
  - port: 8080
    targetPort: 8080
  type: ClusterIP
```

**K8s features used:**
- Deployments for stateless components (server, workers)
- StatefulSet for stateful components (Redis, PostgreSQL)
- PersistentVolumeClaims for data
- HorizontalPodAutoscaler for worker pools
- NetworkPolicies for isolation
- Secrets for credentials

### 16.5 Runtimes

| Component | Local | Docker | K8s |
|---|---|---|---|
| API Server | Python process | Container | Deployment |
| Workers | Python subprocess | Container per worker | Job / Sidecar |
| Database | SQLite file | Volume | StatefulSet (PostgreSQL) |
| Cache | In-memory | Redis container | StatefulSet (Redis) |
| Vector DB | Chroma (file) | Chroma container | Qdrant StatefulSet |
| LLM Gateway | In-process | Container | Deployment |
| Event Bus | In-memory | Redis Streams | Kafka / Redis |

### 16.6 CLI

```
Usage: weft [OPTIONS] COMMAND [ARGS]

Commands:
  server      Start the WEFT API server and dashboard
  run         Execute a mission from a goal file or inline JSON
  mission     List, show, cancel, or replay missions
  workers     List, register, or remove workers
  skills      List or install skills
  evidence    Query evidence fabric
  knowledge   Ingest, search, or manage knowledge
  config      View or modify configuration
  health      Check system health
  version     Show version information
```

### 16.7 REST API

**Current endpoints:**
```
GET    /api/agents            List all agents
GET    /api/agents/{id}       Agent detail
GET    /api/runs              List runs
GET    /api/runs/{id}         Run detail
GET    /api/findings          List findings
GET    /api/stats             Global stats
GET    /api/trajectories      List trajectories
POST   /api/run               Run agent (legacy)
POST   /api/orchestrate       Orchestrate (backward-compat)
POST   /api/missions          Create and run mission
GET    /api/missions          List missions
GET    /api/missions/{id}     Mission detail
GET    /api/missions-stats    Mission statistics
```

**Future endpoints:**
```
# Missions
PUT    /api/missions/{id}/cancel     Cancel a mission
PUT    /api/missions/{id}/pause      Pause a mission
PUT    /api/missions/{id}/resume     Resume a mission
POST   /api/missions/{id}/replay     Replay a mission
GET    /api/missions/{id}/diff?compare={id}  Compare missions

# Workers
POST   /api/workers/register         Register a worker
GET    /api/workers                  List workers
GET    /api/workers/{id}             Worker detail
PUT    /api/workers/{id}/health      Reset worker health

# Skills
GET    /api/skills                   List skills
POST   /api/skills/install           Install a skill

# Evidence
GET    /api/evidence                 Query evidence graph
GET    /api/evidence/findings        Query findings
GET    /api/evidence/lineage/{id}    Artifact lineage
GET    /api/evidence/trace/{id}      Provenance trace

# Knowledge
POST   /api/knowledge/ingest         Ingest documents
GET    /api/knowledge/search         Search knowledge
GET    /api/knowledge/documents      List documents

# Tools
GET    /api/tools                    List registered tools
POST   /api/tools/{id}/invoke        Invoke a tool
GET    /api/tools/{id}/history       Tool invocation history

# Events
GET    /api/events                   SSE stream
GET    /api/events/history?types=    Event history

# Admin
GET    /api/admin/health             System health
GET    /api/admin/metrics            Prometheus metrics
GET    /api/admin/audit              Audit log
POST   /api/admin/policies           Create policy

# Auth
POST   /api/auth/login               Login
POST   /api/auth/refresh              Refresh token
POST   /api/auth/logout               Logout
```

### 16.8 Python SDK

```python
# Future SDK
from weft import WEFT

# Connect to a WEFT server
weft = WEFT(server="http://localhost:8080", api_key="...")

# Create and run a mission
mission = weft.missions.create(
    objective="Compare synthesis QoR between baseline and candidate"
)

# Add tasks
mission.add_task("synthesis-regression-agent", input={...})
mission.add_task("sta-closure-agent", depends_on=[mission.tasks[0]])

# Run and wait
result = mission.run(wait=True)
print(result.confidence)
print(result.findings)

# Query evidence
findings = weft.evidence.search(severity="high")
for f in findings:
    print(f"{f.title} ({f.confidence})")

# Ingest knowledge
weft.knowledge.ingest("docs/design_spec.pdf", metadata={"design": "block_A"})

# Listen to events
for event in weft.events.stream(types=["mission.*"]):
    print(f"{event.type}: {event.data}")
```

### 16.9 VS Code Extension

**Future VS Code extension features:**
- View missions and their status from VS Code sidebar
- Trigger missions from within the editor
- View findings inline in source files (decorations)
- Search knowledge base from command palette
- View tool output in integrated terminal
- Syntax highlighting for SDC, Tcl, log files

---

## Section 17: Project Structure

```
vlsi-multi-agent-system/
├── __init__.py
│
├── orchestration/                          # Core orchestration engine
│   ├── __init__.py                         # Public API surface
│   ├── mission.py                          # Lifecycle, tasks, DAG, evidence
│   ├── graph.py                            # LangGraph StateGraph
│   ├── supervisor.py                       # Planning node
│   ├── schemas.py                          # TypedDict definitions
│   ├── events.py                           # Event types and emission
│   ├── persistence.py                      # SQLite CRUD
│   ├── worker_registry.py                  # Registry, health, capabilities
│   │
│   ├── workers/                            # Built-in worker implementations
│   │   ├── __init__.py
│   │   ├── base_worker.py                  # Abstract base class
│   │   ├── synthesis_worker.py             # Synthesis regression worker
│   │   ├── constraint_worker.py            # Constraint intent (stub)
│   │   └── sta_worker.py                   # STA closure (stub)
│   │
│   ├── skills/                             # Built-in skill implementations
│   │   ├── __init__.py
│   │   └── ...                             # Skills from agent/agent skills
│   │
│   └── tests/
│       └── test_supervisor.py              # 47 tests across 8 classes
│
├── agents/                                 # Domain agents (legacy + future)
│   └── synthesis-regression-agent/         # Existing deterministic agent
│       ├── adapters/
│       │   └── agent.py                    # SynthesisRegressionAgent (705 lines)
│       ├── skills/                         # Domain skills
│       │   ├── bounded-experiment-planning/
│       │   │   └── SKILL.md
│       │   ├── hierarchical-regression-attribution/
│       │   │   ├── SKILL.md
│       │   │   └── scripts/
│       │   │       ├── attribution_engine.py
│       │   │       ├── sdc_diff.py
│       │   │       └── warning_diff.py
│       │   ├── manifest-preflight/
│       │   │   ├── SKILL.md
│       │   │   ├── schemas/
│       │   │   │   ├── input.schema.json
│       │   │   │   └── output.schema.json
│       │   │   └── scripts/
│       │   │       └── validate_manifest.py
│       │   ├── qor-delta-analysis/
│       │   │   └── SKILL.md
│       │   └── synthesis-log-normalizer/
│       │       └── SKILL.md
│       ├── contracts/
│       │   ├── task.schema.json
│       │   └── result.schema.json
│       ├── fixtures/
│       │   ├── baseline/                   # Reference QoR data
│       │   ├── candidate/                  # Target QoR data
│       │   ├── tasks/                      # Task fixtures for testing
│       │   └── ground_truth.yaml
│       ├── trajectories/
│       │   ├── recorder.py                 # Step recording
│       │   ├── verifier.py                 # 7-check verification
│       │   └── *.json                      # Recorded trajectories
│       ├── instructions/
│       │   ├── role.md
│       │   ├── safety-boundaries.md
│       │   └── standalone-and-worker-mode.md
│       ├── tests/
│       │   └── test_agent.py
│       └── scenarios/                      # Test scenarios
│           ├── scenario_b_rtl_addition/
│           ├── scenario_c_library_swap/
│           ├── scenario_d_power_regression/
│           └── scenario_e_clean_run/
│
├── weft-dashboard/                         # Backend + frontend
│   ├── server.py                           # FastAPI application
│   ├── dashboard.html                      # Single-page app (vanilla JS)
│   ├── dashboard/                          # Future React SPA
│   │   └── database/
│   │       ├── __init__.py
│   │       ├── schema.py                   # DB schema init
│   │       └── queries.py                  # Dashboard queries
│   └── data/
│       └── dashboard.db                    # SQLite database
│
├── docs/                                   # Architecture and guides
│   ├── WEFT_v2_Architecture_Specification.md   # THIS DOCUMENT
│   ├── AGENT_BUILDING_GUIDE.md
│   ├── AGENT_BUILDING_QUICK_REFERENCE.md
│   ├── architecture.svg
│   └── mission-architecture.svg
│
├── sdk/                                    # Future Python SDK
│   └── ...                                 # weft package
│
├── cli/                                    # Future CLI
│   └── ...                                 # weft command
│
├── k8s/                                    # Future K8s manifests
│   ├── deployment.yaml
│   ├── service.yaml
│   └── configmap.yaml
│
├── docker/                                 # Dockerfiles
│   ├── Dockerfile.server
│   └── Dockerfile.worker
│
├── tests/                                  # Integration tests
│   └── ...                                 # End-to-end tests
│
├── requirements.txt                        # Python dependencies
├── pyproject.toml                          # Project configuration
└── README.md                               # Project overview
```

---

## Section 18: Technology Decisions

### 18.1 LangGraph (Orchestration Engine)

**Decision:** LangGraph v1.2.10+ for the mission lifecycle state machine.

**Rationale over alternatives:**
| Alternative | Why Not |
|---|---|
| Prefect | Opinionated DAG engine designed for data pipelines; harder to add LangGraph's node-level state inspection |
| Airflow | Batch-oriented, scheduler-dependent, not designed for real-time multi-agent orchestration |
| Temporal | Powerful but heavy; requires a server, SDK is more complex than LangGraph's pure-Python graph |
| Custom state machine | Reinventing the wheel; LangGraph provides checkpointing, parallel edges, and state management out of the box |
| Ray | Distributed-first, overkill for single-machine orchestration; adds cluster management overhead |

**Why LangGraph wins:**
- Pure Python state graph with `TypedDict` state — no serialization issues
- Dynamic edge resolution enables task dispatch via registry
- LangGraph's `StateGraph` is lightweight enough to embed in a FastAPI process
- Future: LangGraph checkpointing for mission replay and recovery

### 18.2 FastAPI (API Layer)

**Decision:** FastAPI with Pydantic v2.

**Rationale:** Built-in async support, auto-generated OpenAPI docs, Pydantic validation, SSE support, high performance. The existing codebase already uses FastAPI — no rewrite needed.

### 18.3 SQLite / PostgreSQL (Persistence)

**Decision:** SQLite for development, PostgreSQL for production.

**Rationale:** SQLite is zero-config, file-based, perfect for single-user/local development. PostgreSQL provides the scalability, concurrency, and features needed for multi-user production deployments. Migration path via Alembic.

### 18.4 LiteLLM (LLM Gateway)

**Decision:** LiteLLM as the LLM abstraction layer.

**Rationale over alternatives:**
| Alternative | Why Not |
|---|---|
| LangChain | Heavy dependency tree, rapid API churn, over-engineered for our use case |
| Direct API calls | Vendor lock-in, no fallbacks, manual cost tracking |
| OpenAI SDK only | Single-provider dependency |

**Why LiteLLM wins:**
- 100+ provider support through one interface
- Built-in cost tracking, retry, fallbacks
- Lightweight compared to LangChain
- Supports proxy mode for centralized key management

### 18.5 ChromaDB / Qdrant (Vector Store)

**Decision:** ChromaDB for development, Qdrant for production.

**Rationale:** ChromaDB runs embedded (zero server), perfect for local-first development. Qdrant provides production-grade filtering, performance, and scaling.

### 18.6 React + TypeScript (UI)

**Decision:** React 18+ with TypeScript, Vite, Tailwind CSS.

**Rationale:** Industry standard for web UIs. TypeScript provides type safety. Vite provides fast HMR. Tailwind keeps CSS maintainable. The existing dashboard (vanilla JS) will be migrated incrementally.

### 18.7 NetworkX (Evidence Graph)

**Decision:** NetworkX for in-memory evidence graph operations.

**Rationale:** NetworkX is the standard Python graph library. DAG operations, traversal, and query are well-supported. The in-memory graph can be serialized to the database for persistence.

### 18.8 OpenTelemetry (Observability)

**Decision:** OpenTelemetry for all observability signals.

**Rationale:** Industry standard, vendor-neutral, single SDK for traces/metrics/logs. Exports to Grafana, Datadog, or any OTLP-compatible backend.

### 18.9 Prometheus (Metrics)

**Decision:** Prometheus metrics format.

**Rationale:** Industry standard, native Grafana integration, lightweight Python client (`prometheus-client`). No external server needed for pull-based scraping; FastAPI can expose metrics endpoint directly.

### 18.10 React Query + Zustand (State Management)

**Decision:** React Query for server state, Zustand for client state.

**Rationale:** React Query provides caching, refetching, and optimistic updates for API data. Zustand provides lightweight client state without boilerplate. No need for Redux.

### 18.11 VS Code Extension (Developer Tool)

**Decision:** VS Code extension for developer workflow integration.

**Rationale:** VS Code is the dominant IDE for VLSI engineers. Extension provides inline access to WEFT without leaving the editor.

---

## Section 19: Roadmap

### Phase 1 — Foundation (Current)

**Duration:** Complete

**Deliverables:**
- ✅ LangGraph mission lifecycle (4-node StateGraph)
- ✅ Worker Registry with health tracking
- ✅ Task DAG with dependency resolution (Kahn's algorithm)
- ✅ Evidence aggregation with deduplication
- ✅ Confidence scoring with failure penalty
- ✅ SQLite persistence
- ✅ FastAPI dashboard with mission endpoints
- ✅ Deterministic Synthesis Regression Worker
- ✅ All 10 specialist workers implemented (Synthesis, STA, Constraint, Physical Verification, ECO, PnR, DFT, LEC, Power, Signoff) — no stub workers remain. (Errata 2026-12-10: an earlier revision claimed "3 stub workers (Constraint, STA, custom)" and "14 E2E tests"; neither existed in code.)
- ✅ 86 tests passing (`py -m pytest -q`): 47 orchestration + 12 synthesis + 27 tool-gateway/agent/E2E

**Deployable:** Single process, SQLite, dashboard at localhost:8080

### Phase 2 — Worker Platform

**Duration:** 4–6 weeks

**Deliverables:**
- Plugin-based worker discovery (entry points + directory scan)
- Worker versioning and compatibility matrix
- Worker health liveness/readiness probes
- Worker dependency declarations (tools, packages, binaries)
- Remote worker registration via API
- Worker deactivation and deprecation lifecycle

**Deployable:** Pip-installable workers, auto-discovery

### Phase 3 — Skill Platform

**Duration:** 4–6 weeks

**Deliverables:**
- `SkillPackage` interface with input/output JSON Schema
- Skill chaining (output → input composition)
- Skill catalog (browsable via API and dashboard)
- Skill versioning with dependency resolution
- Schema validation at skill boundaries
- Migration of existing agent skills to platform skills

**Deployable:** Workers composed of platform skills

### Phase 4 — Tool Gateway

**Duration:** 6–8 weeks

**Deliverables:**
- Tool Gateway with unified `run()` interface
- Tool adapter system (OpenROAD, Yosys, OpenSTA)
- Tool result standardization (exit code, stdout/stderr, artifacts)
- Tool sandboxing (per-invocation temp directory)
- Custom script adapter (configurable subprocess)
- Tool invocation history and metrics

**Deployable:** EDA tools invoked through WEFT, not directly

### Phase 5 — LLM Gateway

**Duration:** 6–8 weeks

**Deliverables:**
- LiteLLM integration with model router
- Provider fallback chains
- Per-request cost tracking
- Structured output via JSON Schema/Pydantic
- Prompt templates with versioning
- LLM cost dashboard
- LLM-based mission planner (optional, behind feature flag)

**Deployable:** Workers can use LLMs with cost control

### Phase 6 — Event System

**Duration:** 6–8 weeks

**Deliverables:**
- SSE endpoint for mission events
- WebSocket hub for tool output streaming
- Event persistence with query API
- Notification system (email, Slack, webhook)
- Event bus abstraction (in-memory + optional Redis)
- Real-time dashboard updates via SSE

**Deployable:** Live mission monitoring in dashboard

### Phase 7 — UI Architecture

**Duration:** 8–12 weeks

**Deliverables:**
- React SPA (migrated from vanilla JS dashboard)
- Mission Dashboard with task DAG visualization
- Worker Dashboard with health charts
- Evidence Explorer with graph visualization
- Mission Replay with timeline view
- Knowledge Explorer with search
- Tool Monitor with live output streaming
- Dark mode, responsive layout

**Deployable:** Full-featured dashboard

### Phase 8 — Knowledge Platform

**Duration:** 8–12 weeks

**Deliverables:**
- Document ingestion pipeline (PDF, Markdown, text, SDC)
- Chunking and embedding service
- Vector database integration (ChromaDB/Qdrant)
- Hybrid search (vector + keyword)
- RAG pipeline for LLM-enhanced Q&A
- Knowledge versioning per design revision
- Knowledge management API

**Deployable:** Design knowledge searchable via dashboard

### Phase 9 — Advanced Mission Features

**Duration:** 8–12 weeks

**Deliverables:**
- Human approval gates (mission pauses for review)
- Mission pause/resume/cancel
- Automatic recovery from transient failures
- Mission comparison (diff two missions)
- Deterministic mission replay
- Advanced scheduling (priority, resource-aware)
- Confidence evolution tracking

**Deployable:** Production-grade mission management

### Phase 10 — Production Deployments

**Duration:** 8–12 weeks

**Deliverables:**
- Docker Compose deployment
- Kubernetes manifests
- PostgreSQL migration (Alembic)
- OpenTelemetry instrumentation
- Prometheus metrics export
- Grafana dashboards
- RBAC security model
- Audit logging
- Python SDK
- CLI tool
- VS Code extension
- Performance optimization and load testing

**Deployable:** Production-ready, multi-team deployment

---

## Section 20: Architecture Diagrams

### 20.1 Overall Platform Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           PRESENTATION LAYER                             │
│                                                                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐ │
│  │ React SPA     │  │   CLI        │  │ VS Code Ext  │  │  SDK (Python)│ │
│  │ (Dashboard)   │  │ (weft)       │  │ (Editor)     │  │  (Program)   │ │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘ │
├─────────┼─────────────────┼──────────────────┼──────────────────┼────────┤
│         │                 │                  │                  │        │
│  ┌──────▼─────────────────▼──────────────────▼──────────────────▼──────┐ │
│  │                          API LAYER (FastAPI)                        │ │
│  │                                                                     │ │
│  │  REST ─── SSE ─── WebSocket ─── Auth ─── Rate Limit ─── CORS      │ │
│  └────────────────────────────────────────────────────────────────────┘ │
├────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │                  ORCHESTRATION LAYER (LangGraph)                    │ │
│  │                                                                    │ │
│  │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐           │ │
│  │  │ plan_mission │───▶│execute_tasks│───▶│aggregate_ev │           │ │
│  │  │ (Supervisor) │    │ (Dispatcher) │    │  (Evidence)  │           │ │
│  │  └─────────────┘    └──────┬──────┘    └──────┬──────┘           │ │
│  │                            │                  │                   │ │
│  │                     ┌──────▼──────┐    ┌──────▼──────┐           │ │
│  │                     │Worker Reg.  │    │ Mission     │           │ │
│  │                     │(Health, Cap)│    │ State (Dict) │           │ │
│  │                     └─────────────┘    └─────────────┘           │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                         │
│  ┌──────────┐  ┌──────────────┐  ┌────────────┐  ┌──────────────────┐ │
│  │ Planning  │  │   Worker     │  │   Skill    │  │   Tool Gateway   │ │
│  │  Layer    │  │   Platform   │  │  Platform  │  │                  │ │
│  │           │  │              │  │            │  │ OpenROAD, Yosys, │ │
│  │ Template  │  │ BaseWorker   │  │ SkillPkg   │  │ OpenSTA, Calibre │ │
│  │ LLM Plan  │  │ Discovery    │  │ SchemaVal  │  │ Custom scripts   │ │
│  │ Validate  │  │ Versioning   │  │ Chaining   │  │ MCP-compatible   │ │
│  └──────────┘  └──────────────┘  └────────────┘  └──────────────────┘ │
│                                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────────┐   │
│  │   Knowledge   │  │  Evidence     │  │         Memory            │   │
│  │   Platform    │  │  Fabric       │  │                            │   │
│  │              │  │              │  │ Mission │ Worker │ Shared  │   │
│  │ Ingestion    │  │ Graph        │  │ Session │ Persistent       │   │
│  │ Embeddings   │  │ Provenance   │  └────────────────────────────┘   │
│  │ Vector DB    │  │ Audit        │                                    │
│  │ RAG          │  │ Replay       │  ┌────────────┐  ┌────────────┐   │
│  └──────────────┘  └──────────────┘  │  Policy    │  │   Events   │   │
│                                       │  Engine    │  │   System   │   │
│                                       └────────────┘  └────────────┘   │
│                                                                         │
│  ┌────────────────────────────────────────────────────────────────────┐ │
│  │                        PERSISTENCE LAYER                           │ │
│  │  SQLite/PostgreSQL │ S3/MinIO │ Redis │ ChromaDB/Qdrant           │ │
│  └────────────────────────────────────────────────────────────────────┘ │
│                                                                         │
│  ┌───────────────────────┐  ┌──────────────────────────────────┐       │
│  │    LLM GATEWAY        │  │    INFRASTRUCTURE LAYER          │       │
│  │                       │  │                                  │       │
│  │ LiteLLM → Router →    │  │ Local │ Docker │ K8s │ Cloud    │       │
│  │   Fallback → Cost     │  │                                  │       │
│  └───────────────────────┘  └──────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────────────┘
```

### 20.2 Mission Flow

```
┌────────────────────────────────────────────────────────────────────────┐
│                         MISSION FLOW                                    │
│                                                                         │
│  User/API                                                                  │
│    │                                                                     │
│    ▼                                                                     │
│  ┌──────────────────┐                                                    │
│  │  POST /missions   │  goal: {objective, worker_ids, input}             │
│  └────────┬─────────┘                                                    │
│           │                                                              │
│           ▼                                                              │
│  ┌───────────────────────────────────────────────────────────────────┐  │
│  │                     LANGGRAPH LIFECYCLE                            │  │
│  │                                                                    │  │
│  │  ┌──────────────┐                                                  │  │
│  │  │ plan_mission  │  Supervisor: translate goal → tasks              │  │
│  │  │  (Supervisor) │                                                  │  │
│  │  └──────┬───────┘                                                  │  │
│  │         │                                                           │  │
│  │         ▼                                                           │  │
│  │  ┌──────────────┐                                                  │  │
│  │  │ execute_tasks │  Wave loop: deps met → parallel dispatch         │  │
│  │  │ (Dispatcher)  │  ThreadPoolExecutor per wave                     │  │
│  │  └──────┬───────┘  Registry lookup → worker instantiation            │  │
│  │         │          Failure → retry (up to max_retries)              │  │
│  │         │                                                           │  │
│  │         ▼                                                           │  │
│  │  ┌──────────────┐                                                  │  │
│  │  │ aggregate_ev │  Collect findings → dedup → sort by severity      │  │
│  │  │ (Aggregator) │  Sum regressions/improvements                     │  │
│  │  └──────┬───────┘                                                  │  │
│  │         │                                                           │  │
│  │         ▼                                                           │  │
│  │  ┌──────────────┐                                                  │  │
│  │  │ generate_sum │  Terminal status → confidence → summary           │  │
│  │  │ (Summarizer) │                                                   │  │
│  │  └──────┬───────┘                                                  │  │
│  │         │                                                           │  │
│  └─────────┼─────────────────────────────────────────────────────────┘  │
│            │                                                            │
│            ▼                                                            │
│  ┌──────────────────┐                                                    │
│  │  Mission State    │  {status, evidence, summary, confidence}          │
│  └────────┬─────────┘                                                    │
│           │                                                              │
│           ├────────► SQLite (persist mission)                            │
│           ├────────► Events (emit terminal event)                        │
│           ├────────► API Response (return to caller)                     │
│           └────────► Dashboard SSE (real-time update)                    │
└────────────────────────────────────────────────────────────────────────┘
```

### 20.3 Worker Lifecycle

```
                  ┌─────────────┐
                  │  DISCOVERED  │  Entry point scan / API registration
                  └──────┬──────┘
                         │
                         ▼
                  ┌─────────────┐
                  │  REGISTERED  │  Metadata + capabilities + health init
                  └──────┬──────┘
                         │
                         ▼
                  ┌─────────────┐
                  │   ACTIVE     │  Ready for dispatch
                  └──────┬──────┘
                         │
              ┌──────────┼───────────┐
              │          │           │
              ▼          ▼           ▼
        ┌──────────┐ ┌────────┐ ┌──────────┐
        │ DISPATCH  │ │ HEALTH │ │ UPGRADE  │
        │ (running) │ │ (check) │ │ (version) │
        └────┬─────┘ └────────┘ └──────────┘
             │
    ┌────────┼────────┐
    │        │        │
    ▼        ▼        ▼
┌─────────┐ ┌──────┐ ┌──────────┐
│ SUCCESS │ │RETRY│ │ FAILED   │
│(complete)│ │(retry)│ │(max retry)│
└─────────┘ └──────┘ └────┬─────┘
                           │
                           ▼
                    ┌──────────────┐
                    │  UNHEALTHY    │  ≥ 3 consecutive failures
                    └──────┬───────┘
                           │
              ┌────────────┼────────────┐
              │            │            │
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌──────────┐
        │ RESET    │ │ AUTO-    │ │ DEACTI-  │
        │ (manual) │ │ RECOVERY │ │ VATED    │
        └────┬─────┘ └──────────┘ └──────────┘
             │
             ▼
        ┌──────────┐
        │ ACTIVE   │  (back to active)
        └──────────┘
```

### 20.4 Evidence Flow

```
                    ┌────────────────────────────────────────────┐
                    │              EVIDENCE FLOW                   │
                    └────────────────────────────────────────────┘

  Worker A                    Worker B                    Worker C
    │                          │                          │
    │ run()                    │ run()                    │ run()
    ▼                          ▼                          ▼
┌──────────────┐         ┌──────────────┐          ┌──────────────┐
│ Finding A1   │         │ Finding B1   │          │ Finding C1   │
│ Finding A2   │         │ Finding B2   │          │               │
│ Confidence:0.85│       │ Confidence:0.92│        │ Confidence:0.78│
│ Severity:high │       │ Severity:medium│       │ Severity:low  │
└──────┬───────┘         └──────┬───────┘          └──────┬───────┘
       │                       │                          │
       └───────────────────────┼──────────────────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │  Evidence Aggregation  │
                    │  (mission.py)          │
                    │                        │
                    │  • Collect findings     │
                    │  • Dedup by finding_id  │
                    │    (highest confidence  │
                    │     wins)              │
                    │  • Sort by severity:    │
                    │    high > medium > low  │
                    │  • Sum regressions      │
                    │  • Sum improvements     │
                    │  • Track source workers │
                    └──────────┬──────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │   Confidence Calc      │
                    │  (mission.py)          │
                    │                        │
                    │  • Compute weighted     │
                    │    average of worker    │
                    │    confidences          │
                    │  • Apply penalty:       │
                    │    0.7^N per failure    │
                    │  • Round to 4 decimals  │
                    └──────────┬──────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │   Summary Generation   │
                    │  (mission.py)          │
                    │                        │
                    │  • Status, workers,     │
                    │    findings, conf.     │
                    └──────────┬──────────────┘
                               │
                               ▼
                    ┌──────────────────────┐
                    │     Evidence Fabric    │
                    │                        │
                    │  • Store in evidence    │
                    │    graph with lineage  │
                    │  • Persist to SQLite   │
                    │  • Emit events         │
                    │  • Notify dashboard    │
                    └────────────────────────┘
```

### 20.5 Knowledge Flow

```
                    ┌────────────────────────────────────────┐
                    │           KNOWLEDGE FLOW                │
                    └────────────────────────────────────────┘

  ┌────────────────────────────┐
  │      DATA SOURCES           │
  │                             │
  │  PDF Datasheets             │
  │  Markdown Specs             │
  │  SDC Constraints            │
  │  Liberty Timing             │
  │  LEF/DEF Files              │
  │  Tool Reports (.rpt, .log)  │
  │  ECO Notes                  │
  │  Slack Archives             │
  └───────────┬─────────────────┘
              │
              ▼
  ┌────────────────────────────┐
  │      INGESTION PIPELINE     │
  │                             │
  │  ┌─────────┐  ┌──────────┐ │
  │  │ Parser  │─▶│ Chunker  │ │
  │  └─────────┘  └────┬─────┘ │
  │                     │       │
  │  ┌──────────────────▼─────┐ │
  │  │  Embedding Service     │ │
  │  │  (sentence-transformers)│ │
  │  └──────────┬──────────────┘ │
  │             │                │
  │  ┌──────────▼──────────────┐ │
  │  │  Vector DB (Chroma/Qdrant)│ │
  │  │  + Keyword Index (FTS5)  │ │
  │  └─────────────────────────┘ │
  └──────────────────────────────┘
              │
              ▼
  ┌──────────────────────────────────────┐
  │            QUERY FLOW                 │
  │                                      │
  │  Engineer Question                   │
  │      │                               │
  │      ▼                               │
  │  ┌────────────┐                      │
  │  │ Query Exp. │──→ synonyms, related │
  │  └─────┬──────┘                      │
  │        │                              │
  │        ▼                              │
  │  ┌────────────┐                      │
  │  │  Hybrid     │──→ vector + keyword │
  │  │  Retrieve   │                     │
  │  └─────┬──────┘                      │
  │        │                              │
  │        ▼                              │
  │  ┌────────────┐                      │
  │  │  Rerank     │──→ relevance filter │
  │  └─────┬──────┘                      │
  │        │                              │
  │        ▼                              │
  │  ┌────────────┐                      │
  │  │ Context    │──→ assemble prompt   │
  │  │ Build      │                      │
  │  └─────┬──────┘                      │
  │        │                              │
  │        ▼                              │
  │  ┌────────────┐                      │
  │  │ LLM Answer │──→ via LLM Gateway   │
  │  └─────┬──────┘                      │
  │        │                              │
  │        ▼                              │
  │  ┌────────────┐                      │
  │  │  Answer +   │──→ sources cited    │
  │  │  Citations  │                      │
  │  └────────────┘                      │
  └──────────────────────────────────────┘
```

### 20.6 Tool Gateway Flow

```
                    ┌──────────────────────────────────────┐
                    │        TOOL GATEWAY FLOW              │
                    └──────────────────────────────────────┘

  Worker / Skill
       │
       │ tool_gateway.run("openroad", inputs, work_dir)
       ▼
  ┌─────────────────────────┐
  │   Tool Gateway           │
  │                          │
  │  ┌──────────────────┐   │
  │  │  Adapter Lookup   │   │
  │  │  tool_id → adapter│   │
  │  └────────┬─────────┘   │
  │           │             │
  │  ┌────────▼─────────┐   │
  │  │  Input Prep       │   │
  │  │  • Write Tcl      │   │
  │  │  • Copy inputs    │   │
  │  │  • Create tempdir │   │
  │  └────────┬─────────┘   │
  │           │             │
  │  ┌────────▼─────────┐   │
  │  │  Subprocess Run   │   │
  │  │  • spawn process  │   │
  │  │  • stream stdout  │───┼──→ WebSocket (live output)
  │  │  • timeout guard  │   │
  │  │  • exit code cap  │   │
  │  └────────┬─────────┘   │
  │           │             │
  │  ┌────────▼─────────┐   │
  │  │  Output Capture   │   │
  │  │  • Collect files  │   │
  │  │  • Parse reports  │   │
  │  │  • SHA-256 hash   │   │
  │  └────────┬─────────┘   │
  │           │             │
  └───────────┼─────────────┘
              │
              ▼
  ┌──────────────────────────┐
  │     ToolResult            │
  │                          │
  │  exit_code: 0            │
  │  stdout: "..."           │
  │  stderr: "..."           │
  │  duration_ms: 45200      │
  │  artifacts: [            │
  │    { sha256, name,       │
  │      content_type,       │
  │      storage_path }      │
  │  ]                       │
  │  error: null             │
  └──────────────────────────┘
```

### 20.7 LLM Gateway Flow

```
                    ┌──────────────────────────────────────┐
                    │         LLM GATEWAY FLOW              │
                    └──────────────────────────────────────┘

  Worker / Skill
       │
       │ llm.query(prompt, model_hint="accurate")
       ▼
  ┌─────────────────────────┐
  │   LLM Gateway            │
  │                          │
  │  ┌──────────────────┐   │
  │  │   Model Router    │   │
  │  │                   │   │
  │  │  Factors:         │   │
  │  │  • latency req    │   │
  │  │  • cost budget    │   │
  │  │  • context size   │   │
  │  │  • structure req  │   │
  │  │  • availability   │   │
  │  │                   │   │
  │  │  Result:          │   │
  │  │  provider=anthropic│   │
  │  │  model=claude-    │   │
  │  │        opus-4-8   │   │
  │  └────────┬─────────┘   │
  │           │             │
  │  ┌────────▼─────────┐   │
  │  │  LiteLLM Call     │   │
  │  │                   │   │
  │  │  provider → model │   │
  │  │  system prompt    │   │
  │  │  user prompt      │   │
  │  │  temperature=0    │   │
  │  │  max_tokens=4096  │   │
  │  └────────┬─────────┘   │
  │           │             │
  │    ┌──────┴──────┐      │
  │    │             │      │
  │   SUCCESS      FAILURE  │
  │    │             │      │
  │    │      ┌──────▼────┐ │
  │    │      │ Fallback  │ │
  │    │      │ Chain     │ │
  │    │      │           │ │
  │    │      │ provider  │ │
  │    │      │   →next   │ │
  │    │      │ model→next│ │
  │    │      └──────┬────┘ │
  │    │             │      │
  │    │      ┌──────▼────┐ │
  │    │      │ Retry     │ │
  │    │      │ (transient│ │
  │    │      │  errors)  │ │
  │    │      └──────┬────┘ │
  │    │             │      │
  │    └─────────────┘      │
  │           │             │
  │  ┌────────▼─────────┐   │
  │  │  Cost Tracking    │   │
  │  │  tokens_in, out   │   │
  │  │  cost, model      │   │
  │  │  emit llm.event   │   │
  │  └────────┬─────────┘   │
  │           │             │
  └───────────┼─────────────┘
              │
              ▼
  ┌──────────────────────────┐
  │     LLMResponse           │
  │                          │
  │  content: "..."          │
  │  model: claude-opus-4-8  │
  │  provider: anthropic     │
  │  cost: $0.0032           │
  │  duration_ms: 2340       │
  │  tokens_in: 452          │
  │  tokens_out: 128         │
  │  finish_reason: stop     │
  │  structured: {...}       │  (if structured_output used)
  └──────────────────────────┘
```

### 20.8 Deployment Diagram

```
                    ┌──────────────────────────────────────────┐
                    │          DEPLOYMENT TOPOLOGY              │
                    └──────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────┐
  │                   USER ACCESS                         │
  │                                                      │
  │  Browser ──┐                                         │
  │  CLI ──────┼──→ WEFT Server (:8080)                  │
  │  VS Code ──┘                                         │
  │  SDK (programmatic)                                   │
  └─────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────┐
  │                 WEFT SERVER (Process A)               │
  │                                                      │
  │  ┌────────────┐  ┌──────────┐  ┌──────────────────┐ │
  │  │  FastAPI    │  │LangGraph │  │  Event Bus       │ │
  │  │  (REST/SSE) │  │(Mission) │  │  (in-memory/Redis)│ │
  │  └────────────┘  └──────────┘  └──────────────────┘ │
  │                                                      │
  │  ┌────────────┐  ┌────────────┐  ┌────────────────┐ │
  │  │  LLM Gate. │  │ Tool Gate. │  │ Knowledge      │ │
  │  │  (LiteLLM) │  │ (adapter)  │  │ Platform       │ │
  │  └────────────┘  └────────────┘  └────────────────┘ │
  └─────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────┐
  │              WORKER POOL (Processes B..N)            │
  │                                                      │
  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
  │  │ Synthesis    │  │ Constraint   │  │ STA        │ │
  │  │ Worker       │  │ Worker       │  │ Worker     │ │
  │  └──────────────┘  └──────────────┘  └────────────┘ │
  │                                                      │
  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
  │  │ Custom       │  │ Future       │  │ Future     │ │
  │  │ Worker A     │  │ Worker B     │  │ Worker C   │ │
  │  └──────────────┘  └──────────────┘  └────────────┘ │
  └─────────────────────────────────────────────────────┘

  ┌─────────────────────────────────────────────────────┐
  │              DATA LAYER                               │
  │                                                      │
  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
  │  │  SQLite /    │  │  Redis       │  │  MinIO/S3  │ │
  │  │  PostgreSQL  │  │  (cache/MQ)  │  │ (artifacts) │ │
  │  └──────────────┘  └──────────────┘  └────────────┘ │
  │                                                      │
  │  ┌──────────────┐  ┌──────────────┐                 │
  │  │  ChromaDB /  │  │  Prometheus  │                 │
  │  │  Qdrant      │  │  (metrics)   │                 │
  │  └──────────────┘  └──────────────┘                 │
  └─────────────────────────────────────────────────────┘
```

### 20.9 Data Flow Diagram

```
                    ┌──────────────────────────────────────┐
│                  DATA FLOW                                │
└──────────────────────────────────────────────────────┘

  User Goal (JSON)
      │
      ▼
  ┌─────────────────┐     ┌──────────────┐
  │   Supervisor     │────▶│ Worker Reg.  │
  │   plan_mission   │     │ (capability  │
  │                  │     │  matching)   │
  │  goal → tasks[]  │     └──────────────┘
  └────────┬────────┘
           │ tasks: [{worker_id, input, deps}]
           ▼
  ┌─────────────────┐     ┌──────────────┐
  │   Dispatcher     │────▶│  Workers     │
  │   execute_tasks  │     │              │
  │                  │     │ run() →      │
  │  wave loop       │     │ result dict  │
  │  parallel exec   │     └──────────────┘
  └────────┬────────┘            │
           │                     │ result
           │ ┌───────────────────┘
           ▼ ▼
  ┌─────────────────┐     ┌──────────────┐
  │   Aggregator     │     │  Tools       │
  │   aggregate_ev   │     │  (via gate.) │
  │                  │     └──────────────┘
  │  findings[] →    │
  │  dedup → sort    │
  └────────┬────────┘
           │ evidence
           ▼
  ┌─────────────────┐     ┌──────────────┐
  │   Summarizer     │────▶│  LLM Gateway │
  │   generate_sum   │     │  (if needed) │
  │                  │     └──────────────┘
  │  status → conf   │
  │  → summary       │
  └────────┬────────┘
           │ mission state
           ▼
  ┌──────────────────────────────────────────┐
  │           OUTPUT CHANNELS                 │
  │                                           │
  │  ┌────────┐ ┌────────┐ ┌──────┐ ┌──────┐ │
  │  │SQLite  │ │ Events │ │SSE → │ │API   │ │
  │  │(persist)│ │(buffer)│ │Dash. │ │Resp. │ │
  │  └────────┘ └────────┘ └──────┘ └──────┘ │
  └──────────────────────────────────────────┘
```

---

## Appendix A: Glossary

| Term | Definition |
|---|---|
| **Artifact** | Content-addressed file or data blob (SHA-256) produced during execution |
| **Capability** | Declared ability of a worker (e.g., "synthesis.regression") |
| **Confidence** | Numeric score (0.0–1.0) indicating reliability of a result |
| **Context** | Shared design metadata passed between workers |
| **DAG** | Directed Acyclic Graph — task dependency structure |
| **Evidence** | Aggregated findings from all completed tasks in a mission |
| **Evidence Fabric** | Persistent, queryable graph of all evidence objects |
| **Finding** | Single observation from a worker (severity, confidence, description) |
| **Gateway** | Abstraction layer for external resources (LLMs, EDA tools) |
| **JobPackage** | Worker input format (current contract) |
| **Mission** | Top-level orchestration unit with 6-state lifecycle |
| **Policy** | Rule that gates operations (allow/deny/require approval) |
| **Skill** | Reusable processing unit with defined input/output schemas |
| **Task** | Single unit of work assigned to one worker |
| **Tool** | Wrapper around a deterministic EDA executable |
| **Trajectory** | Step-by-step record of worker reasoning and tool calls |
| **Wave** | A batch of ready tasks executed in parallel within a mission |
| **Worker** | Registered executor that handles specific task types |

## Appendix B: Current Codebase Mapping

This appendix maps existing code to the architecture sections, confirming which components already exist and which are future work.

| Component | Status | File(s) |
|---|---|---|
| Mission lifecycle | ✅ Existing | `orchestration/mission.py` |
| Task DAG | ✅ Existing | `orchestration/mission.py` |
| Evidence aggregation | ✅ Existing | `orchestration/mission.py` |
| Confidence calculation | ✅ Existing | `orchestration/mission.py` |
| Deadlock detection | ✅ Existing | `orchestration/mission.py` |
| LangGraph state machine | ✅ Existing | `orchestration/graph.py` |
| Supervisor (planning) | ✅ Existing | `orchestration/supervisor.py` |
| Worker Registry | ✅ Existing | `orchestration/worker_registry.py` |
| Base Worker interface | ✅ Existing | `orchestration/workers/base_worker.py` |
| Synthesis Worker | ✅ Existing | `orchestration/workers/synthesis_worker.py` |
| Constraint Worker | ✅ Existing (implemented 2026-12-10) | `orchestration/workers/constraint_worker.py` |
| STA Worker | ✅ Existing (implemented 2026-12-10) | `orchestration/workers/sta_worker.py` |
| Remaining 8 Workers | ✅ Existing (implemented 2026-12-10) | `orchestration/workers/{synthesis,physverif,eco,pnr,dft,lec,power,signoff}_worker.py` |
| Event system | ✅ Existing | `orchestration/events.py` |
| SQLite persistence | ✅ Existing | `orchestration/persistence.py` |
| Mission Schema | ✅ Existing | `orchestration/schemas.py` |
| Tests | ✅ Existing | `orchestration/tests/test_supervisor.py` |
| Dashboard server | ✅ Existing | `weft-dashboard/server.py` |
| Dashboard DB schema | ✅ Existing | `dashboard/database/schema.py` |
| Dashboard queries | ✅ Existing | `dashboard/database/queries.py` |
| Trajectory recorder | ✅ Existing | `agents/*/trajectories/recorder.py` |
| Trajectory verifier | ✅ Existing | `agents/*/trajectories/verifier.py` |
| Attribution engine | ✅ Existing | `agents/*/skills/*/attribution_engine.py` |
| Agent skills | ✅ Existing | `agents/*/skills/*/` |
| Worker plugin discovery | 🔮 Phase 2 | — |
| Skill Platform | 🔮 Phase 3 | — |
| Tool Gateway | ✅ Existing (canonical parsers + adapters + sandbox runner, 2026-12-10) | `tool_adapters/` |
| LLM Gateway | 🔮 Phase 5 | — |
| Event streaming (SSE/WS) | 🔮 Phase 6 | — |
| React SPA | 🔮 Phase 7 | — |
| Knowledge Platform | 🔮 Phase 8 | — |
| Human approval gates | 🔮 Phase 9 | — |
| Docker/K8s deployment | 🔮 Phase 10 | — |
| Python SDK | 🔮 Phase 10 | — |
| CLI | 🔮 Phase 10 | — |
| VS Code Extension | 🔮 Phase 10 | — |
