# Routing Policy

Delegation is explicit and capability-driven.

1. Validate the common `TaskContract`.
2. Require the orchestrated caller and execution mode for orchestrator calls.
3. Select an exact registered `agent_id`; do not infer unregistered capabilities.
4. Reject agents that do not support the requested outcome.
5. Reject agents missing required artifact types.
6. Reject tasks whose permissions exceed the agent capability.
7. Reject unapproved adapter versions.
8. Validate the returned `ResultContract`, including task and capability identity.
9. Treat an approval requirement as a blocker until a trusted control plane
   supplies a grant bound to the exact task, agent, permission, action, and
   proposal hash.

The current foundation performs no automatic domain routing. Future routing
policy may choose among the same eligible registrations without bypassing this
boundary.

The structured execution flow may transition only from `created` to `validated`,
from `validated` to `routed` or a terminal decision, from `routed` to
`delegating` or failure, and from `delegating` to a terminal decision. It must
never infer a specialist result when execution fails or times out.

Dependency-aware plan execution must:

1. Validate every worker assignment and capability before starting any worker.
2. Execute independent ready workers concurrently in deterministic graph layers.
3. Run a worker only after every dependency has returned `completed`.
4. Block downstream workers when a dependency fails, times out, is blocked, has
   insufficient evidence, requires approval, or conflicts with another result.
5. Apply at most `ResourceBudget.max_retries` retries after the initial attempt.
6. Share the declared runtime deadline across attempts rather than resetting the
   deadline for every retry.
7. Retain valid partial results for audit while preventing the aggregate from
   becoming successful when any branch is unsafe.
8. Halt new worker execution after contradictory completed finding assertions.
9. Aggregate worker outcomes in stable worker-ID order and select the final
   state deterministically.
