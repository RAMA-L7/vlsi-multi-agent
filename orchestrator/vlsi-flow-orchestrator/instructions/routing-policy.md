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

The current foundation performs no automatic domain routing. Future routing
policy may choose among the same eligible registrations without bypassing this
boundary.

The structured execution flow may transition only from `created` to `validated`,
from `validated` to `routed` or a terminal decision, from `routed` to
`delegating` or failure, and from `delegating` to a terminal decision. It must
never infer a specialist result when execution fails or times out.
