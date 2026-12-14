# Forward-Deployed Engineering Blueprint — VLSI Multi-Agent System (WEFT)

**Version:** 1.0 (2026-12-10) · **Status:** Approved plan — implementation follows this document
**Role model:** Forward-Deployed Engineer (FDE) — one engineer who embeds with the user's
flow, maps their real tools/scripts/reports, builds agents against that reality, pilots in
shadow mode, then hands over a working system the design engineer runs daily.

---

## 0. Decisions locked with the owner (2026-12-10)

| Decision | Choice | Consequence for the blueprint |
|---|---|---|
| Primary user / deployment | **Single engineer, local** | No auth/RBAC/multi-team/Postgres/K8s in this sprint. SQLite + localhost dashboard + CLI are sufficient and are kept. |
| EDA tools available now | **Yosys / OpenROAD only** (no licensed tools) | Build and validate on open tools; design every parser so a Synopsys/Cadence adapter can be dropped in later (see §5 — yes, this is possible, and here is how). |
| Autonomy | **Fully autonomous execution** | Agents may run EDA flows end-to-end **inside a sandbox copy** of the project. Guardrails in §6 — autonomy to *execute and analyze*, never authority to overwrite golden inputs or declare tapeout signoff. This replaces the old read-only default in `instructions/safety-boundaries.md:20,49-58` and must be implemented as an explicit policy change, per-agent, in `agent.yaml`. |
| Agent build order | **Synthesis (done) → STA Closure → Constraint Intent → Physical Verification → ECO Revalidation** | §8 sprint plan follows exactly this order. Remaining 5 agents are roadmap (§9), not sprint scope. |
| LLM policy | **Deterministic only** | No LLM gateway in this plan. All intelligence is parsers, calculators, rules and ranking — reproducible, auditable, nothing leaves the machine. (The existing supervisor is already deterministic: `orchestration/supervisor.py:8`.) |
| Run environment | **Linux workstation/VM** | Real flows run on Linux. This Windows laptop is the dev/display machine; develop tool-facing code under WSL2, target a Linux VM/workstation for runs. |
| Timeline | **4–6 week focused sprint** | §8 is the sprint. Honest scope: hardening + 4 priority agents made real on open tools. The *full* 10-agent product is the roadmap in §9 — anyone promising all of it production-grade in 6 weeks is overselling. |

---

## 1. What we are trying to build (product definition)

A **local, evidence-first multi-agent system for a VLSI design engineer** that covers the
flow from synthesis through signoff:

```
Engineer makes a change (RTL / SDC / library / floorplan)
        │
        ▼
Mission created (CLI or dashboard) ──► Orchestrator plans a DAG of agent tasks
        │
        ▼
Agents run/analyze with real EDA tools ──► deterministic skills parse & calculate
        │
        ▼
Evidence bundle: findings + numbers + provenance + confidence (+ abstention)
        │
        ▼
Verdict the engineer can defend in a design review — or an honest "insufficient evidence"
```

Design principles (unchanged from `README.md:93-98`, with autonomy amendment in §6):

1. Agents plan and execute; **tools calculate**; every number comes from a parser/calculator, never from a guess.
2. One bounded mission per agent.
3. Read-only is the default *for the engineer's original files*; execution happens in sandbox copies (§6).
4. Every finding carries evidence, confidence and provenance (tool + version + input hashes).
5. **Abstain rather than fabricate** — missing evidence = escalation, not a guess.

**Definition of "whole project complete"** (end state, §9): 10 real specialist agents +
flow orchestrator, each validated on at least one real open-source flow; tool-adapter
layer covering open tools (verified) and Synopsys/Cadence formats (sample-verified);
CLI + dashboard; signoff evidence pack; full test suite green; runbooks.

---

## 2. What we have already achieved (verified baseline, 2026-12-10)

Verified by inspection + test execution, including an independent verifier pass:

