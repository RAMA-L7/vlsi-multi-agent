# Contributing

Thanks for your interest in the VLSI Multi-Agent System (WEFT). This project is a
**deterministic** multi-agent system: agents plan/execute, EDA tools calculate,
humans decide. Contributions that fabricate numbers, guess slack, or silently
upgrade a verdict are out of scope — contributions that add parsers, agents,
checks, fixtures, or tests are very welcome.

## Setup

```bash
git clone https://github.com/RAMA-L7/vlsi-multi-agent.git
cd vlsi-multi-agent
pip install -r requirements.txt
python -m pytest -q        # 100 tests must pass before you start
```

Python 3.10+. On Windows the launcher is `py` instead of `python`.

Optional, for real-tool work (Linux or WSL2): Yosys, OpenSTA, OpenROAD and an
open PDK (sky130hd/Nangate45). Adapters probe automatically — see
`py weft.py tools`.

## Ground rules

1. **Deterministic or it doesn't merge.** Every finding must be computed from an
   artifact by a parser/calculator. If evidence is missing or unparseable, the
   agent must **abstain** (`insufficient_evidence`), never guess.
2. **Canonical evidence only.** Agents consume `tool_adapters/canonical.py`
   structures (schemas in `contracts/`), never raw tool text. New tools get a new
   adapter + parser tests; agents stay untouched.
3. **Follow the autonomy envelope** (blueprint §6): read/analyze freely; execute
   tools only in sandbox copies via the `project.yaml` allowlist; never modify
   original/golden files; never declare signoff.
4. **Tests with every change.** New agent/logic needs unit tests plus, where
   applicable, seeded-defect fixtures with known ground truth (clean-run negative
   cases included). `python -m pytest -q` must be green — no exceptions.
5. **Honest maturity labels.** Open-source tools you actually ran may be
   `site_verified`; anything else is `sample_verified`. Do not claim validation
   you did not perform.

## Adding a new specialist agent

1. Copy the shape of an existing agent (e.g. `agents/sta-closure-agent/`):
   `adapters/agent.py` subclassing `DeterministicAgent` from
   `agents/_common/engine.py`, `agent.yaml`, `instructions/role.md`, `fixtures/`.
2. Emit the shared result contract via `build_result` / `abstain_result` /
   `make_finding` (`tool_adapters/canonical.py`) — stable finding IDs, evidence,
   confidence, actions.
3. Add a thin worker in `orchestration/workers/` via
   `agent_runner.load_agent_result`, and register it in
   `ensure_default_workers()` (`orchestration/worker_registry.py`).
4. Add tests in `tests/test_agents.py` (clean + failing + abstention paths).
5. See [`docs/AGENT_BUILDING_GUIDE.md`](docs/AGENT_BUILDING_GUIDE.md) for the full reference.

## Adding a tool adapter

1. Implement `probe()` and `parse()` on the `ToolAdapter` contract
   (`tool_adapters/base.py`); put format logic in `canonical.py` parsers.
2. Add contract tests: sample native reports → canonical structures
   (the committed `examples/real_design/runs_real/` artifacts are the reference).
3. Label maturity accurately and record tool name + version in provenance;
   version mismatch between baseline/candidate must abstain, not diff.

## Pull requests

- One logical change per PR; describe what changed and how you verified it
  (test output, real-tool runs, before/after metrics).
- Keep `python -m pytest -q` green; update `CHANGELOG.md` under *Unreleased*.
- Update docs (`README.md`, blueprint/proof docs) when behavior or scope changes.

## Reporting bugs

Open an issue with: goal/task JSON, agent + version, tool versions, the exact
artifact files (or a minimal reproduction), expected vs actual verdict, and
`python -m pytest -q` output.
