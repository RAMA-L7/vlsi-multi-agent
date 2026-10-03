# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The project has not been released. Everything below is unreleased work on
`master`.

---

## [Unreleased]

### Milestone 1 — governance kernel

The kernel is complete: authority boundaries, provenance, content-addressed
evidence, the approval lifecycle, and deterministic orchestration. The
engineering reasoning layer above it is designed but not built.

#### Security

- **Approval is now enforced before the protected side effect executes.**
  Previously a `MUTATE_DESIGN` capability could run its handler to completion and
  only afterwards report `needs_approval` — the terminal state advertised a
  safeguard that had not been applied. `SafetyPolicy` was declared on
  `AgentCapability` but never read by any production code, and
  `Permission.MUTATE_DESIGN` appeared only in its own enum definition.
  - The gate lives in `AgentRegistry.delegate()`, after eligibility and
    provenance, before `await registration.handler(task)`.
  - It keys on the typed permission intersected with the capability, never on
    free-text `approval_required_actions`, so a capability cannot opt out by
    rewording its policy.
  - It fails closed when no authority backend is wired, and returns a structured
    refusal with empty findings and evidence rather than an eligibility error —
    an eligibility collapse would lose the approval requirement a reviewer needs.
  - Regression-tested: zero handler invocations when unauthorized, exactly one
    with a valid grant, replay rejected, retry loops cannot bypass, and direct
    registry delegation cannot bypass.

- **Evidence from unauthorized producers is rejected.** `EvidenceRegistry` now
  verifies each producer identity and version against the intersection of the
  task's approved tools and the capability's declared adapters.

#### Fixed

- **Content hashes were silently blanked.** `str.partition(":")` returns
  `('abcd', '', '')` for an unprefixed value, so the normalizer's
  `return digest.lower()` produced `''`. Pydantic does not re-run the `pattern`
  constraint after an `after` validator, so a valid 64-hex hash was accepted and
  stored as an empty string — corrupting content-addressed evidence with no error.
  Verified against the pre-fix behaviour before changing it.

- **Grant issuance crashed when no upstream deadline existed.** `ApprovalService.authorize()`
  used `min(a, *(...))`; with an empty deadline set this collapsed to `min(a)` on
  a single datetime and raised `TypeError`. That is the *default* configuration,
  so no grant could be issued without explicitly setting both expiries. Verified
  correct across all eight expiry combinations.

- **Delegation authority is enforced consistently** across the orchestrator,
  registry, and worker layers.

- Test defects corrected: parametrization passing an enum class instead of a
  parameter name, index-based worker assertions that assumed input order,
  unpopulated fixtures, and a vacuous "protected action not invoked" assertion
  that was never actually load-bearing.

#### Added

- `RequiredRerun` is now populated and tested through real multi-probe
  investigations. It had been dead code since introduction — no production path
  ever constructed one.
- Delegation provenance is immutable, canonical-fingerprinted, and documented as
  granting no authority.
- Capability eligibility and resource-budget validation with deterministic
  diagnostics independent of collection ordering.
- Dependency-aware execution governance: topological layers, bounded retries,
  shared deadlines, conflict detection, and conservative aggregation that never
  promotes partial evidence into a successful diagnosis.
- `compute_canonical_digest()` extracted as the single canonical hashing
  primitive. Output is byte-identical to the expressions it replaced — verified
  across 40 task fingerprints and 160 delegation IDs.
- Auditable single-use approval authorization: append-only requests and
  decisions, chronological ordering, bounded grants, expiry, revocation
  supersession, and replay prevention.

#### Test suite

91 -> 109 tests. Every failure was triaged as environment, test defect, or
production defect before any fix; no production behaviour was changed to make a
test pass. The gate was additionally verified by mutation testing: disabling the
gate, gating on free-text policy wording, and invoking the handler despite
missing approval each fail 10-25 tests.

### Development harness (not product surface)

- `agents/vlsi_orchestrator/` — ADK-discoverable entry point with **fake**
  specialists. Exists to make the orchestration, provenance, and governance paths
  observable in the ADK Dev UI. It performs no real VLSI analysis.
- **Intent-level tools.** `delegate_to_registered_agent` requires the model to
  author a complete `TaskContract`. A small local model asked to reproduce a
  2 KB schema-validated object invents one — rejected with 13 validation errors.
  `run_timing_diagnostic` and `run_constraint_inspection` accept only
  `design_id` and `revision_id` and build the contract deterministically
  server-side. All calls still route through the same orchestrator and registry.
- `agents/vlsi_orchestrator/ollama_llm.py` — a `BaseLlm` adapter for Ollama,
  enabling local development without cloud quota. Non-streaming; no voice or
  live support. A development convenience, not a production model backend.

### Added (infrastructure)

- **CI pipeline** (`.github/workflows/ci.yml`) with four jobs: cross-platform
  tests, correctness-scoped Ruff, advisory Mypy, and a credential-leak guard that
  fails the build if a `.env`/`.key`/`.pem` file is tracked or a known API-key
  prefix appears in tracked files.
- The test job asserts that `vlsi_multi_agent` imports from the working tree,
  so a packaging mistake cannot yield a green run against an installed copy.
- Python 3.10 is exercised deliberately as the declared floor in
  `pyproject.toml`.
- `.[dev]` optional dependency group (`ruff`, `mypy`, `pytest`).

### Known gaps carried forward

- No engineering reasoning layer: no observation, hypothesis,
  support/contradiction, revision-scoped validity, or validation-outcome
  concepts.
- No investigation loop. `topological_layers()` is a one-shot Kahn decomposition
  and acyclic validation rejects back-edges, so a result-dependent loop is
  structurally impossible.
- Owner identity is derived by string convention, not a registry.
- No persistence; both stores are process-local dicts.
- Lint covers correctness rules only; formatting is unenforced. Mypy is
  advisory (6 known findings in the Pydantic contract layer).
- `License` not yet declared.

---

## Design record (no code)

Investigations carried out that shaped the roadmap but produced no code:

- **STA walkthrough.** Established that `Finding` structurally cannot represent an
  unproven hypothesis, that `Observation` is not first-class, and that
  `OrchestrationPlan` cannot drive a result-dependent loop.
- **Cross-domain validation (STA, SDC, UPF).** Confirmed the missing common
  capability is an iterative investigation model, and that "diagnostic vs.
  corrective mutation" is **not** a universal core authorization concept. The
  universal requirement is narrower: the approval subject must bind the artifact
  class being changed.
- **Two-concurrent-investigation adversarial test.** Broke four invariants in the
  first draft of the reasoning-layer design — most importantly, extending
  `Finding` in place was semantically wrong; investigation-scoped state and
  revision-scoped validity are incompatible with an append-only per-delegation
  audit record. A separate `Conclusion` contract is required.

Durable storage design (repository protocols, SQLite backend, fail-closed
semantics, and an honest account of what "tamper-evident" can mean against a
database owner) was completed and **deferred** until the reasoning layer defines
what an investigation actually is.