| Asset | Reality |
|---|---|
| Synthesis Regression Agent | **Working deterministic core** (QoR diff, hierarchical attribution, manifest preflight, trajectories). `agent.yaml` = v0.1.0, status `development`. Runs standalone → `completed, 2 findings, regression_detected` on fixtures. 5 stored scenarios all correct vs ground truth. **But its unit tests are broken/stale** (10 failed/2 passed): they import non-existent skill modules, miss a `setUp`, and expect `summary["verdict"]` where code emits `overall_verdict`. |
| Orchestration engine (WEFT) | **Working**: LangGraph mission lifecycle, deterministic supervisor/planner, worker registry, task DAG, SQLite persistence, evidence aggregation. **47 tests pass.** |
| Workers | Synthesis = real wrapper. Constraint + STA = explicit stubs (`blocked`, confidence 0.0). The spec's claimed 3rd "custom" stub does not exist; claimed "14 E2E tests" do not exist. |
| Dashboard | Real FastAPI + SQLite server (`weft-dashboard/server.py`) + 48 KB single-page UI + `dashboard/database/` schema/queries. |
| Website | Next.js landing page only — marketing surface, not engineering UI. |
| Other 9 agents | Folders exist, **0 files**. Root `platform/ contracts/ tool-adapters/ policies/ deployment/ evaluation/ shared-skills/` = 0 files. 3 of 5 skills are `SKILL.md` docs with no scripts. |
| Platform hygiene | No root `pyproject.toml`/`requirements.txt` (only `weft-dashboard/requirements.txt`), no `.git` in this copy, no CI. README run command uses a `--work-dir` depth that fails on this layout (`../../../../` → `insufficient_evidence`; `../../..` works). |
| Self-assessment | `docs/WEFT_v2_Architecture_Readiness_Review.md`: **68/100, HIGH risk, single-user prototype** — no auth, single process, no worker isolation, no tool/LLM gateway. Under the single-engineer-local decision, most of that is accepted scope, not debt to fix now. |

**Honest summary:** Phase 1 "Foundation" (spec §19) is substantially real for
*one* agent + orchestration + dashboard. Everything else is scaffolding and specifications.

---

## 3. How this is useful in real VLSI engineering work

The system does not replace EDA tools or the engineer. It replaces the **manual,
error-prone glue work** between tool runs that fills a PD/STA engineer's day:

### 3.1 The daily pains it removes

| Engineer's pain today | How the system attacks it |
|---|---|
| "Overnight synthesis run regressed — why?" Engineer opens two timing/area/power reports side-by-side in spreadsheets, hunts diffs by hand. | Synthesis agent diffs baseline vs candidate QoR, attributes each delta to the changed input (RTL block, SDC, library, clock) with evidence + confidence, and proposes bounded re-runs. |
| "WNS is −180 ps. Which paths, which corners, what do I fix first?" Engineer eyeballs PrimeTime/Tempus path reports (thousands of paths). | STA agent clusters violating paths by startpoint/endpoint/path-group, ranks by slack × fanout, tracks scenario (corner) deltas, and emits a closure queue — fix the top cluster, not path #4,317. |
| "Timing is clean but did anyone check the constraints?" False paths, missing multicycle, unconstrained clocks are discovered at STA — or at tapeout. | Constraint agent audits SDC semantically **before** STA: every clock defined/uncertain, exception coverage, unused/generated clocks, top-vs-block consistency. |
| "LVS/DRC is red the night before tapeout." Waivers scattered across emails; nobody knows if a DRC was properly waived or lost. | Physical Verification agent normalizes DRC/LVS/antenna results into one violation list with waiver governance — each waiver needs owner + justification + expiry in the evidence pack. |
| "Late RTL change — what must we re-run?" Either re-run everything (days) or guess (risky). | ECO agent computes blast radius from the input diff and emits the **minimum rerun DAG** (blocks/corners/checks actually affected) through the orchestrator. |
| "Are we ready for tapeout?" Evidence lives in five tools, three directories and one engineer's memory. | Signoff Evidence agent (capstone, roadmap) assembles the cross-stage pack: every check, its verdict, its artifact hashes — the review meeting reads one document. |

