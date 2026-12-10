# VLSI Multi-Agent System (WEFT)

[![CI](https://github.com/RAMA-L7/vlsi-multi-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/RAMA-L7/vlsi-multi-agent/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)
![Tests](https://img.shields.io/badge/Tests-100%20passed-brightgreen.svg)
![LLM](https://img.shields.io/badge/LLM-none%20(deterministic)-lightgrey.svg)

> **Evidence-first, deterministic multi-agent system for the VLSI design flow** —
> from synthesis QoR regression through STA, constraints, physical verification,
> ECO revalidation and signoff evidence. Every number an agent reports comes from a
> real EDA report parsed by a deterministic calculator, with provenance, confidence,
> and an honest *“insufficient evidence”* abstention when data is missing.

The system is built for a **single VLSI engineer working locally** (Linux/WSL2 for
real EDA flows, any OS for analysis): agents run and analyze flows inside a sandbox
copy of the project, evidence is aggregated by a LangGraph mission engine, and the
engineer decides — agents never overwrite golden files or declare tapeout signoff.

---

## Highlights

- **10 specialist agents + flow orchestrator**, all implemented, deterministic (no LLM), zero stubs
- **Tool Gateway** — agents consume one canonical evidence model; Yosys/OpenROAD/OpenSTA adapters validated, Synopsys/Cadence adapters drop-in
- **Proven on real designs** — Yosys → OpenSTA → OpenROAD PnR on an open-PDK (sky130hd) RTL design *and* on the real **secworks AES-128** core, with before/after agent verdicts matching ground truth (see [Real-design proof](#real-design-proof))
- **Reviewer dashboard** — live agent cards with one-click re-runs, baseline-vs-ECO metrics/charts, findings explorer, signoff checklist and raw tool-log viewer over the AES artifacts (screenshot in [Dashboard](#4-dashboard))
- **Tested** — 100 tests (`pytest -q`): orchestration, every agent, parsers, sandbox guardrails, E2E missions, dashboard API, real-artifact consistency
- **Autonomous execution, safely** — allowlisted tool runs in sandbox copies only, with budgets, timeouts and a kill switch

## Real-design proof

A real 8-bit ALU-pipeline RTL design was synthesized (Yosys), timed/power-analyzed
(OpenSTA), and placed & routed (OpenROAD, DRC-clean DEF) in WSL — then a late
8×8-multiply ECO-style change was applied and every agent re-run on the genuine
tool outputs:

| Metric | Baseline | Candidate | Agent verdict |
|---|---|---|---|
| WNS @ 5.0 ns | +0.35 ns | **−1.67 ns** | STA: `regression_detected` |
| Cells / area | 174 / 1599 µm² | 425 / 3687 µm² | Synthesis: `regression_detected` |
| Total power | 0.278 mW | 0.714 mW | Power: `power_regression` (+157%) |
| Wirelength / utilization | 3645 µm / 9.6% | 8254 µm / 22.2% | PnR: `regression_detected` (+126%) |
| DRC violations (final) | 0 | 0 | PV: `pv_clean` |
| Tapeout readiness | — | — | Signoff: `not_ready` (correct) |

Full artifacts, reproduction steps and limitations: **[docs/REAL_DESIGN_PROOF.md](docs/REAL_DESIGN_PROOF.md)** ·
design & flow: [`examples/real_design/`](examples/real_design/README.md)

### Also proven on AES-128 (secworks/aes, BSD)

The same agents were run on the real [secworks/aes](https://github.com/secworks/aes)
AES-128 core (15,162 sky130hd cells): baseline @32 ns **WNS +1.63** → ECO candidate
@28 ns **WNS −2.37** (exactly the 4 ns ECO delta; 25 violated paths), power
5.71 → 6.53 mW, PnR placement 28.1% utilization. Agents correctly return
`regression_detected` (synthesis/STA), `power_regression`, `eco_plan_ready`,
`clean` + period-change diff (constraint), `not_ready` (signoff), and PV honestly
abstains (detailed route exceeded the session timebox — see proof doc).
Details: **[docs/AES128_PROOF.md](docs/AES128_PROOF.md)** · design & flow: [`examples/aes128/`](examples/aes128/README.md) ·
live in the [dashboard](#4-dashboard).

## Architecture

```mermaid
flowchart TD
    CLI["weft.py CLI"] --> ORCH["Flow Orchestrator<br/>LangGraph mission engine<br/>(orchestration/)"]
    DASH["Dashboard<br/>FastAPI + SQLite<br/>(weft-dashboard/)"] --> ORCH
    ORCH --> AGENTS["10 specialist agents<br/>(agents/)"]
    AGENTS --> GW["Tool Gateway<br/>canonical parsers + adapters<br/>(tool_adapters/)"]
    GW --> TOOLS["Yosys · OpenSTA · OpenROAD<br/>Synopsys / Cadence (sample-verified)"]
    AGENTS --> EV["Evidence bundles<br/>findings · confidence · provenance<br/>(contracts/)"]
    ORCH --> EV
    RUN["SandboxRunner<br/>allowlist · budgets · STOP"] --> TOOLS
```

Design principles:

1. **Agents plan and execute; tools calculate; humans decide.** No number is ever guessed.
2. **One bounded mission per agent** — no kitchen-sink agents.
3. **Canonical evidence only** — agents never consume raw tool output; adapters translate every tool to one schema, so a new EDA tool is one adapter, not a rewrite.
4. **Abstain rather than fabricate** — missing/unparseable evidence returns `insufficient_evidence`.
5. **Autonomy with guardrails** — L0 analyze always; L1 execute only in sandbox copies via allowlisted commands; L2 (touching originals, declaring signoff) is never autonomous.

## Agents

| # | Agent | Mission | Example verdicts |
|---|---|---|---|
| 1 | Synthesis Regression | QoR comparison & regression attribution | `regression_detected`, `no_significant_change` |
| 2 | STA Closure | Path clustering, closure queue, WNS/TNS delta | `regression_detected`, `timing_clean` |
| 3 | Constraint Intent | SDC audit (clocks, delays, exceptions) + baseline diff | `clean`, `issues_found` |
| 4 | Physical Verification | DRC/LVS normalization, waiver governance | `pv_clean`, `clean_with_waivers`, `violations_found` |
| 5 | ECO Revalidation | Blast radius from manifest/SDC diffs → minimum rerun plan | `eco_plan_ready`, `no_eco_needed` |
| 6 | PnR Mission Control | Utilization, wirelength growth, post-route slack/DRC | `regression_detected`, `pnr_clean` |
| 7 | DFT Handoff | Scan-chain integrity & fault-coverage vs target | `dft_clean`, `chains_broken` |
| 8 | LEC Triage | Equivalence point classification | `equivalent_clean`, `inequivalences_found` |
| 9 | Power Integrity | Power growth, leakage share, IR-drop budget, EM | `power_regression`, `power_clean` |
| 10 | Signoff Evidence | Cross-stage tapeout checklist (advisory) | `ready_for_review`, `not_ready` |
| — | Flow Orchestrator | LangGraph mission planning, DAG execution, evidence aggregation | — |

Each agent: `agents/<id>/adapters/agent.py` (deterministic, shared [`agents/_common/engine.py`](agents/_common/engine.py)),
a worker in `orchestration/workers/`, fixtures, and tests. All emit the same
result contract (`contracts/`): findings with stable IDs, severity, evidence,
confidence, recommended actions and unresolved risks.

## Quick start

### Prerequisites

- Python 3.10+
- `pip install -r requirements.txt`
- Optional (real-tool runs): Yosys / OpenSTA / OpenROAD on Linux or WSL2 — adapters probe automatically (`weft.py tools`)

On Windows the Python launcher is `py` (e.g. `py weft.py agents`); elsewhere use `python3`.

### 1. Explore the system

```bash
git clone https://github.com/RAMA-L7/vlsi-multi-agent.git
cd vlsi-multi-agent
pip install -r requirements.txt

py weft.py agents   # list the 10 registered agents
py weft.py tools    # probe EDA adapters + maturity labels
```

### 2. Run a mission

Create a goal JSON, e.g. STA closure on the committed genuine OpenSTA reports
(baseline WNS +8.58 → candidate −0.22):

```json
{
  "worker_id": "sta-closure-agent",
  "task_id": "sta-demo-001",
  "work_dir": ".",
  "baseline_report": "agents/sta-closure-agent/fixtures/baseline_loose.timing.rpt",
  "candidate_report": "agents/sta-closure-agent/fixtures/candidate_tight.timing.rpt"
}
```

```bash
py weft.py run --goal goal.json --output mission_result.json
```

For a new design, start with `py weft.py init --design my_block` to create
`project.yaml` (tool binaries, PDK, corners, autonomy allowlist/budgets, thresholds).

### 3. Run agents standalone

Every agent has the same CLI shape, e.g. synthesis regression:

```bash
cd agents/synthesis-regression-agent
# work-dir = repo root, two levels up (use `py` on Windows, `python3` on Linux/macOS)
py adapters/agent.py --mode standalone \
  --task fixtures/tasks/task_standalone.json \
  --output result.json --work-dir ../..
```

### 4. Dashboard

```bash
py weft-dashboard/server.py    # http://localhost:8080  (PORT env overrides)
```

The dashboard is the fastest way to see the system working on a real project:
AES-128 KPI cards (WNS/area/power/wirelength, baseline vs ECO), charts, one card
per agent with **live re-run buttons** (`POST /api/run-agent/{id}` re-executes the
agent on the server against the real AES artifacts), a filterable findings
explorer, the signoff checklist, and an allowlisted raw tool-log viewer
(GET `/api/logs?path=…`, traversal-protected). Data APIs: `/api/health`,
`/api/real-project`, `/api/proof-findings`, `/api/signoff`.

![WEFT dashboard on the AES-128 proof](docs/dashboard_screenshot.png)

### 5. Tests

```bash
python -m pytest -q    # 100 tests: orchestration, agents, tool gateway, E2E, real-design + dashboard API
```

## Tool adapters & maturity

| Tool family | Adapter | Maturity |
|---|---|---|
| OpenSTA | `tool_adapters/open_tools.py` | **site-verified** — real reports committed & byte-reproducible |
| Yosys | `tool_adapters/open_tools.py` | **site-verified** — real synthesis executed (WSL) |
| OpenROAD | `tool_adapters/open_tools.py` | sample-verified — PnR executed in both real proofs (ALU detailed-route clean; AES placement/global-route, detailed route timeboxed); ORFS signoff flow (PDN/CTS) is future work |
| Synopsys DC / PrimeTime · Cadence Genus / Tempus / Calibre / Pegasus | `tool_adapters/licensed.py` | sample-verified parsers — validated on canonical-format reports; live validation at a licensed site (blueprint §5/§7) |

Canonical schemas live in [`contracts/`](contracts/): timing paths, constraint sets,
QoR/power metrics, PV violations, run manifests.

## Project structure

```
vlsi-multi-agent-system/
├── agents/                  # 10 specialist agents + _common engine
│   ├── synthesis-regression-agent/   sta-closure-agent/
│   ├── constraint-intent-agent/      physical-verification-agent/
│   ├── eco-revalidation-agent/       pnr-mission-control/
│   ├── dft-handoff-agent/            lec-triage-agent/
│   ├── power-reliability-agent/      signoff-evidence-agent/
│   └── _common/             # shared deterministic-agent engine + CLI
├── orchestration/           # Flow orchestrator: LangGraph mission engine, registry, 10 workers
├── orchestrator/            # Pointer doc (engine lives in orchestration/)
├── tool_adapters/           # Tool Gateway: canonical parsers, adapters, SandboxRunner
├── contracts/               # Canonical JSON schemas
├── weft.py                  # CLI: init / agents / tools / run / stop
├── weft-dashboard/          # FastAPI dashboard server + UI
├── dashboard/               # Dashboard DB schema + queries (used by weft-dashboard/)
├── examples/real_design/    # Real RTL design: flow scripts, real artifacts, proof runner
├── examples/aes128/         # secworks AES-128: synth/STA/PnR artifacts + proof runner + dashboard data
├── docs/                    # Blueprint, proof, architecture spec, guides (below)
├── tests/                   # Tool-gateway, agent, E2E-mission and proof tests
├── project.yaml             # Per-design config (tools, autonomy allowlist, budgets)
└── website/                 # Next.js landing page
```

## Documentation

| Document | Purpose |
|---|---|
| [docs/REAL_DESIGN_PROOF.md](docs/REAL_DESIGN_PROOF.md) | Real Yosys/OpenSTA/OpenROAD proof (ALU design): metrics, verdicts, reproduction, limitations |
| [docs/AES128_PROOF.md](docs/AES128_PROOF.md) | secworks AES-128 proof + dashboard guide: baseline-vs-ECO verdicts, flow discoveries, limitations |
| [docs/FORWARD_DEPLOYED_BLUEPRINT.md](docs/FORWARD_DEPLOYED_BLUEPRINT.md) | End-to-end implementation blueprint: decisions, architecture, phased plan, FDE operating model |
| [docs/WEFT_v2_Architecture_Specification.md](docs/WEFT_v2_Architecture_Specification.md) | Full platform architecture specification & roadmap |
| [docs/WEFT_v2_Architecture_Readiness_Review.md](docs/WEFT_v2_Architecture_Readiness_Review.md) | Independent architecture readiness review (68/100, risks & debt) |
| [docs/AGENT_BUILDING_GUIDE.md](docs/AGENT_BUILDING_GUIDE.md) | How to build a new specialist agent |
| [docs/AGENT_BUILDING_QUICK_REFERENCE.md](docs/AGENT_BUILDING_QUICK_REFERENCE.md) | One-page agent-building cheat sheet |
| [examples/real_design/README.md](examples/real_design/README.md) | Real-design experiment: reproduce the flow in WSL |
| [examples/aes128/README.md](examples/aes128/README.md) | AES-128 experiment: reproduce synth/STA/PnR + proof runner |

## Status & honest scope

**Implemented:** all 10 agents, orchestrator, Tool Gateway, sandbox autonomy,
CLI, reviewer dashboard (live agent re-runs over real AES artifacts), 100 passing
tests, and real-tool proofs on two open-PDK designs (ALU + secworks AES-128).

**Explicitly not claimed:**

- Licensed-tool (Synopsys/Cadence) *site* validation — adapters are sample-verified until a pilot at a licensed site (see blueprint §5/§7)
- Signoff-grade PnR (no PDN/CTS, single TT corner, ideal-clock pre-layout STA in the proof flow)
- DFT insertion / LEC tool runs (agents are fixture-validated; no real DFT/LEC tool output in the proof flow)
- Multi-team deployment (auth/Postgres/K8s) — out of scope by design for the single-engineer local product; LLM features — deterministic-only by design

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and improvements are welcome;
please run `python -m pytest -q` before submitting.

## License

[MIT](LICENSE) — see the LICENSE file. Copyright (c) 2026 RAMA-L7.
