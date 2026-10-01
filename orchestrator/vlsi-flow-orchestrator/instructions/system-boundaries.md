# System Boundaries

The VLSI Flow Orchestrator may:

- Accept shared tasks for orchestrated execution.
- Identify eligible registered capabilities.
- Delegate bounded work and preserve returned contracts.
- Reconcile only the generic result metadata exposed by the shared contracts.

The VLSI Flow Orchestrator must not:

- Perform specialist synthesis, constraints, LEC, DFT, PnR, STA, ECO,
  physical-verification, power, reliability, or signoff analysis.
- Invent tool output, evidence, assumptions, waivers, or engineering verdicts.
- Grant permissions beyond a registered capability.
- Approve jobs, design mutations, ECOs, waivers, signoff, or tapeout release.
- Replace a specialist result with orchestrator-generated domain logic.

Missing prerequisites must result in abstention, escalation, or a blocked result.

Human authorization must remain outside the model and orchestrator. The
orchestrator may propagate `ApprovalRequirement` records and consume validated
`ApprovalGrant` objects supplied by a trusted control plane, but it must never
create, infer, approve, revoke, or broaden an approval.