### 3.2 Concrete usage scenarios (single engineer, local)

1. **Morning regression triage.** Overnight Yosys/OpenROAD (or DC/Genus at a licensed
   site) runs finish → engineer runs `weft run goal.json` → coffee later, dashboard shows
   verdict, top findings, attributed cause, recommended experiment. No spreadsheet diffing.
2. **Pre-STA constraint audit.** Before spending license-hours on STA, Constraint agent
   verifies the SDC actually says what the design intent claims. Catches the missing
   false-path that would have silently hidden a real violation.
3. **Autonomous what-if loop.** Engineer asks "what if I relax this clock / swap this
   library?" Agent clones the project into its sandbox, runs the flow, diffs QoR/STA,
   reports back — original golden files untouched (§6).
4. **Late ECO week.** RTL fix lands two days before tapeout. ECO agent diffs inputs,
   lists affected blocks/corners, generates the minimum rerun mission DAG; engineer
   approves the *plan*, agents execute it, evidence accumulates for the signoff review.
5. **New-joiner / contractor ramp.** The evidence pack + trajectories explain *why* the
   flow is the way it is — every past verdict links to artifacts, hashes and reasoning.

### 3.3 Value measurement (pilot metrics — targets to measure, not promises)

During the pilot (§7) we measure, per regression cycle: triage time before/after,
attribution accuracy vs the engineer's own ground-truth call, number of constraint/PV
issues caught pre-run, and rerun compute avoided by ECO minimum-DAG vs re-run-everything.
These numbers — not architecture diagrams — are the FDE's proof of value.

---

## 4. Target architecture (blueprint)

```
┌─────────────────────────────────────────────────────────────────┐
│ PRESENTATION   CLI (primary, single-engineer)  Dashboard (existing)│
├─────────────────────────────────────────────────────────────────┤
│ ORCHESTRATION  WEFT mission engine (exists, hardened §8-P0)       │
│                LangGraph DAG · supervisor · registry · SQLite     │
├─────────────────────────────────────────────────────────────────┤
│ AGENTS         10 specialists + Flow Orchestrator (1 real today)  │
│                Synthesis │ STA │ Constraint │ PhysVerif │ ECO     │
│                PnR │ DFT │ LEC │ Power │ Signoff (roadmap)       │
├─────────────────────────────────────────────────────────────────┤
│ SKILLS         Deterministic parsers/calculators/rules per agent  │
│                (this is where engineering intelligence lives)     │
├─────────────────────────────────────────────────────────────────┤
│ TOOL GATEWAY   NEW: ToolAdapter contract (§5)                     │
│                probe version · run (sandbox) · parse → canonical  │
│                OpenROAD/Yosys/OpenSTA adapters NOW                │
│                Synopsys/Cadence adapters as drop-in parsers later │
├─────────────────────────────────────────────────────────────────┤
│ EVIDENCE       Canonical schemas (contracts/) · trajectories      │
│                recorder/verifier · content hashes · abstention    │
├─────────────────────────────────────────────────────────────────┤
│ POLICY         Autonomy envelope, allowlists, budgets (§6)        │
│ CONFIG         project.yaml per design: tools, PDK/libs, corners, │
│                golden baseline, budgets — filled at onboarding    │
└─────────────────────────────────────────────────────────────────┘
```

Key architectural rule that makes licensed-tool adoption possible (§5): **agents never
consume raw tool output.** Adapters translate every tool's native reports into canonical
schemas (`contracts/`): `QoRMetrics`, `TimingPaths`, `ConstraintSet`, `PVViolations`,
`Manifest`. Analysis skills, agents, orchestration and dashboard only ever see canonical
data. A new EDA tool = one new adapter + its parser tests. Nothing upstream changes.

