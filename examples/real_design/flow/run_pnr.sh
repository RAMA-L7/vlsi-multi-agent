#!/bin/bash
# Wrapper: resolve sky130 LEF/liberty paths (Volare PDK in WSL), run OpenROAD PnR.
# Usage: bash flow/run_pnr.sh <mapped.v> <out_prefix>   (out_prefix e.g. runs_real/baseline/pnr)
set -e
cd "$(dirname "$0")/.."   # examples/real_design
MAPPED="$1"; PREFIX="$2"
BASE=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd)
export LIBERTY="${LIBERTY:-$BASE/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}"
export TECHLEF="${TECHLEF:-$BASE/techlef/sky130_fd_sc_hd__nom.tlef}"
export SCLEF="${SCLEF:-$BASE/lef/sky130_fd_sc_hd.lef}"
echo "LIBERTY=$LIBERTY"; echo "TECHLEF=$TECHLEF"; echo "SCLEF=$SCLEF"
export MAPPED="$MAPPED" OUTLOG="${PREFIX}.log" OUTDEF="${PREFIX}.def"
openroad -exit -log "${PREFIX}.log" flow/run_pnr.tcl
tail -40 "${PREFIX}.log"
