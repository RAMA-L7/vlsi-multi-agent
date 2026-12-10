# VLSI Agent Building — Quick Reference Card

> One-page cheat sheet. See [AGENT_BUILDING_GUIDE.md](AGENT_BUILDING_GUIDE.md) for full details.

---

## 🧩 What Makes an Agent

```
Agent = LLM + Tools + Memory + Safety Gates
       (reason)  (act)  (learn)  (boundaries)
```

**Agent vs Workflow:**
- **Workflow** → predefined code paths, predictable tasks
- **Agent** → LLM directs its own process, open-ended problems

**Our VLSI agents:** Bounded scope (predictable mission) + dynamic reasoning within that scope

---

## 🔁 The ReAct Loop

```
1. PERCEIVE → 2. REASON → 3. ACT → 4. OBSERVE → REPEAT
     read          think       tool      see result
```

Every agent call follows this. Keep it explicit.

---

## 🧱 The 5 Workflow Patterns

| # | Pattern | Structure | Best For |
|---|---------|-----------|----------|
| 1 | **Prompt Chaining** | Step A → Gate → Step B → Gate → Step C | Fixed-sequence tasks |
| 2 | **Routing** | Classifier → Specialized handler | Distinct input categories |
| 3 | **Parallelization** | Task split into N concurrent LLM calls | Speed + multiple perspectives |
| 4 | **Orchestrator-Workers** | Dynamic decomposition → N workers → synthesize | Unpredictable subtasks |
| 5 | **Evaluator-Optimizer** | Generate → Evaluate → Feedback loop → Improve | Clear evaluation criteria |

**Key rule:** Start with Prompt Chaining (most VLSI tasks). Only add complexity when proven insufficient.

---

## 📈 The Complexity Escalation Ladder

```
Level 0:  Simple prompt              ← start here
Level 1:  Prompt + retrieval/context ← add if needed
Level 2:  Workflow (chaining)        ← most VLSI agents
Level 3:  Agent (dynamic)            ← PnR, Orchestrator
Level 4:  Multi-Agent                ← Signoff, full flow
```

**Don't jump.** Prove Level N before attempting Level N+1.

---

## 🔧 Tool Design (ACI)

```
✅ Good tool name:    extract_qor_metrics(report_path, tool_type)
❌ Bad tool name:     process_data(input)

✅ Good:              Returns {status, data, artifacts, confidence, error}
❌ Bad:               Returns raw string

✅ Good:              Absolute file paths
❌ Bad:               Relative file paths

✅ Good:              Separate tool per concern
❌ Bad:               One mega-tool doing everything
```

**Spend MORE time on tools than on prompts.**

---

## ⚠️ Safety Rules (Non-Negotiable)

```
1. READ-ONLY DEFAULT    → Agent analyzes, never modifies
2. ABSTAIN IF UNSURE    → "I can't complete this — evidence X missing"
3. CONFIDENCE REPORT    → Every finding has a confidence score
4. PROVENANCE REQUIRED  → Every claim links to a content-hashed artifact
5. NO SILENT MUTATION   → Never change constraints/waivers/decks silently
```

### The Three-Zone Model

```
  HUMAN ZONE    → Approve ECOs, waivers, signoff, tapeout
  AGENT ZONE    → Plan, correlate, explain, package evidence
  TOOL ZONE     → Calculate (STA, DRC, IR/EM) via approved adapters
```

**Agents plan. Tools calculate. Humans decide.**

---

## 🎯 VLSI Agent Mapping

| Agent | Pattern | First Skill | Level |
|-------|---------|-------------|-------|
| Synthesis Regression ← **START HERE** | Chaining | `manifest-preflight` | 2 |
| Constraint Intent | Chaining | `sdc-object-resolution` | 2 |
| LEC Triage | Chaining + Eval-Opt | `lec-setup-preflight` | 2 |
| DFT Handoff | Chaining | `dft-spec-consistency` | 2 |
| PnR Mission Control | Orchestrator-Workers | `pnr-run-manifest` | 2→3 |
| STA Closure | Chaining | `sta-report-normalization` | 2 |
| ECO Revalidation | Orchestrator-Workers | `eco-ledger` | 2→3 |
| Physical Verification | Chaining | `pv-manifest-preflight` | 2 |
| Power/Reliability | Chaining | `pg-model-preflight` | 2 |
| Signoff Evidence | Orchestrator-Workers | `signoff-baseline-manifest` | 3 |
| **VLSI Orchestrator** | Orchestrator-Workers | `task-intake` | 3→4 |

---

## 🔨 Build Order

```
1. Common contracts + provenance ← foundation
2. Synthesis Regression Agent     ← first value
3. STA Closure + Physical Verification
4. ECO Revalidation (connects 3)
5. Orchestrator (after 2+ work standalone)
6. Remaining agents incrementally
7. Signoff Evidence Agent (capstone)
```

**"Demonstrate one specialist deeply before demonstrating ten shallowly."**

---

## 🧪 Testing Strategy

| Level | What | When |
|-------|------|------|
| Unit | Single tool/parser | Every tool change |
| Contract | Valid task accepted, invalid rejected | Every agent change |
| Workflow | Known fixture → correct findings | Before any refactor |
| Safety | Abstains when it should | Before any release |
| Cross-stage | Two+ agents coordinate | After orchestration |

---

## 🚫 Anti-Patterns

| Anti-Pattern | Fix |
|-------------|-----|
| Kitchen Sink Agent | One bounded mission per agent |
| Framework before pattern | Direct API calls first, frameworks later |
| Zero-Trust Agent | Explicit human approval gates for mutations |
| Silent Hallucination | Confidence reporting + abstention protocol |
| Gold-Plated MVP | 3 fixtures + working pipeline > perfect infra |
| Premature Orchestration | Specialist standalone first, orchestrator after |

---

## 📂 Project Structure

```
vlsi-multi-agent-system/
├── agents/          ← specialist agents (one per domain)
├── orchestrator/    ← VLSI Flow Orchestrator
├── shared-skills/   ← reusable capabilities (provenance, audit, etc.)
├── contracts/       ← shared task/result JSON schemas
├── platform/        ← artifact registry, evidence graph, job control
├── tool-adapters/   ← EDA tool wrappers (synthesis, STA, DRC, etc.)
├── policies/        ← methodology rules, safety constraints
├── evaluation/      ← fixtures, benchmarks, safety tests
├── docs/            ← this guide + quick reference
└── deployment/      ← production deployment configs
```

---

> **Remember:** Agents plan. Tools calculate. Humans decide. Keep it simple.