---

## 5. "We have no licensed tools — can open-source work be adopted to Synopsys/Cadence?"

**Yes — this is the standard adapter pattern, and the architecture above is chosen
specifically for it.** What transfers, what doesn't, and the honest limits:

| Agent | Open-source path (build & validate NOW) | Licensed adoption (drop-in adapter LATER) |
|---|---|---|
| Synthesis Regression | Yosys `synth` + OpenROAD synthesis; parse `stat`/QoR reports → `QoRMetrics` | Synopsys Design Compiler, Cadence Genus: parse their area/timing/power reports → same `QoRMetrics`. Metrics (WNS/TNS/area/leakage/dynamic/cells) are industry-standard concepts with tool-specific report formats — the diff/attribution engine is untouched. |
| STA Closure | OpenSTA: `report_timing` paths → `TimingPaths` | PrimeTime (Synopsys) / Tempus (Cadence): path-report parsers → same schema (startpoint, endpoint, path group, slack, levels, arrival/required). Clustering/closure-queue logic is tool-agnostic. |
| Constraint Intent | Custom SDC parser (SDC is a standard Tcl subset — tool-agnostic by nature) + OpenSTA `read_sdc` cross-check | Same SDC parser; plus DC/FC `check_timing` and Genus `check` report parsers as extra evidence sources. |
| Physical Verification | OpenROAD detailed-route + KLayout DRC + Netgen LVS on an open PDK (sky130 / Nangate45) | Calibre (Siemens) / Pegasus (Cadence) / IC Validator (Synopsys) DRC-LVS summary parsers → same `PVViolations` + waiver schema. |
| ECO Revalidation | Input-diff → blast-radius engine (tool-agnostic; reuses synthesis manifest diff) | Same engine; rerun DAG targets whatever tools the site configures in `project.yaml`. |

Rules that keep this honest:

- Every adapter is labeled **`site-verified`** (ran against the real licensed tool) or
  **`sample-verified`** (parser tested against sample reports published in tool docs /
  provided by the customer). We will not claim licensed validation we cannot perform.
- Adapters record tool name + exact version in provenance; **version mismatch between
  baseline and candidate ⇒ abstain**, not a silent diff (existing rule,
  `safety-boundaries.md:33`). This is how real flows survive tool-version drift.
- At a licensed customer site, the FDE's first week is flow discovery (§7): their
  Tcl/Makefile entry points, report formats, corner setup and license queues become
  the adapter mapping table. The agents and evidence contracts do not change.

---

## 6. Fully-autonomous execution — envelope and guardrails

The owner chose fully autonomous. Implemented as **autonomous execution inside a
sandbox, advisory signoff authority** — the only form of "fully autonomous" that is
safe to run on a real design:

| Level | Agent may do unattended | Examples |
|---|---|---|
| L0 Read/analyze (always) | Parse any report/log in the project | Diff QoR, cluster STA paths, audit SDC |
| L1 Execute in sandbox (autonomous) | Copy project → `runs/<mission_id>/workspace`, run allowlisted tool commands from `project.yaml`, within time/CPU/license budgets, then analyze results | "Re-run synthesis with library X", "Re-run STA on new SDC" |
| L2 Never autonomous | Modify original/golden files; delete evidence; change tool config in the source tree; declare tapeout/signoff readiness | Output is `ready_for_review` with evidence — a human signs |

Guardrails (all enforced in code, not instructions): command allowlist per project;
per-mission time/token/license budgets; workspace copies only (source tree read-only
to agents); hard kill switch (`weft stop`); every execution recorded as a trajectory
with input hashes + tool versions; abstention on any parse/version/budget failure.
The `safety-boundaries.md` amendment (approval gates → autonomy envelope) is a Phase-0
deliverable so docs and code never disagree.

**Does not apply to:** licensed flows at a customer site until the site's CAD team
approves the envelope in writing — there, autonomy starts at L0 (shadow mode, §7)
and earns L1.

