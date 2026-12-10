# Real design proof — examples/real_design

End-to-end proof that the agents work on **real EDA tool output**, not fixtures:
a real RTL design synthesized with Yosys, timed with OpenSTA, and placed/routed
with OpenROAD (all in WSL Ubuntu, sky130hd open PDK), then analyzed by the
synthesis, STA, constraint, ECO, power, PnR, physical-verification and signoff agents
(DFT/LEC have no real tool output in this flow and are excluded — see proof doc §6).
Full results: [`docs/REAL_DESIGN_PROOF.md`](../../docs/REAL_DESIGN_PROOF.md).

## Design & experiment

- `rtl/top.v` — baseline: registered 8-bit ALU datapath (3 pipeline stages)
- `rtl/top_v2.v` — candidate: same interface + an 8×8 multiply term folded into
  the accumulate stage (a realistic late ECO-style change)
- `constraints/design.sdc` — 5.0 ns clock, I/O delays (identical for both runs)
- `constraints/tight.sdc` — 4.0 ns variant used only for the Constraint diff demo

## Reproduce (WSL/Linux)

```bash
cd examples/real_design
bash flow/run_synth_sta.sh rtl/top.v     runs_real/baseline  constraints/design.sdc
bash flow/run_synth_sta.sh rtl/top_v2.v  runs_real/candidate constraints/design.sdc
bash flow/run_pnr.sh runs_real/baseline/mapped.v  runs_real/baseline/pnr
bash flow/run_pnr.sh runs_real/candidate/mapped.v runs_real/candidate/pnr
```

Tools resolved by the scripts (Volare sky130 in WSL):
yosys 0.33 · OpenSTA 2.2.0 · OpenROAD (bazel build) ·
`sky130_fd_sc_hd__tt_025C_1v80.lib`, `sky130_fd_sc_hd__nom.tlef`, `sky130_fd_sc_hd.lef`.
Synthesis recipe: `abc -liberty` + `dfflibmap -liberty` (real sequential mapping).
PnR recipe: floorplan (160×160 µm die, `unithd` site) → tracks (sky130 pitches,
incl. `li1`) → pin placement → global placement → detailed placement →
global route → detailed route → DEF + post-route `report_checks`.

## Then, on Windows (repo root)

```bash
py examples/real_design/flow/make_manifests.py   # real outputs -> synthesis manifests
py examples/real_design/flow/run_proof.py        # all agents on the real artifacts
py -m pytest tests/test_real_design_proof.py -q  # consistency gate (metrics/verdicts/artifacts)
```

## Headline real numbers (baseline → candidate)

| Metric | Baseline (v1) | Candidate (v2) |
|---|---|---|
| WNS @5.0 ns (OpenSTA) | **+0.35 ns** | **−1.67 ns** (5 violated of 25 reported) |
| Cells (Yosys `stat -liberty`) | 174 | 425 |
| Chip area | 1599.03 µm² | 3687.29 µm² |
| Total power (OpenSTA `report_power`) | 0.278 mW | 0.714 mW |
| PnR utilization / wirelength | 9.6% / 3645 µm | 22.2% / 8254 µm |
| PnR final DRC violations | 0 | 0 |

Agent verdicts on these artifacts: Synthesis `regression_detected`, STA
`regression_detected`, Constraint `clean` (+ diff catches 5.0→4.0 ns period
change), ECO `eco_plan_ready` (5-task rerun plan), Power `power_regression`,
PnR `regression_detected`, PV `pv_clean`, Signoff `not_ready` — see proof doc.
