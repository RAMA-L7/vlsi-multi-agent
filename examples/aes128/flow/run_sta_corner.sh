#!/bin/bash
# Multi-corner spot check: time the SAME mapped netlist under a slow (SS)
# liberty corner with OpenSTA. STA stdout is captured at shell level
# (OpenSTA Tcl ">" redirects proved unreliable in this environment).
# Usage: bash flow/run_sta_corner.sh <mapped.v> <sdc> <exact_liberty_path> <out_rpt> <out_worst>
# NOTE: pass ONE exact liberty file (no glob) — a glob expanded by the caller
# shifts positional args and previously overwrote PDK files. Never do that.
set -e
MAPPED="$1"; SDC="$2"; LIB="$3"; OUT="$4"; WORST="$5"
STA_BIN=/root/opensta_build/OpenSTA/app/sta
"$STA_BIN" -exit > "$OUT" 2>/tmp/sta_corner_err.log <<EOF2
read_liberty $LIB
read_verilog $MAPPED
link_design aes
read_sdc $SDC
report_checks -path_delay max -format full_clock_expanded -group_count 25
EOF2
"$STA_BIN" -exit > "$WORST" 2>>/tmp/sta_corner_err.log <<EOF2
read_liberty $LIB
read_verilog $MAPPED
link_design aes
read_sdc $SDC
report_worst_slack
EOF2
echo "CORNER_STA_OK $LIB"
grep "worst slack" "$WORST" || true
ls -la "$OUT" "$WORST"
