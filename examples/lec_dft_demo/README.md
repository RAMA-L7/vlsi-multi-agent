# LEC-lite & DFT demo — real Yosys equivalence on the ALU design

Honest attempt to promote the LEC and DFT agents from fixture-validated to
real-tool demonstrated, using `examples/real_design/rtl/top.v` (ALU pipeline).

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

## DFT — attempted, not available in this build (honest status)

Probed for scan insertion: Yosys 0.33 has no `scan_replace`/`dff2dffs` commands.
OpenROAD (this bazel build) does expose `dft::scan_replace` and
`report_chain_metrics`, but with no usable in-tool help/usage in this build —
attempting it blind would be guessing. The DFT Handoff agent therefore
remains **fixture-validated** (scan-chain/coverage parsers + verdict logic
tested on canonical-format reports) until a documented scan flow is available.
No fake scan report was generated for this demo.
