#!/bin/bash
# Regenerate baseline_loose.timing.rpt / candidate_tight.timing.rpt with real OpenSTA.
#
# Provenance (2026-12-10): generated with OpenSTA 2.2.0
# (/root/opensta_build/OpenSTA/app/sta in WSL Ubuntu) against the sky130hd
# TT liberty from the Volare sky130 PDK:
#   sky130_fd_sc_hd__tt_025C_1v80.lib
# Design: structural.v (hand-written sky130 cell netlist, 3 flops + gates).
# Loose: 10.0ns clock  -> worst slack +8.58 (MET)
# Tight:  1.2ns clock  -> worst slack -0.22 (VIOLATED, endpoint flop_mid)
#
# Usage (WSL/Linux):  bash generate_opensta_reports.sh [output_dir]
# Requires: sta binary on PATH or STA_BIN env; sky130hd liberty via
# LIBERTY env or the Volare glob below.
set -e
cd "$(dirname "$0")"
STA_BIN="${STA_BIN:-$(command -v sta || echo /root/opensta_build/OpenSTA/app/sta)}"
LIB="${LIBERTY:-$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)}"
OUT="${1:-.}"
run_sta () {
  local sdc="$1" out="$2"
  "$STA_BIN" -exit <<EOF2
read_liberty $LIB
read_verilog structural.v
link_design top
read_sdc $sdc
report_checks -path_delay max -format full_clock_expanded -group_count 10 > $OUT/$out
report_worst_slack
EOF2
}
run_sta loose.sdc baseline_loose.timing.rpt
run_sta tight.sdc candidate_tight.timing.rpt
echo "regenerated $OUT/baseline_loose.timing.rpt and $OUT/candidate_tight.timing.rpt"
