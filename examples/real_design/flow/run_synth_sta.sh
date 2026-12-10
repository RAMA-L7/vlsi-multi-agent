#!/bin/bash
# Real synthesis + STA flow for examples/real_design (WSL/Linux).
# Usage: bash run_synth_sta.sh <rtl.v> <outdir> <design.sdc>
#   yosys: read -> proc/opt/memory/techmap -> abc -liberty -> dfflibmap -liberty
#          -> stat -liberty (area/cells in synth.log) -> write_verilog mapped.v
#   sta:   read_liberty/read_verilog/link_design/read_sdc
#          -> report_checks (full_clock_expanded) + report_power + worst slack
set -e
RTL="$1"; OUT="$2"; SDC="$3"
LIB="${LIBERTY:-$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)}"
STA_BIN="${STA_BIN:-$(command -v sta || echo /root/opensta_build/OpenSTA/app/sta)}"
mkdir -p "$OUT"
yosys -q -l "$OUT/synth.log" -p "read_verilog $RTL; hierarchy -top top; proc; opt; memory; opt; techmap; opt; abc -liberty $LIB; dfflibmap -liberty $LIB; opt_clean; stat -liberty $LIB; write_verilog -noattr $OUT/mapped.v"
echo "SYNTH_OK $OUT"
"$STA_BIN" -exit <<EOF2
read_liberty $LIB
read_verilog $OUT/mapped.v
link_design top
read_sdc $SDC
report_checks -path_delay max -format full_clock_expanded -group_count 25 > $OUT/timing_full.rpt
report_worst_slack > $OUT/worst_slack.txt
report_power > $OUT/power_opensta.rpt
EOF2
echo "STA_OK $OUT"
grep -E "worst slack|slack \(VIOLATED\)" "$OUT/worst_slack.txt" "$OUT/timing_full.rpt" | head -8 || true
