#!/bin/bash
# Real Yosys synthesis + OpenSTA analysis for the secworks AES-128 core (WSL/Linux).
# Usage: bash flow/run_synth_sta_aes.sh <outdir> <design.sdc>
#   yosys: read all src/*.v -> hierarchy -top aes -> abc -liberty -> dfflibmap
#          -> stat -liberty (synth.log) -> write_verilog mapped.v
#   sta:   report_checks (full_clock_expanded) + worst slack + report_power
set -e
cd "$(dirname "$0")/.."   # examples/aes128
OUT="$1"; SDC="$2"
LIB="${LIBERTY:-$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)}"
STA_BIN="${STA_BIN:-$(command -v sta || echo /root/opensta_build/OpenSTA/app/sta)}"
mkdir -p "$OUT"
RTLS="src/aes.v src/aes_core.v src/aes_decipher_block.v src/aes_encipher_block.v src/aes_inv_sbox.v src/aes_key_mem.v src/aes_sbox.v"
# ABC delay target (ps) from the SDC clock period: without it ABC does not
# buffer high-fanout nets and STA shows absurd single-gate delays.
PERIOD_NS=$(grep -oE -- '-period[[:space:]]+[0-9.]+' "$SDC" | head -1 | awk '{print $2}')
DELAY_PS=$(awk -v p="${PERIOD_NS:-10}" 'BEGIN{printf "%d", p*1000}')
echo "ABC delay target: ${DELAY_PS}ps (period ${PERIOD_NS:-10}ns)"
yosys -q -l "$OUT/synth.log" -p "read_verilog $RTLS; hierarchy -top aes; proc; opt; memory; memory_map; opt; techmap; opt; abc -liberty $LIB -D $DELAY_PS; dfflibmap -liberty $LIB; techmap; opt; abc -liberty $LIB -D $DELAY_PS; opt_clean; stat -liberty $LIB; write_verilog -noattr -noexpr $OUT/mapped.v"
python3 flow/sanitize_netlist.py "$OUT/mapped.v"
echo "SYNTH_OK $OUT"
"$STA_BIN" -exit <<EOF2
read_liberty $LIB
read_verilog $OUT/mapped.v
link_design aes
read_sdc $SDC
report_checks -path_delay max -format full_clock_expanded -group_count 25 > $OUT/timing_full.rpt
report_worst_slack > $OUT/worst_slack.txt
report_power > $OUT/power_opensta.rpt
EOF2
echo "STA_OK $OUT"
cat "$OUT/worst_slack.txt"
grep -E "Chip area|Number of cells" "$OUT/synth.log" | tail -2
