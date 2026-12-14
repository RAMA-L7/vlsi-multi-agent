#!/bin/bash
# AES PnR v3 wrapper. Usage: bash flow/run_pnr_aes3.sh [die_um]
# Long-running (detailed route): run in background / nohup, monitor pnr_v3.log.
set -e
cd "$(dirname "$0")/.."   # examples/aes128
DIE="${1:-1400}"
BASE=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd)
export LIBERTY="${LIBERTY:-$BASE/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}"
export TECHLEF="${TECHLEF:-$BASE/techlef/sky130_fd_sc_hd__nom.tlef}"
export SCLEF="${SCLEF:-$BASE/lef/sky130_fd_sc_hd.lef}"
export MAPPED=runs_real/baseline/mapped.v OUTDEF=runs_real/baseline/pnr_v3.def TOPNAME=aes SDC_PATH=constraints/baseline.sdc DIE_UM="$DIE"
openroad -exit -log runs_real/baseline/pnr_v3.log flow/run_pnr_aes3.tcl
tail -25 runs_real/baseline/pnr_v3.log
