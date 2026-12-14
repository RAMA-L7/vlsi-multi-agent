#!/bin/bash
# Real scan insertion on AES baseline mapped netlist.
# Usage: bash flow/run_scan_aes.sh [max_length] [die_um]
set -e
cd "$(dirname "$0")/.."   # examples/aes128
BASE=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd)
export LIBERTY="${LIBERTY:-$BASE/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}"
export TECHLEF="${TECHLEF:-$BASE/techlef/sky130_fd_sc_hd__nom.tlef}"
export SCLEF="${SCLEF:-$BASE/lef/sky130_fd_sc_hd.lef}"
export MAPPED=runs_real/baseline/mapped.v
export SDC_PATH=constraints/baseline.sdc
export MAX_LENGTH="${1:-500}"
export DIE_UM="${2:-1400}"
export OUT_V=runs_real/baseline/scan_aes.v OUT_DEF=runs_real/baseline/scan_aes.def
openroad -exit -no_splash -log runs_real/baseline/scan_aes.log flow/run_scan_aes.tcl
tail -30 runs_real/baseline/scan_aes.log
