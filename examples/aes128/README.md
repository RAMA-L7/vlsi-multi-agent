# AES-128 real-project proof — secworks/aes on Yosys/OpenSTA/OpenROAD

End-to-end demonstration of the agents on a **real open-source hardware project**:
the [secworks/aes](https://github.com/secworks/aes) AES-128 core (BSD-licensed,
Secworks Sweden AB — see `src/LICENSE.secworks`), synthesized with Yosys, timed
and power-analyzed with OpenSTA, and placed/global-routed with OpenROAD on the
open sky130hd PDK. Full results: [`docs/AES128_PROOF.md`](../../docs/AES128_PROOF.md).
Interactive view: the [dashboard](../../weft-dashboard/dashboard.html) (`/api/real-project`).

## Experiment

- **Baseline:** AES as-is, 32.0 ns clock (`constraints/baseline.sdc`)
- **Candidate (ECO):** same RTL/netlist, clock tightened to 28.0 ns (`constraints/tight.sdc`)
- Agents were not told which run was which beyond artifact paths.

## Reproduce (WSL/Linux)

```bash
cd examples/aes128
bash flow/run_synth_sta_aes.sh runs_real/baseline  constraints/baseline.sdc
bash flow/run_synth_sta_aes.sh runs_real/candidate constraints/tight.sdc
bash flow/run_pnr_aes.sh runs_real/baseline/mapped.v runs_real/baseline/pnr 850
```

Tools (Volare sky130hd in WSL): Yosys 0.33 (`abc -liberty` + `dfflibmap`,
`memory_map`, `-noexpr` output), OpenSTA 2.2.0, OpenROAD (bazel build).
Yosys output is passed through `flow/sanitize_netlist.py` (scalar-expands
memory array nets and normalizes identifiers — OpenSTA's Verilog subset
parser rejects ternary assigns, escaped-array refs and `$`-names; see proof doc).

## Then, on Windows (repo root)

```bash
py examples/aes128/flow/make_manifests_aes.py   # real outputs -> synthesis manifests
py examples/aes128/flow/run_proof_aes.py        # all agents on the real artifacts
py -m pytest tests/test_real_design_proof.py tests/test_dashboard_api.py -q
```

## Headline real numbers (baseline → candidate)

| Metric | Baseline @32 ns | Candidate @28 ns (ECO) |
|---|---|---|
| WNS (OpenSTA) | **+1.63 ns** | **−2.37 ns** (25 violated of 50 reported) |
| Cells / area (Yosys) | 15162 / 178942.87 µm² | 15162 / 178942.87 µm² (same netlist) |
| Total power (OpenSTA) | 5.71 mW | 6.53 mW (+14.4%, frequency-scaled) |
| PnR placement | 28.1% utilization (DPL), design area 178943 µm² | same netlist (constraint-only ECO) |

Agent verdicts: Synthesis `regression_detected`, STA `regression_detected`,
Constraint `clean` (+ diff flags the period change), ECO `eco_plan_ready`,
Power `power_regression`, PnR `issues_found` (detailed route incomplete — see
proof doc), PV `insufficient_evidence` (no final DRC report), Signoff `not_ready`.
