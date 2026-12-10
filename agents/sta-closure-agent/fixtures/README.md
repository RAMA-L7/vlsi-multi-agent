# STA fixtures — provenance

`baseline_loose.timing.rpt` and `candidate_tight.timing.rpt` are **genuine
OpenSTA 2.2.0 output** (not hand-written), generated 2026-12-10 in WSL Ubuntu
against the sky130hd TT liberty (`sky130_fd_sc_hd__tt_025C_1v80.lib`, Volare
sky130 PDK) from the hand-written structural netlist `structural.v`:

- `loose.sdc` (10.0 ns clock) → worst slack **+8.58** (MET)
- `tight.sdc` (1.2 ns clock) → worst slack **−0.22** (VIOLATED, endpoint `flop_mid`)

Regenerate byte-for-byte with:

```bash
bash generate_opensta_reports.sh   # needs `sta` + sky130hd liberty (see script header)
```

The STA agent's parser handles both the OpenSTA slack layout used here
(value *before* `slack (VIOLATED)`) and the DC/Genus layout (value *after*).
`task_sta.json` wires baseline→candidate for the regression demo.
