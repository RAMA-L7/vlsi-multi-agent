#!/bin/bash
# OpenROAD PnR wrapper for AES. Usage: bash flow/run_pnr_aes.sh <mapped.v> <out_prefix> <die_um>
set -e
cd "$(dirname "$0")/.."   # examples/aes128
MAPPED="$1"; PREFIX="$2"; DIE="${3:-850}"
BASE=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd)
export LIBERTY="${LIBERTY:-$BASE/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}"
export TECHLEF="${TECHLEF:-$BASE/techlef/sky130_fd_sc_hd__nom.tlef}"
export SCLEF="${SCLEF:-$BASE/lef/sky130_fd_sc_hd.lef}"
export MAPPED="$MAPPED" OUTDEF="${PREFIX}.def" TOPNAME=aes SDC_PATH=constraints/baseline.sdc DIE_UM="$DIE"
openroad -exit -log "${PREFIX}.log" flow/run_pnr_aes.tcl
tail -25 "${PREFIX}.log"