---

## 7. Forward-deployed operating model (how we deliver it at a real site)

1. **Discover (days 1–2 on site).** Map the actual flow: entry scripts (Makefile/Tcl),
   tool versions, PDK/library corners, where reports land, license queue behavior.
   Output: filled `project.yaml` + adapter mapping table (§5).
2. **Map (day 2–3).** Point parsers at the site's real report formats; replay last
   week's golden regression through the agents offline.
3. **Shadow pilot (week 1–2).** Agents analyze, engineer decides. We score agent
   verdicts/attributions against the engineer's ground truth on every run — the
   accuracy metric from §3.3. No tool execution by agents yet (L0 only).
4. **Tune.** Thresholds (regression sensitivity, path-cluster ranking, SDC rules) are
   adjusted from shadow-mode misses — recorded as config, never hard-coded guesses.
5. **Autonomy ramp.** L0 → L1 sandbox execution once shadow accuracy is accepted by
   the design lead; budgets and allowlists reviewed with CAD team.
6. **Handover.** Runbooks per agent, dashboard/CLI training, trajectory replay drills,
   and the signoff-pack export as the team's review artifact.

On this laptop the same loop runs against Yosys/OpenROAD + an open PDK sample design
(sky130 or Nangate45 via OpenROAD-flow-scripts) under WSL2, deployed to the Linux VM.

---

## 8. Implementation plan — 4–6 week sprint (single engineer, local, Linux target)

Each phase ends at a **gate**: tests green + a live demo on the sample design.
No phase starts until the previous gate passes. This plan is the implementation order.

### Phase 0 — Stabilize the foundation (Week 1) · *trust nothing untested*
- Fix synthesis-agent test suite: implement the two missing skill scripts
  (`qor-delta-analysis`, `synthesis-log-normalizer`) **or** rewrite tests against the
  real modules; fix `setUp`/`overall_verdict` mismatches. Gate: agent tests green.
- Fix README run command (`--work-dir` depth) + add root `pyproject.toml`/
  `requirements.txt` (langgraph, fastapi, uvicorn, pyyaml, pytest) so the project
  installs with one command. Add `.gitignore`; initialize git in this copy.
- Amend `safety-boundaries.md` + `agent.yaml` permissions to the §6 autonomy envelope.
- Relocate the misplaced nested trajectories (`vlsi-multi-agent-system/vlsi-multi-agent-system/`
  holds only 5 scenario JSONs that belong in `trajectories/`) and lock the canonical tree layout.
- **Demo:** clean-clone → run agent standalone + orchestration tests, all green.

