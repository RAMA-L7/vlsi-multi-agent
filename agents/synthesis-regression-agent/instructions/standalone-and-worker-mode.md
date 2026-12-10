# Synthesis Regression Agent — Standalone & Worker Mode

## Overview

This agent operates in two modes. The **same code, same contracts, same skills** are used in both modes. The only difference is how the agent is invoked and whether an orchestrator exists.

## Standalone Mode

### Flow
```
Engineer → [Task Contract] → Synthesis Regression Agent → [Result Contract]
```

### Behavior
- Engineer provides the task directly (via CLI, API, or UI)
- Agent validates its own prerequisites
- Runs only authorized analysis
- Produces self-contained result package
- May recommend another agent but does NOT assume orchestrator exists
- All evidence is packaged in the result

### Example Invocation
```bash
# CLI invocation
python agent.py \
  --mode standalone \
  --baseline /designs/block_A/v5.2/synth/reports \
  --candidate /designs/block_A/v5.3/synth/reports \
  --output results.json
```

## Orchestrated Mode

### Flow
```
Orchestrator → [Task Contract + Context] → Synthesis Regression Agent → [Result Contract] → Orchestrator
```

### Behavior
- VLSI Flow Orchestrator selects this agent based on capability routing
- Orchestrator provides the same task contract structure
- Agent does the SAME analysis — no hidden authority, no shortcuts
- Returns the SAME result contract
- Orchestrator handles cross-agent evidence reconciliation
- Agent does NOT call other agents directly (orchestrator handles routing)

### Difference from Standalone
- Result goes back to orchestrator instead of directly to engineer
- Orchestrator may attach shared context (project state, previous findings)
- Orchestrator may request specific subtasks rather than full analysis

## Same Behavior Guarantee

These MUST be identical in both modes:

| Aspect | Guarantee |
|--------|-----------|
| Input validation | Same schema, same requirements |
| Safety gates | Same abstention rules |
| Tool selection | Same deterministic boundaries |
| Analysis depth | Same thoroughness |
| Confidence reporting | Same scale and criteria |
| Output schema | Same result contract |
| Evidence packaging | Same format and detail |

## Testing Principle

Validate the agent in standalone mode first. Then verify the result is equivalent when called through a mock orchestrator. This guarantees both modes are correct.
