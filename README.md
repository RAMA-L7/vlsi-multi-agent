# VLSI Multi-Agent System

Minimal Python and Google ADK foundation derived from the VLSI architecture
blueprint.

## Scope

This foundation provides:

- Shared Pydantic task, result, evidence, approval, and capability contracts.
- Explicit agent registration and delegation validation.
- A domain-neutral, deterministic orchestration execution flow.
- Structured task, result, and immutable orchestration-state handling.
- Local Google ADK agent and runner construction.
- Exportable JSON Schema documentation.
- Contract, delegation, packaging-import, and runtime tests.

It intentionally does not contain VLSI specialist agents, EDA adapters,
workflow implementations, approval services, evidence storage, or debugging
logic.

## Project structure

```text
contracts/                         Generated JSON Schema output location
orchestrator/
  vlsi-flow-orchestrator/
    agent.yaml                     Declarative ADK agent metadata
    instructions/
      system-boundaries.md         Explicit authority boundaries
      routing-policy.md            Registry-mediated delegation policy
src/
  vlsi_multi_agent/
    contracts/                     Pydantic contracts and schema exporter
    orchestrator/                  Domain-neutral coordination boundary
    registry.py                    Registration and delegation validation
    runtime/                       ADK configuration and local construction
tests/                             Foundation tests
```

The Python package uses a `src` layout so editable installs and wheel builds
have deterministic package discovery. The hyphenated orchestrator directory
retains the blueprint's deployment identity; importable Python code lives under
the `vlsi_multi_agent` package.

## Authority boundaries

- The orchestrator coordinates work but contains no specialist domain logic.
- Every delegation must target a registered capability.
- A task cannot grant permissions beyond an agent's declared capability.
- Required artifacts and approved adapter versions are checked before delegation.
- Specialist output identity is checked against the delegated task and capability.
- Approval and evidence records are contracts only; their services are not yet
  implemented.

## Orchestration execution

`VlsiFlowOrchestrator.execute_task()` validates orchestrated authority, resolves
eligible capability identities, and delegates through `AgentRegistry`. It does
not select or implement specialist domain logic.

Every attempt returns an immutable `OrchestrationRun` containing the task ID,
terminal state, complete transition history, selected agent, validated
`ResultContract` when one exists, and a structured failure reason when needed.
The deterministic lifecycle is:

```text
created -> validated -> routed -> delegating -> completed
                                     |         -> blocked
                                     |         -> insufficient_evidence
                                     |         -> needs_approval
                                     |         -> failed
                                     |         -> timed_out
```

A task with no eligible capability becomes `blocked`. Specialist exceptions
become `failed`; delegation deadline expiry becomes `timed_out`. Specialist
statuses for insufficient evidence and required approval are preserved rather
than converted into orchestrator conclusions.

## Dependency-aware execution governance

`VlsiFlowOrchestrator.execute_plan()` executes an explicit worker dependency
graph. The plan is validated before any worker starts, independent ready
workers run concurrently in deterministic layers, and a dependent worker runs
only when all prerequisites returned `completed`.

Each worker receives at most `ResourceBudget.max_retries` additional attempts.
The declared runtime is a shared deadline across all attempts. Every attempt,
failure, timeout, dependency block, and returned result is retained in an
immutable aggregate.

Final aggregation is deliberately conservative:

- Conflicting completed finding assertions produce `conflicted`.
- Timeouts, worker failures, insufficient evidence, approval requirements, and
  dependency blocks prevent a successful aggregate.
- Valid results from independent successful branches remain available as
  partial evidence for audit and later work.
- Inconsistent, missing, failed, or blocked evidence is never promoted into a
  successful diagnosis.
- Worker outputs and conflicts are ordered deterministically by stable IDs.

The Google ADK runtime exposes this governance path through
`execute_orchestration_plan`, while the existing single-task delegation tool
continues to serve focused worker invocations.

## Setup on Windows

```bat
py -m venv .venv
.venv\Scripts\activate
py -m pip install -e ".[test]"
```

## Tests

```bat
py -m pytest
```

## Export shared JSON Schemas

```bat
py -m vlsi_multi_agent.contracts.export contracts
```

Pydantic models are the canonical contract definitions. Generated JSON Schema
files are derived from those models and should not be edited manually.
