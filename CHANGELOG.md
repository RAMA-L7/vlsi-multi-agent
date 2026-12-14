# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/);
versioning follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.2.0] - 2026-12-14

### Added

- **AES-128 real-project proof** (`examples/aes128/`, `docs/AES128_PROOF.md`):
  secworks/aes synthesized (Yosys), timed/powered (OpenSTA), placed &
  global-routed (OpenROAD) on sky130hd; baseline @32 ns vs clock-ECO @28 ns
  evaluated by all agents on genuine artifacts.
- **AES detailed routing completed** (flow v3, `flow/run_pnr_aes3.tcl`):
  TritonRoute converged 33,957 → 0 violations (696,434 µm wire, 144,920
  vias); PnR agent `pnr_clean`, PV agent `pv_clean` on the real artifacts.
- **Real DFT scan-insertion demo** (`examples/lec_dft_demo/`): OpenROAD
  `set_dft_config`/`scan_replace`/`execute_dft_plan` on the ALU baseline —
  34 `sdfxtp_1` scan flops in 4 chains; canonical scan parser extended for
  OpenROAD plan/metrics formats; DFT agent `clean_with_warnings`
  (`coverage_missing` — no ATPG in the insertion tool).
- **DFT scan insertion on AES-128 itself** (`examples/aes128/flow/run_scan_aes.sh`):
  all 2,987 flops converted to scan flops, 6 chains (498×5 + 497).
- **Reviewer dashboard** (`weft-dashboard/`): KPI/chart views over the AES
  proof, live agent re-runs (`POST /api/run-agent/{id}`), findings explorer,
  signoff checklist and allowlisted log viewer
  (`/api/real-project`, `/api/proof-findings`, `/api/signoff`, `/api/logs`).
- **Hardening**: repo-sync guard tests (discovery/dashboard copies can't
  drift), CI `website-build` job on every push/PR, pinned `constraints.txt`
  (Python 3.10 freeze), `SECURITY.md`, Dependabot, issue templates.
  Test suite now 106 tests.

### Fixed

- CI portability: fixture/test paths are now repo-root-relative (no longer
  assume the checkout folder is named `vlsi-multi-agent-system`); committed
  `*.log` fixtures/proof artifacts are no longer excluded by `.gitignore`
  (log ignore scoped to the repo root); hashed fixtures LF-normalized with
  `.gitattributes` so manifest SHA-256 validation is checkout-independent.
- Dashboard `PROJECT_ROOT` resolution no longer assumes the parent folder
  name; trajectory/agent-script paths are repo-relative.
- README synthesis standalone example corrected (`--work-dir ../..`).

## [1.0.0] - 2026-12-10

First complete release of the VLSI Multi-Agent System (WEFT), built following
[`docs/FORWARD_DEPLOYED_BLUEPRINT.md`](docs/FORWARD_DEPLOYED_BLUEPRINT.md).

### Added

- **10 deterministic specialist agents** + LangGraph flow orchestrator:
  Synthesis Regression, STA Closure, Constraint Intent, Physical Verification,
  ECO Revalidation, PnR Mission Control, DFT Handoff, LEC Triage,
  Power Integrity, Signoff Evidence.
- **Tool Gateway** (`tool_adapters/`): canonical parsers (timing, SDC, area,
  power, DRC/LVS, PnR, scan, LEC, IR/EM), canonical schemas (`contracts/`),
  Yosys/OpenROAD/OpenSTA adapters, Synopsys/Cadence sample-verified adapters.
- **Autonomous SandboxRunner**: allowlisted commands only, execution in
  `runs/<mission>/workspace` copies, budgets/timeouts, STOP kill-switch,
  stdout/stderr evidence capture.
- **`weft.py` CLI** (`init` / `agents` / `tools` / `run` / `stop`), `project.yaml`
  per-design configuration, FastAPI dashboard (`weft-dashboard/`).
- **Real-design proof** (`examples/real_design/`, `docs/REAL_DESIGN_PROOF.md`):
  Yosys → OpenSTA → OpenROAD flow on an open-PDK RTL design with all agents
  evaluated on genuine tool artifacts (regression correctly detected end-to-end).
- 90 automated tests: orchestration, synthesis agent, all specialist agents,
  Tool Gateway parsers, sandbox guardrails, E2E missions, real-artifact consistency.
- CI workflow (`.github/workflows/ci.yml`), `pyproject.toml`, MIT `LICENSE`.

### Notes

- Licensed-tool adapters are `sample_verified` (no live licensed validation);
  see the blueprint §5/§7 for the site-pilot validation protocol.
- Deterministic-only by design: no LLM anywhere in the analysis path.
