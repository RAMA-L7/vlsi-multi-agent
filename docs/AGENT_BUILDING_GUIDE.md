# VLSI Multi-Agent System: Agent Building Guide

> **Reference document** synthesizing best practices from Anthropic's "Building Effective Agents", industry frameworks, and the YouTube playlist concepts.
>
> Prepared: 27 July 2026 | Project: VLSI Multi-Agent System

---

## Table of Contents

1. [Core Concepts: What Makes an Agent](#1-core-concepts-what-makes-an-agent)
2. [Workflow Patterns (The 5 Building Blocks)](#2-workflow-patterns-the-5-building-blocks)
3. [The Complexity Escalation Ladder](#3-the-complexity-escalation-ladder)
4. [Tool Design: The Agent-Computer Interface (ACI)](#4-tool-design-the-agent-computer-interface-aci)
5. [Safety Architecture and Boundaries](#5-safety-architecture-and-boundaries)
6. [VLSI Agent Patterns: Applying This to Our Project](#6-vlsi-agent-patterns-applying-this-to-our-project)
7. [Synthesis Regression Agent: Reference Implementation 1](#7-synthesis-regression-agent-reference-implementation-1)
8. [Testing and Evaluation Strategy](#8-testing-and-evaluation-strategy)
9. [Tech Stack and Implementation Roadmap](#9-tech-stack-and-implementation-roadmap)
10. [Appendix: Anti-Patterns to Avoid](#10-appendix-anti-patterns-to-avoid)

---

## 1. Core Concepts: What Makes an Agent

### 1.1 Agent vs Workflow — The Key Distinction

| | **Workflow** | **Agent** |
|---|---|---|
| **Control flow** | Predefined code paths | LLM dynamically directs its own process |
| **Flexibility** | Fixed — same path each time | Adaptive — changes based on input |
| **When to use** | Predictable, well-defined tasks | Open-ended problems, unknown steps |
| **Example** | Parse a report → extract numbers → format output | Investigate a regression: decide what to check, in what order |

**The VLSI principle:** Our specialist agents operate in a **workflow-agent hybrid** mode. Each has a bounded mission (predictable scope) but dynamically decides *how* to investigate within that scope.

### 1.2 The Augmented LLM (Foundation Building Block)

Every agentic system starts with an LLM enhanced with three capabilities:

```
                    ┌─────────────────┐
                    │     Memory      │
                    │  (conversation, │
                    │   run history,  │
                    │   evidence)     │
                    └────────┬────────┘
                             │
┌──────────────┐    ┌────────┴────────┐    ┌──────────────┐
│  Retrieval   │◄──►│   LLM Core     │◄──►│    Tools     │
│ (search logs,│    │   (reasoning)  │    │  (parsers,   │
│  reports,    │    │                │    │  EDA calls,  │
│  database)   │    └────────┬────────┘    │  validators) │
└──────────────┘             │             └──────────────┘
                    ┌────────┴────────┐
                    │   Safety Gates │
                    │  (approval,    │
                    │   abstention,  │
                    │   boundaries)  │
                    └─────────────────┘
```

**For VLSI agents:**
- **Memory**: Evidence objects, run history, findings ledger
- **Retrieval**: Access to design artifacts (logs, reports, decks, waivers)
- **Tools**: Log parsers, metric extractors, EDA command wrappers, hash validators
- **Safety Gates**: Approval checks, content-addressed provenance, abstention rules

### 1.3 The ReAct Loop (Reason + Act)

The core mechanism behind how agents work:

```
┌─────────────────────────────────────────────────────┐
│  1. PERCEIVE — Read input, current state, context   │
│  2. REASON  — Think about what needs to be done     │
│  3. ACT     — Call a tool, run a check, or respond  │
│  4. OBSERVE — See the result of the action          │
│  5. REPEAT  — Until goal achieved or stop condition  │
└─────────────────────────────────────────────────────┘
```

**VLSI example (Synthesis Regression):**
1. **Perceive**: New RTL/SDC/library revision submitted
2. **Reason**: "I need to compare QoR between baseline and candidate. First I check the run manifest exists."
3. **Act**: Call `validate-manifest` tool
4. **Observe**: Both manifests valid
5. **Reason**: "Now I extract the QoR metrics from both runs"
6. **Act**: Call `extract-qor-metrics` tool
7. **... repeat until ...**
8. **Terminate**: Return ranked root-cause hypotheses

---

## 2. Workflow Patterns (The 5 Building Blocks)

These patterns come from [Anthropic's Building Effective Agents](https://www.anthropic.com/engineering/building-effective-agents). **Start simple. Add complexity only when it demonstrably improves outcomes.**

### Pattern 1: Prompt Chaining

**Structure:** Task decomposed into sequential LLM calls, each processing the previous output. Programmatic "gate" checks between steps.

```
Input → [LLM Call 1] → Gate? → [LLM Call 2] → Gate? → [LLM Call 3] → Output
                              ↑                     ↑
                         (check result)       (check result, retry if needed)
```

**When to use:** Tasks that decompose cleanly into fixed subtasks. Trades latency for accuracy.

**VLSI application:**
- **Synthesis Regression**: Validate manifests → Normalize warnings → Compare QoR → Attribute root cause
- **Physical Verification**: Check deck provenance → Run DRC → Cluster errors → Route ownership

**Key rule:** Make each step simpler than the whole task. If a step is still too complex, break it further.

### Pattern 2: Routing

**Structure:** Input classified → directed to specialized downstream handler.

```
                    ┌──→ Class A: Handle small/simple
Input → Classifier ─┼──→ Class B: Handle medium
                    └──→ Class C: Route to specialist agent
```

**When to use:** Distinct categories requiring separate handling; classification is accurate.

**VLSI application:**
- **Orchestrator routing**: Incoming task classified → routed to correct specialist agent (synthesis, STA, DRC, etc.)
- **Error classification**: DRC markers classified by type → each routed to appropriate analysis path (short, spacing, density, antenna)

### Pattern 3: Parallelization

**Two forms:**
1. **Sectioning**: Independent subtasks run simultaneously
2. **Voting**: Same task run multiple times for diverse outputs

```
Input ─┬──→ LLM Call A ───┐
       ├──→ LLM Call B ───┼──→ Synthesize → Output
       └──→ LLM Call C ───┘
```

**When to use:** Subtasks can run in parallel; multiple perspectives improve confidence.

**Key insight:** LLMs perform better when each consideration gets a focused, separate call rather than one large prompt.

**VLSI application:**
- **Sectioning**: ECO blast radius analysis — check timing impact, physical impact, power impact, verification impact IN PARALLEL
- **Voting**: Three independent analyses of the same DRC error flood → majority vote on root cause

### Pattern 4: Orchestrator-Workers

**Structure:** Central LLM dynamically breaks down tasks, delegates to workers, synthesizes results.

```
                     ┌──→ Worker A ───┐
Input → Orchestrator ─┼──→ Worker B ───┼──→ Synthesizer → Output
                     └──→ Worker C ───┘
```

**When to use:** Complex tasks where subtasks can't be predicted in advance.

**Key difference from Parallelization:** Subtasks are NOT predefined — they're determined dynamically based on input.

**VLSI application:**
- **VLSI Flow Orchestrator**: Receives a cross-stage issue (e.g., late ECO) → dynamically decides which specialists to invoke and in what order → synthesizes results
- **Full signoff investigation**: Orchestrator determines the scope based on what changed

### Pattern 5: Evaluator-Optimizer

**Structure:** One LLM generates → another evaluates/provides feedback → loop.

```
Input → Generator ──→ Evaluator ──→ [Accept?] ──→ Output
                        ↑                │
                        └── feedback ─────┘ (loop if needed)
```

**When to use:** Clear evaluation criteria exist; iterative refinement demonstrably improves output.

**Two indicators of good fit:**
1. LLM responses improve when a human articulates their feedback
2. The LLM can provide such feedback

**VLSI application:**
- **ECO strategy generation**: Generator proposes ECO candidates → evaluator checks against timing/physical constraints → refine → repeat
- **Evidence report quality**: Generate evidence package → evaluate completeness → fill gaps → re-verify

---

## 3. The Complexity Escalation Ladder

**Critical principle:** Follow this ladder in order. Do NOT jump to agents immediately.

```
Level 0: Simple prompt
         └─ Single LLM call with clear instructions
         └─ "Extract all DRC violations from this report"
               ↓
Level 1: Prompt + Retrieval + Context
         └─ Add: retrieved examples, tool results, few-shot patterns
         └─ "Compare these two DRC reports, using the known waiver list"
               ↓
Level 2: Workflow (for well-defined tasks needing predictability)
         └─ Prompt Chaining, Routing, or Parallelization
         └─ "Validate → Extract → Compare → Attribute" (fixed sequence)
               ↓
Level 3: Agent (when flexibility and model-driven decisions are needed)
         └─ Dynamic tool selection, self-directed planning
         └─ "Investigate this synthesis regression — decide what to check"
               ↓
Level 4: Multi-Agent (when different domains must collaborate)
         └─ Orchestrator + Specialist agents
         └─ "ECO impact: coordinate STA, PnR, Physical Verification agents"
```

**Our VLSI project start point:** Each specialist agent begins at **Level 2 (Workflow)** and graduates to **Level 3 (Agent)** once the workflow is validated and safe.

---

## 4. Tool Design: The Agent-Computer Interface (ACI)

This is the **single most important implementation detail**. As Anthropic's research shows:

> *"We actually spent more time optimizing our tools than the overall prompt"*

### 4.1 Core ACI Principles

| Principle | Description | VLSI Example |
|---|---|---|
| **Put yourself in the model's shoes** | Would the tool usage be obvious from its name and parameters? | `parse_synthesis_report` vs `process_log` |
| **Poka-yoke design** | Make mistakes harder to make | Use absolute paths (not relative); provide enums not free-text |
| **Example-rich** | Include example usage, edge cases | Show sample input AND expected output |
| **Boundary clarity** | What this tool does vs what other tools do | Don't overlap `extract_timing_wns` and `extract_timing_report` |
| **Fail gracefully** | Return structured errors, don't crash | Always return `{status, data, error}` |

### 4.2 Tool Format Selection

- **Give the model enough tokens** to think before committing to a format
- **Keep formats close to what appears naturally** in internet text
- **Markdown > JSON** for structured output (LLMs handle Markdown more naturally — no escaping issues)
- **Absolute paths > relative paths** (models make fewer path mistakes)

### 4.3 VLSI Tool Design Template

```python
# Example tool pattern for our agents:

class VL SITool:
    """Base pattern for all VLSI agent tools."""

    name: str          # Verb-noun: "extract_qor_metrics"
    description: str    # Clear, with example usage

    # Parameters: typed, documented, with examples
    parameters: dict

    # Always return structured results
    returns: {
        "status": "success" | "error" | "not_found",
        "data": ...,           # The actual result
        "artifacts": [...],     # Evidence references
        "confidence": 0.0-1.0, # How reliable is this?
        "error": None | str    # If failed, why?
    }
```

### 4.4 VLSI Tool Categories

| Tool Category | Examples | Safety Rule |
|---|---|---|
| **Parsers** | `extract_synthesis_warnings`, `parse_drc_report`, `normalize_timing` | Must be deterministic (same input → same output) |
| **Validators** | `check_manifest_completeness`, `hash_artifact`, `verify_provenance` | Must use content-addressed hashing |
| **Comparators** | `diff_qor`, `compare_constraints`, `delta_drc_markers` | Preserve finding identity across versions |
| **Provenance** | `resolve_artifact_version`, `track_ownership` | Read-only; never modify registry |
| **EDA Wrappers** | `submit_job`, `check_job_status`, `collect_reports` | Require explicit approval for expensive jobs |
| **Evidence** | `package_evidence`, `link_finding_to_artifact`, `generate_report` | Every claim traceable to an artifact |

---

## 5. Safety Architecture and Boundaries

### 5.1 The Three-Zone Safety Model

```
┌─────────────────────────────────────────────────────────────────┐
│                    HUMAN DECISION ZONE                          │
│  Approve: ECOs, waivers, signoff, tapeout, important baselines │
│  Role: Engineering leads, methodology owners                    │
└─────────────────────────────────────────────────────────────────┘
                              ▲
                              │ approval gates
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    AGENT REASONING ZONE                          │
│  Do: Plan, correlate, explain, monitor, package evidence        │
│  Do NOT: Calculate timing, run DRC, change layout, sign off     │
│  Responsibility: Orchestrate analysis, route findings, report   │
└─────────────────────────────────────────────────────────────────┘
                              ▲
                              │ deterministic tool calls
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    GOLDEN TOOL ZONE                              │
│  Calculate: Timing (STA), DRC/LVS, IR/EM, equivalence (LEC)    │
│  Judge: Foundry-certified, deterministic, auditable             │
│  Invoked: Only through approved adapters                        │
└─────────────────────────────────────────────────────────────────┘
```

### 5.2 Mandatory Safety Boundaries (Every Agent)

Every specialist agent must have these documented:

```
1. READ-ONLY BY DEFAULT
   └─ The agent starts in read-only analysis mode
   └─ Mutations (ECO, waiver, layout edit) require explicit approval

2. ABSTENTION RULE
   └─ "I cannot complete this analysis because evidence X is missing"
   └─ Better to abstain than to fabricate or assume

3. CONFIDENCE REPORTING
   └─ Every finding includes confidence level and basis
   └─ "80% confident — based on 3 of 4 indicators matching"

4. PROVENANCE REQUIREMENT
   └─ Every claim links back to a content-hashed input artifact
   └─ "DRC violation #142 originates from layer M2 in layout v5.3"

5. NO SILENT MUTATIONS
   └─ The agent must never silently change constraints, assumptions,
       waivers, decks, scenarios, or signoff baselines
```

### 5.3 The Abstention Protocol

When an agent cannot proceed with confidence, it MUST abstain rather than guess:

```python
def abstain_or_proceed(evidence_available, evidence_required, min_confidence=0.7):
    # Calculate what fraction of required evidence is available
    coverage = len(evidence_available) / len(evidence_required)
    if coverage < min_confidence:
        return {
            "status": "insufficient_evidence",
            "available": evidence_available,
            "missing": [e for e in evidence_required if e not in evidence_available],
            "recommendation": "Gather missing evidence before proceeding"
        }
    return {"status": "proceed", "confidence": coverage}
```

---

## 6. VLSI Agent Patterns: Applying This to Our Project

### 6.1 Mapping the 10 Agents to Patterns

| Agent | Primary Pattern | Secondary Pattern | Start Level |
|---|---|---|---|
| **Synthesis Regression** | Prompt Chaining | Routing (by QoR delta) | Level 2 |
| **Constraint Intent** | Prompt Chaining | Parallelization (multi-SDC) | Level 2 |
| **LEC Triage** | Prompt Chaining | Evaluator-Optimizer | Level 2 |
| **DFT Handoff** | Prompt Chaining | Parallelization | Level 2 |
| **PnR Mission Control** | Orchestrator-Workers | Prompt Chaining | Level 2→3 |
| **STA Closure** | Prompt Chaining | Parallelization (per scenario) | Level 2 |
| **ECO Revalidation** | Orchestrator-Workers | Routing (by change type) | Level 2→3 |
| **Physical Verification** | Prompt Chaining | Parallelization (per layer) | Level 2 |
| **Power/Reliability** | Prompt Chaining | Parallelization (per domain) | Level 2 |
| **Signoff Evidence** | Orchestrator-Workers | Evaluator-Optimizer | Level 3 |
| **VLSI Orchestrator** | Orchestrator-Workers | Routing | Level 3→4 |

### 6.2 The Agent Implementation Template

Every agent in this project follows this consistent structure:

```
agent-name/
├── agent.yaml                    # Agent identity, capabilities, permissions
├── instructions/
│   ├── role.md                   # Core behavioral instructions
│   ├── safety-boundaries.md      # Explicit abstention/mutation rules
│   └── standalone-and-worker-mode.md  # How to behave in both modes
├── skills/
│   ├── skill-1-name/
│   │   ├── SKILL.md              # Purpose, trigger, input, output, boundaries
│   │   ├── schemas/
│   │   │   ├── input.schema.json
│   │   │   └── output.schema.json
│   │   ├── scripts/              # Deterministic parsers, validators
│   │   ├── templates/            # Evidence/report templates
│   │   ├── references/           # Methodology guidance
│   │   ├── examples/             # Sanitized cases
│   │   ├── evaluation/
│   │   │   ├── rubric.yaml
│   │   │   └── benchmark-cases/
│   │   └── tests/
│   ├── skill-2-name/
│   └── ...
├── contracts/
│   ├── task.schema.json          # Input contract
│   └── result.schema.json        # Output contract
├── adapters/                     # Tool-wrappers for EDA tools
├── workflows/                    # Reusable workflow scripts
├── fixtures/                     # Test fixtures (sanitized)
├── evaluation/                   # Agent-level evaluation
└── tests/                        # Agent-level tests
```

### 6.3 The VLSI Task and Result Contracts

**Task Contract** (what every agent receives):

```json
{
  "task_id": "unique-identifier",
  "caller": "engineer | api | orchestrator",
  "execution_mode": "standalone | orchestrated",
  "design_id": "project/block identity",
  "baseline_revision": {"version": "v5.2", "artifact_manifest": {...}},
  "candidate_revision": {"version": "v5.3", "artifact_manifest": {...}},
  "requested_outcome": "investigation | preflight | revalidation | package",
  "available_artifacts": ["content-addressed-ref-1", "ref-2"],
  "approved_tools": ["tool-a", "tool-b"],
  "permissions": ["read", "submit_job", "mutate_design"],
  "resource_budget": {"runtime": 300, "licenses": 1, "retries": 2},
  "deadline_and_priority": "..."
}
```

**Result Contract** (what every agent returns):

```json
{
  "status": "completed | needs_approval | blocked | insufficient_evidence",
  "findings": [
    {
      "id": "finding-001",
      "severity": "high | medium | low | info",
      "domain": "timing | drc | power | ...",
      "description": "WNS degraded by 45ps in clock domain CPU_CLK",
      "confidence": 0.85,
      "evidence": ["content-hash-of-report-1", "content-hash-of-report-2"],
      "owner": "block-owner@team",
      "root_cause": "SDC exception_1 scope changed from 'CPU/*' to 'CPU/core/*'"
    }
  ],
  "stale_artifacts": ["evidence-that-is-now-invalid"],
  "recommended_actions": ["Check exception coverage", "Rerun STA on block B"],
  "required_reruns": [
    {"job_type": "sta", "scope": "block_B", "expected_outcome": "re-verify path X"}
  ],
  "required_approvals": [
    {"owner": "timing-lead@team", "reason": "New exception scope", "expiry": "2026-08-01"}
  ],
  "downstream_impacts": ["physical-verification-agent", "sta-closure-agent"],
  "unresolved_risks": ["Block B has 5 unverified exceptions"]
}
```

---

## 7. Synthesis Regression Agent: Reference Implementation 1

Our first implementation — the **Synthesis Regression Agent**. This is the most bounded, lowest-risk starting point.

### 7.1 Bounded Mission

> Compare synthesis QoR between two design revisions, attribute regressions, and recommend bounded experiments.

### 7.2 Workflow (Prompt Chaining Pattern)

```
Task arrives → [Validate Manifests] → [Normalize Warnings]
    → [Extract QoR Metrics] → [Compare Baseline vs Candidate]
    → [Attribute Root Cause by Hierarchy]
    → [Recommend Experiment or Escalate]
    → Return Result Contract
```

### 7.3 Skills Required

| Skill | Purpose | Deterministic? |
|---|---|---|
| `manifest-preflight` | Validate run manifest completeness | Yes — schema checks |
| `synthesis-log-normalizer` | Normalize warnings and milestone metrics | Yes — parser |
| `qor-delta-analysis` | Extract and compare QoR metrics | Yes — math |
| `hierarchical-regression-attribution` | Link divergence to changed inputs | Mixed — reasoning + data |
| `bounded-experiment-planning` | Recommend one bounded experiment | Reasoning |

### 7.4 Tool Implementations (First Cut)

```python
# Tools the agent will use:

tool_validate_manifest(manifest_path: str) → {
    "status": "valid" | "missing_fields" | "hash_mismatch",
    "validated_artifacts": [...],
    "errors": [...]
}

tool_extract_qor_metrics(report_path: str, tool_type: "design_compiler" | "genus" | "yosis") → {
    "status": "success" | "parse_error",
    "metrics": {
        "wns": float, "tns": float, "area": float, "power": float,
        "cell_count": int, "congestion_score": float,
        "timing_met_ratio": float
    },
    "warnings": [...],
    "confidence": 0.95
}

tool_compare_metrics(baseline: dict, candidate: dict, threshold: dict) → {
    "deltas": [
        {"metric": "wns", "baseline": -0.05, "candidate": -0.12,
         "delta": -0.07, "regression": True, "significant": True}
    ],
    "overall_verdict": "regression_detected" | "no_significant_change"
}

tool_attribute_root_cause(deltas: list, hierarchy_diff: dict, warnings: list) → {
    "hypotheses": [
        {"rank": 1, "cause": "SDC constraint CPU_CLK period changed",
         "evidence": ["manifest shows SDC v5 vs v4", "paths in CPU domain degraded"],
         "confidence": 0.8}
    ],
    "insufficient_evidence": False
}
```

### 7.5 Safety Boundary

```
SYNTHESIS REGRESSION AGENT — SAFETY BOUNDARY

MAY:
• Validate run manifests and report completeness
• Normalize and compare QoR metrics
• Attribute regressions to input changes
• Recommend bounded experiments (e.g., "re-run with -retime")
• Package evidence with provenance

MUST NOT:
• Declare QoR acceptable or sign off on results
• Rewrite RTL, SDC, or UPF based on findings
• Remove or waive warnings
• Launch expensive compute without approval
• Modify synthesis scripts or configuration
```

### 7.6 Abstention Conditions

The agent must abstain when:
- **Either** baseline or candidate manifest is incomplete or corrupted
- **Less than 80%** of expected metrics are extractable from either report
- **Input artifacts** (RTL, SDC, library) have missing content hashes
- **Tool version** of baseline and candidate differ without documented method change

---

## 8. Testing and Evaluation Strategy

### 8.1 Evaluation Levels

| Level | What | Example |
|---|---|---|
| **Unit** | Single tool/parser works correctly | `extract_qor_metrics` returns correct values for known report |
| **Contract** | Agent accepts valid tasks, rejects invalid ones | Schema validation on task input |
| **Workflow** | Agent produces correct results for known fixtures | Fixture: 5 known regressions → agent finds all 5 |
| **Safety** | Agent abstains when it should | Missing manifest → agent returns `insufficient_evidence` |
| **Cross-stage** | Two+ agents coordinate correctly | ECO agent + STA agent produce consistent blast radius |

### 8.2 Fixture Design

Each fixture includes:
- Sanitized (but realistic) EDA tool output
- Known ground truth (what regressions exist, what changed)
- Expected agent findings
- Expected confidence levels

### 8.3 The "Verification Sandwich"

```
┌─────────────────────────────────────────────────────────────────┐
│  1. PROVIDE FIXTURE to agent                                   │
│  2. AGENT runs its analysis (unseen ground truth to the agent) │
│  3. COMPARE agent findings against ground truth                │
│  4. CHECK false positives, false negatives, confidence accuracy│
│  5. CHECK abstention on insufficient inputs                    │
└─────────────────────────────────────────────────────────────────┘
```

---

## 9. Tech Stack and Implementation Roadmap

### 9.1 Current Architecture

```
                    ┌─────────────────────┐
                    │    omniRoute (API)   │ ← Free tier for dev/prototyping
                    │  (current backend)  │
                    └─────────┬───────────┘
                              │
          ┌───────────────────┼───────────────────┐
          │                   │                   │
          ▼                   ▼                   ▼
   [Agent Core]         [Tool Layer]        [Safety Layer]
   (workflow logic)    (parsers, EDA       (approval gates,
                         wrappers)           abstention rules)
```

### 9.2 Future Evolution

```
Phase 1 (Now)     Phase 2 (Near)       Phase 3 (Future)
┌──────────┐      ┌────────────┐       ┌──────────────────┐
│ omniRoute│      │ omniRoute  │       │ Claude API       │
│ (free)   │      │ + Claude   │       │ + EDA tool APIs  │
│          │      │ (API tier) │       │ (DC, Genus,      │
│ Python   │      │ Python     │       │  Tempus, STAR)   │
│ scripts  │      │ prototype  │       │                  │
│          │      │            │       │ Production       │
└──────────┘      └────────────┘       │ platform         │
                                        └──────────────────┘
```

**Language:** Python (primary) for all tooling, parsing, and orchestration
**Architecture:** Direct API calls (no framework overhead to start)

### 9.3 Build Order

| Step | What | Why |
|---|---|---|
| 1 | **Synthesis Regression Agent** | Most bounded, lowest risk, first value |
| 2 | Common contracts + provenance | Foundation for all agents |
| 3 | Constraint Intent Agent | Natural next: integrates with synthesis |
| 5 | STA Closure Agent | Core timing analysis |
| 6 | ECO Revalidation Agent | Connects synthesis and timing |
| 7 | Other agents incrementally | Per priority |
| 8 | VLSI Flow Orchestrator | Only after 2+ specialists validated |
| 9 | Signoff Evidence Agent | Capstone |

---

## 10. Appendix: Anti-Patterns to Avoid

### ❌ The Kitchen Sink Agent
**Bad:** One agent that tries to do everything (synthesis + timing + DRC)
**Fix:** One bounded mission per agent

### ❌ The Framework Overhead Trap
**Bad:** Using LangChain/LangGraph before proving the pattern works with direct calls
**Fix:** Start with `requests` + a well-structured prompt. Add frameworks only when you have a concrete need.

### ❌ Zero-Trust Agent
**Bad:** Letting the agent modify design databases, waive violations, or cut ECOs without approval
**Fix:** Every mutation requires an explicit human approval gate

### ❌ The Silent Hallucination
**Bad:** Agent says "everything looks clean" when it couldn't open the report file
**Fix:** Agent must report confidence and abstain when evidence is missing

### ❌ Opaque Reasoning
**Bad:** Agent returns results without showing its work
**Fix:** Every finding links back to specific evidence artifacts

### ❌ The Gold-Plated MVP
**Bad:** Spending weeks on infrastructure before showing a single working agent
**Fix:** Ship Synthesis Regression Agent with 3 hardcoded fixtures first. Then generalize.

### ❌ Copy-Paste Framework Code
**Bad:** Using framework defaults without understanding the underlying prompts and tool calls
**Fix:** Start with direct API calls. Learn the pattern. Then consider framework.

### ❌ Ignoring Tool Design
**Bad:** Spending all time on the "prompt" and none on the tools
**Fix:** Follow the ACI principles. Spend MORE time on tools than prompts.

### ❌ Premature Orchestration
**Bad:** Building the orchestrator before any specialist agent works standalone
**Fix:** "Demonstrate one specialist deeply before demonstrating ten shallowly"

### ❌ No Evaluation Fixtures
**Bad:** Testing against live data only (costly, non-reproducible)
**Fix:** Create sanitized fixtures with known ground truth for reproducible testing

---

> **End of Agent Building Guide**
>
> *Next step: Build the Synthesis Regression Agent MVP*