### Phase 1 — Canonical evidence model + Tool Gateway skeleton (Weeks 1–2)
- Fill `contracts/` with canonical JSON schemas: `QoRMetrics`, `TimingPaths`,
  `ConstraintSet`, `PVViolations`, generalized `Manifest` (evolve the existing
  synthesis manifest format, don't replace it).
- Implement `ToolAdapter` contract: `probe()` (tool+version), `run()` (sandboxed,
  §6), `parse()` (native report → canonical). First adapters **parse-only**:
  Yosys/OpenROAD-synth reports, OpenSTA timing reports.
- `project.yaml` per-design config (tools, PDK/libs, corners, golden dir, budgets)
  + `weft init` onboarding command. CLI becomes the primary interface:
  `weft run goal.json`, `weft stop`, `weft report <mission>`.
- **Demo:** one sample design (sky130/Nangate45), OpenROAD flow produces reports,
  adapters normalize them, synthesis agent verdicts from canonical data only.

### Phase 2 — STA Closure Agent, real (Weeks 2–3) · *priority 1*
- Skills: OpenSTA timing-report parser → `TimingPaths`; path clustering
  (startpoint/endpoint/path-group); multi-corner scenario delta; closure queue ranking.
- Replace `sta_worker.py` stub with the real worker; scenario benchmarks with
  ground truth (same pattern as synthesis A–E), incl. clean-run negative case.
- Licensed path: PrimeTime/Tempus report-format parser spec + sample-report tests,
  labeled *sample-verified* (§5).
- **Demo:** seeded timing regression on sample design → agent clusters paths,
  names the responsible clock/constraint change, ranks fixes.

### Phase 3 — Constraint Intent Agent, real (Weeks 3–4) · *priority 2*
- Skills: SDC parser (bounded Tcl subset; abstain on unsupported commands) →
  `ConstraintSet`; checks: clock definitions/uncertainty, false-path & multicycle
  coverage, unconstrained/unused clocks, generated-clock consistency, block/top diff.
- Replace `constraint_worker.py` stub; benchmark cases = seeded SDC defects with
  known answers (missing exception, wrong period, combinational-loop exception...).
- Cross-feeds STA agent: STA verdicts annotate paths covered by suspect exceptions.
- **Demo:** engineer corrupts one SDC line → agent flags it before any STA run.

### Phase 4 — Physical Verification Agent, real (Weeks 4–5) · *priority 3*
- Skills: KLayout DRC + Netgen LVS summary parsers → `PVViolations`; OpenROAD
  route/DRC hooks; waiver schema (owner, justification, expiry, approver).
- Benchmarks: seeded DRC/LVS defects on the sample design; waiver-governance cases.
- Licensed path: Calibre/Pegasus/ICV summary parsers, *sample-verified* (§5).
- **Demo:** routed sample block → PV agent reports violations, tracks waivers,
  emits signoff-style evidence list.

### Phase 5 — ECO Revalidation Agent + autonomous missions (Weeks 5–6) · *priority 4*
- Skills: input-diff blast-radius (reuse synthesis manifest/SDC diff machinery);
  minimum-rerun DAG generation into the existing mission engine; affected-corner/
  block computation.
- Wire the full loop: `weft run` mission → sandbox execution (L1) → tool adapters →
  agents → evidence → dashboard. Kill switch, budgets, trajectory replay drill.
- **Demo (sprint capstone):** late RTL+SDC change on sample design → ECO agent emits
  minimum rerun mission → autonomous sandbox execution → synthesis+STA+PV evidence
  pack on the dashboard, golden files untouched (hash-verified).

### Phase 6 — Harden & hand over (Week 6, overlapping)
- Full test gate: unit + contract (per-adapter sample reports) + scenario benchmarks
  + E2E on sample design. Trajectory verifier replay of every demo mission.
- Runbooks: per-agent "what it checks / when it abstains / how to interpret";
  FDE shadow-mode scoring sheet (§3.3, §7) for the first licensed-site pilot.
- **Sprint exit:** 5 real agents (Synthesis + 4) on open tools, autonomous sandbox
  missions, green tests, documented. That is a *usable product*, not the final one.

---

## 9. Roadmap after the sprint (the remaining "whole project")

In order, each gated the same way: PnR Mission Control → DFT Handoff → LEC Triage →
Power Integrity & Reliability → **Signoff Evidence Agent (capstone)** → VLSI Flow
Orchestrator polish. Platform items only when a real user needs them: skill platform/
plugin discovery (when a 2nd team onboards), Postgres/auth/K8s (only for multi-team
deployment — explicitly out of scope for the local single-engineer product), and
per-site licensed-tool adapter verification (§5) done during FDE pilots.

**Addendum 2026-12-10 (real-design proof):** `examples/real_design` + `docs/REAL_DESIGN_PROOF.md`
execute the §8 demo gates on a real open-PDK design in WSL — Yosys synthesis →
OpenSTA timing/power → OpenROAD PnR (floorplan/place/route, DEF + 0 DRC) →
all agents on the real artifacts. Candidate (8×8-multiply ECO) correctly
flagged: synthesis/STA/power/PnR `regression_detected`, constraint clean/diff
correct, PV clean, signoff `not_ready`. See proof doc §6 for limitations.

**Addendum 2026-12-10 (AES-128 + dashboard):** the same flow was demonstrated on the
real secworks/aes AES-128 core (15,162 sky130hd cells; baseline @32 ns WNS +1.63 →
ECO @28 ns −2.37, agents reproduce identically) and a reviewer dashboard
(`weft-dashboard/`, `/api/real-project`, live `/api/run-agent/{id}`) now serves
those artifacts. AES detailed routing exceeded the session timebox after
placement/global-route (documented in `docs/AES128_PROOF.md` §6); PV abstains
there by design. See `docs/AES128_PROOF.md`.

**Addendum 2026-12-14 (AES detailed route completed):** flow v3
(`examples/aes128/flow/run_pnr_aes3.tcl`: CTS + 1400 µm die + 20-iteration
global route + clock on met2–met5) ran unattended to convergence —
TritonRoute 33,957 → 0 violations, 696,434 µm wire, PnR agent `pnr_clean`,
PV agent `pv_clean` on the real `pnr_v3.drc.rpt`. The remaining PnR caveat
is no PDN and zero-wire-RC post-route timing (not a signoff claim). See
`docs/AES128_PROOF.md` §6.

**Addendum 2026-12-14 (DFT scan insertion proven):** the DFT API was
established from this OpenROAD build's own Tcl procs (`set_dft_config`,
no-arg `scan_replace`, `execute_dft_plan`, `report_chain_metrics`) and
exercised on the ALU baseline: 34 `sdfxtp_1` scan flops, 4 chains
(9+9+9+7), DFT agent `clean_with_warnings` (`coverage_missing` — ATPG
coverage is downstream of insertion). Canonical scan parser extended for
the OpenROAD plan/CSV formats. See `examples/lec_dft_demo/README.md`.

