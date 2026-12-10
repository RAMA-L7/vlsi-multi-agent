#!/bin/bash
# STA via OpenROAD binary (see run_sta_aes.tcl). Usage: bash flow/run_sta_aes.sh <outdir> <design.sdc>
set -e
cd "$(dirname "$0")/.."   # examples/aes128
OUT="$1"; SDC="$2"
export LIBERTY="${LIBERTY:-$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)}"
export MAPPED="$OUT/mapped.v" SDC="$SDC"
export TIMING_OUT="$OUT/timing_full.rpt" WORST_OUT="$OUT/worst_slack.txt" POWER_OUT="$OUT/power_opensta.rpt"
openroad -exit -log "$OUT/sta_openroad.log" flow/run_sta_aes.tcl
echo "STA_OK $OUT"
cat "$OUT/worst_slack.txt"
