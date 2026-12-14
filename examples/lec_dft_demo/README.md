# LEC-lite & DFT demo — real Yosys equivalence + OpenROAD scan insertion on the ALU

Promoting the LEC and DFT agents from fixture-validated to real-tool
demonstrated, using `examples/real_design/rtl/top.v` (ALU pipeline): LEC via
Yosys equivalence (below), DFT via OpenROAD scan insertion.

## LEC-lite — REAL (Yosys equivalence, inconclusive by design of the tool run)

Flow (`flow/run_equiv3.sh`, WSL, Yosys 0.33):
golden = RTL through `proc/opt/memory_map/techmap`;
gate = same + `abc -liberty sky130hd` + `dfflibmap`;
`equiv_make gold gate equiv` → `equiv_simple` → `equiv_induct -seq 10` →
`equiv_simple` → `equiv_status`.

**Real result:** 34 `$equiv` cells — **16 proven** (primary outputs incl.
`result[7:0]` and `acc_r[7:0]`, by induction) and **18 unproven** (internal
state bits `a_r`, `b_r`, `op_r` — this Yosys version's induction does not
close them). `flow/make_lec_report.py` converts the equiv log to
`out/lec_report.txt` in LEC-agent format (16 `Equivalent points`, 18 ×
`Point <state bit>: Abort`).

The unmodified **LEC Triage agent** on that report returns:
`completed · inconclusive · 18 findings (aborted state bits)` — it correctly
refuses to call unproven state bits “equivalent”. This is a LEC-*lite* demo
(Yosys equivalence, not a commercial LEC tool); a commercial flow would use
the same agent verdict logic on Conformal/Jasper-style reports.

Reproduce: `bash flow/run_equiv3.sh` (WSL, needs Yosys + sky130hd liberty),
then run the LEC worker on `out/lec_report.txt`.

## DFT — REAL (OpenROAD scan insertion on the ALU, completed 2026-12-14)

Earlier attempts stopped because this OpenROAD build exposes `dft::scan_replace`
only as a no-argument SWIG command with no in-tool help, and upstream lookups
initially failed. The usable API was then established from the installed
binary's own Tcl procs plus upstream `openroad/dft/src/dft.tcl` + README:

```
set_dft_config -max_length 10 -clock_mixing no_mix
scan_replace                                  # flops -> scan flops (sdfxtp_1)
... floorplan + placement ...
report_dft_plan -verbose                      # preview chains
execute_dft_plan                              # stitch chains, create ports
report_chain_metrics                          # CSV: chain_name,num_cells,...
```

Flow: `flow/run_scan_alu.sh` (WSL) on the ALU baseline mapped netlist
(`examples/real_design/runs_real/baseline/mapped.v`, 34 `dfxtp_1` flops).

**Real result:** all 34 flops replaced with `sky130_fd_sc_hd__sdfxtp_1` scan
flops and stitched into **4 chains (9 + 9 + 9 + 7 cells)** at
`-max_length 10`. New top ports: `scan_enable_0`, `scan_in_0..3`,
`scan_out_0..2` — the last chain exits via the existing output `result[6]`
(the tool reuses a functional output as final scan-out instead of adding a
port). SCANDEF in `out/scan_top.def` records all 4 chains. Artifacts:
`out/scan_top.v`, `out/scan_top.def`, `out/scan_alu.log` (plan + metrics).

The canonical scan parser now also parses OpenROAD's `report_dft_plan`
(`Scan chain 'chain_0' has 9 cells`) and `report_chain_metrics` CSV formats
(deduplicated by chain name). The unmodified **DFT Handoff agent** on
`out/scan_alu.log` returns `completed · clean_with_warnings` with one medium
finding (`coverage_missing`): chains are present and non-empty, but OpenROAD
insertion computes no ATPG fault coverage — that figure needs a downstream
ATPG tool, so the agent correctly refuses to invent it.

Reproduce: `bash flow/run_scan_alu.sh 10` (WSL), then run the DFT worker on
`out/scan_alu.log`.
