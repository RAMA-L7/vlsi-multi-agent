# VLSI Multi-Agent System

> Modular multi-agent system for the VLSI design flow — from synthesis through final signoff.

## Architecture

```
                    ┌───────────────────────┐
                    │  VLSI Flow Orchestrator│
                    └──────────┬────────────┘
                               │
         ┌─────────────────────┼─────────────────────┐
         │                     │                     │
         ▼                     ▼                     ▼
  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐
  │ Synthesis    │    │ STA Closure  │    │ Physical     │
  │ Regression   │    │ Agent        │    │ Verification │
  │ Agent        │    │              │    │ Agent        │
  └──────────────┘    └──────────────┘    └──────────────┘
         │                     │                     │
         └─────────────────────┼─────────────────────┘
                               │
                    ┌──────────┴──────────┐
                    │   Shared Platform   │
                    │ (provenance, audit, │
                    │  approvals, jobs)   │
                    └─────────────────────┘
```

## Agents

| # | Agent | Status | Mission |
|---|-------|--------|---------|
| 1 | **Synthesis Regression Agent** | ✅ Implemented | QoR comparison & regression attribution |
| 2 | Constraint Intent Agent | ✅ Implemented | SDC semantics & exception coverage |
| 3 | LEC Triage Agent | ✅ Implemented | Equivalence failure classification |
| 4 | DFT Handoff Agent | ✅ Implemented | DFT intent consistency across teams |
| 5 | PnR Mission Control | ✅ Implemented | Floorplan through routing & run ops |
| 6 | STA Closure Agent | ✅ Implemented | Path clustering, closure queue & WNS/TNS delta |
| 7 | ECO Revalidation Agent | ✅ Implemented | Blast-radius & minimum rerun planning |
| 8 | Physical Verification Agent | ✅ Implemented | DRC/LVS/PERC/waiver governance |
| 9 | Power Integrity & Reliability Agent | ✅ Implemented | IR/EM/thermal/aging coverage |
| 10 | Signoff Evidence Agent | ✅ Implemented | Cross-stage tapeout evidence (advisory) |
| — | VLSI Flow Orchestrator | ✅ Implemented | LangGraph mission engine in `orchestration/` |

All 10 agents are deterministic (no LLM): every number comes from a parser/calculator
via the Tool Gateway (`tool_adapters/`). See `docs/FORWARD_DEPLOYED_BLUEPRINT.md`.

## Build Order

```
Step 1: Synthesis Regression Agent        ✅ DONE
Step 2: STA Closure + Physical Verification ✅ DONE
Step 3: ECO Revalidation Agent            ✅ DONE
Step 4: Remaining agents incrementally    ✅ DONE (PnR, DFT, LEC, Power)
Step 5: VLSI Flow Orchestrator            ✅ DONE (LangGraph mission engine)
Step 6: Signoff Evidence Agent (capstone) ✅ DONE
Platform: Tool Gateway + canonical contracts + autonomous sandbox runner ✅ DONE
```

## Getting Started

### Prerequisites
- Python 3.10+
- `pip install -r requirements.txt` (langgraph, fastapi, uvicorn, pyyaml, pytest)
- Optional real-tool validation: Yosys/OpenROAD/OpenSTA on Linux/WSL2 (adapters probe automatically)

### Run everything through the CLI (from repo root)

```bash
py weft.py agents     # list the 10 registered agents
py weft.py tools      # probe EDA tool adapters (open + licensed)
py weft.py init --design my_block   # create project.yaml
py weft.py run --goal goal.json --output mission_result.json
```

### Run the Synthesis Regression Agent standalone

```bash
cd agents/synthesis-regression-agent

# Run with test fixtures (work-dir = repo root, three levels up)
python adapters/agent.py \
  --mode standalone \
  --task fixtures/tasks/task_standalone.json \
  --output result.json \
  --work-dir ../../..
```

### Run the STA Closure Agent on genuine OpenSTA reports

```bash
# from repo root; fixtures are real OpenSTA 2.2.0 output (sky130hd)
python agents/sta-closure-agent/adapters/agent.py \
  --task agents/sta-closure-agent/fixtures/task_sta.json \
  --output runs/sta_demo_result.json \
  --work-dir .
```

### Run Tests (90 tests: orchestration + all agents + tool gateway + E2E missions + real-design proof)

```bash
# from repo root
python -m pytest -q
```

## Documentation

| Document | Description |
|----------|-------------|
| `docs/AGENT_BUILDING_GUIDE.md` | Comprehensive agent building reference |
| `docs/AGENT_BUILDING_QUICK_REFERENCE.md` | One-page cheat sheet |
| `agents/synthesis-regression-agent/instructions/` | Agent role, safety, and mode instructions |

## Design Principles

1. **Agents plan. Tools calculate. Humans decide.**
2. **One bounded mission per agent** — no kitchen-sink agents
3. **Start simple, add complexity only when proven insufficient**
4. **Read-only analysis is the default** — mutations require approval
5. **Every finding has evidence, confidence, and provenance**
6. **Abstain rather than fabricate** — missing evidence = escalation

## Tech Stack

- **Backend**: None required — fully deterministic, no LLM (owner decision, blueprint §0)
- **Language**: Python 3.10+ (deterministic tooling + agent logic)
- **Orchestration**: LangGraph mission engine (`orchestration/`), SQLite persistence
- **EDA tools**: Yosys/OpenROAD/OpenSTA adapters (validated); Synopsys/Cadence adapters sample-verified
- **Dashboard**: FastAPI + SQLite (`weft-dashboard/server.py`, port 8080)

## Project Structure

```
vlsi-multi-agent-system/
├── agents/              ← 10 specialist agents (all implemented, deterministic)
│   ├── synthesis-regression-agent/
│   ├── sta-closure-agent/          ← validated on real OpenSTA reports
│   ├── constraint-intent-agent/
│   ├── physical-verification-agent/
│   ├── eco-revalidation-agent/
│   ├── pnr-mission-control/  dft-handoff-agent/  lec-triage-agent/
│   ├── power-reliability-agent/  signoff-evidence-agent/
│   └── _common/             ← shared deterministic-agent engine
├── orchestration/       ← Flow Orchestrator: LangGraph mission engine + 10 workers
├── orchestrator/        ← pointer doc (engine lives in orchestration/)
├── tool_adapters/       ← Tool Gateway: canonical parsers + adapters + sandbox runner
├── contracts/           ← Canonical schemas (timing/constraints/QoR/PV/manifest)
├── weft.py              ← CLI: init / agents / tools / run / stop
├── dashboard/           ← Dashboard DB schema + queries (FastAPI server in weft-dashboard/)
├── docs/                ← Guides, WEFT v2 spec, FORWARD_DEPLOYED_BLUEPRINT.md
├── tests/               ← Tool-gateway, all-agent, and E2E mission tests
├── project.yaml         ← Per-design config (tools, allowlist, budgets, thresholds)
└── website/             ← Next.js landing page
```