## 10. Testing & validation strategy (applies to every phase)

1. **Unit** — deterministic skills on crafted inputs (ground-truth fixtures).
2. **Contract** — every adapter: sample native reports → canonical schema validation.
3. **Scenario benchmarks** — seeded-defect designs with known answers (pattern:
   synthesis scenarios A–E), including clean-run negatives; abstention cases must
   abstain, not guess.
4. **E2E** — real Yosys/OpenROAD(+OpenSTA/KLayout/Netgen) flow on sky130/Nangate45
   sample design, from `weft run` to dashboard evidence.
5. **Shadow scoring** (licensed sites) — agent vs engineer verdicts logged per run (§7).
6. **Regression gate** — one pytest command; CI added when the repo gains a remote
   workflow (not before it's needed).

## 11. Risks & mitigations

| Risk | Mitigation in this plan |
|---|---|
| Report formats drift across tool versions | Adapters version-stamped; mismatch ⇒ abstain (§5); contract tests per format version |
| No licensed tools to validate Synopsys/Cadence adapters | Maturity labels (*sample-* vs *site-verified*); FDE pilot protocol (§7) is where site verification happens |
| Fully-autonomous runs damage a real design | §6 envelope: sandbox copies only, allowlists, budgets, kill switch, hash-verified goldens |
| Scope: 10 agents in 6 weeks is not credible | Sprint = hardening + 4 priority agents (§8); rest is gated roadmap (§9) |
| Windows laptop vs Linux EDA reality | WSL2 for dev, Linux VM/workstation target (§0); no Windows-only path assumptions in adapters |
| SDC is full Tcl — parser completeness | Bounded subset + abstain on unsupported constructs; OpenSTA `read_sdc` cross-check (§8-P3) |
| Current test suite is broken, hiding regressions | Phase 0 fixes tests *before* new agents; no new agent merges on red tests |

## 12. Immediate next actions (in order)

1. Phase 0 ticket list: fix synthesis tests → green; root `pyproject.toml` +
   requirements; README `--work-dir` fix; `safety-boundaries.md` autonomy amendment;
   git init + `.gitignore`; relocate misplaced nested trajectories.
2. Pick the sample design + open PDK (sky130 via OpenROAD-flow-scripts recommended)
   and stand up the WSL2/Linux-VM OpenROAD flow — this is the validation backbone
   for Phases 1–5.
3. Phase 1: canonical schemas in `contracts/` + `ToolAdapter` skeleton + `project.yaml`.
4. Then Phases 2–5 in the owner's priority order, demo-gated per §8.

*This blueprint supersedes README "Build Order" (`README.md:46-55`) where they
conflict; the README will be updated in Phase 0 to point here.*

---

## 13. Implementation status (2026-12-10, autonomous execution)

Implemented end-to-end following §8, plus the §9 remaining agents in the same
sprint at the owner's direction ("complete everything"):

| Phase | Status | Evidence |
|---|---|---|
| P0 Stabilize | ✅ Done | Synthesis tests 12/12 (real skill scripts `extract_qor.py`/`compare_qor.py`/`normalize_log.py` implemented; fixture hashes corrected; `verdict` alias added); root `pyproject.toml`+`requirements.txt`; autonomy amendment in `safety-boundaries.md`/`agent.yaml`; `.gitignore`; misplaced trajectories relocated |
| P1 Tool Gateway | ✅ Done | `tool_adapters/` (canonical parsers for timing/SDC/power/area/DRC/LVS/PnR/scan/LEC/IR, `ToolAdapter` contract, `SandboxRunner` with allowlist/sandbox/STOP/timeout); 5 canonical schemas in `contracts/`; `project.yaml`; `weft.py` CLI (init/agents/tools/run/stop) |
| P2 STA Closure | ✅ Done | Real worker (stub replaced); validated on **genuine OpenSTA 2.2.0 reports** generated in WSL (sky130hd): baseline WNS +8.58 → candidate −0.22 `regression_detected` with correct closure queue. Fixtures + reproducible generation script committed under `agents/sta-closure-agent/fixtures/` (see its README.md) |
| P3 Constraint Intent | ✅ Done | Real worker (stub replaced); SDC parser + 10 deterministic checks + baseline diff; clean/seeded-defect fixtures verified |
| P4 Physical Verification | ✅ Done | DRC/LVS canonicalization + waiver governance (justification/owner/expiry) |
| P5 ECO + autonomous missions | ✅ Done | Blast-radius → `rerun_plan`; sandbox loop test: allowlisted stand-in flow script runs in a copy and writes a timing report, STA agent analyzes it, originals untouched (asserted in test). A live autonomous run of a real EDA binary on a sample design remains a pilot-step (§7), not claimed here |
| §9 Remaining agents | ✅ Done | PnR Mission Control, DFT Handoff, LEC Triage, Power Integrity, Signoff Evidence — all real deterministic workers registered (10 total, no stubs remain) |
| Orchestrator | ✅ Done | Existing LangGraph engine documented as the flow orchestrator (`orchestrator/README.md`) |

**Test gate:** `py -m pytest -q` → **106 passed** (47 orchestration + 12 synthesis +
47 new tool-gateway/agent/E2E/real-design-proof/dashboard-API/repo-sync tests). Dashboard smoke-tested via FastAPI
TestClient: `/api/agents` returns all 10 agents `active` v1.0.0; `/` serves the UI.

**Real-tool validation (honest scope):** Yosys synthesis and OpenSTA timing were
executed for real in WSL Ubuntu (yosys 0.33, OpenSTA 2.2.0, sky130hd liberty).
OpenROAD binary is present in WSL but no full ORFS P&R run was executed in this
sprint; PnR/DFT/LEC/Power/PV parsers are validated on canonical-format fixtures.
Synopsys/Cadence adapters remain `sample_verified` per §5 until a licensed site
validates them (FDE pilot, §7). Multi-team/Postgres/K8s/auth remain explicitly
out of scope per §0 (single-engineer local).
