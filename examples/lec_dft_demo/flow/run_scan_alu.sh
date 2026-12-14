#!/bin/bash
# Real scan insertion on ALU baseline mapped netlist. Usage: bash flow/run_scan_alu.sh [max_length]
set -e
cd "$(dirname "$0")/.."   # examples/lec_dft_demo
BASE=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd)
export LIBERTY="${LIBERTY:-$BASE/lib/sky130_fd_sc_hd__tt_025C_1v80.lib}"
export TECHLEF="${TECHLEF:-$BASE/techlef/sky130_fd_sc_hd__nom.tlef}"
export SCLEF="${SCLEF:-$BASE/lef/sky130_fd_sc_hd.lef}"
export MAPPED=../real_design/runs_real/baseline/mapped.v
export SDC_PATH=../real_design/constraints/design.sdc
export MAX_LENGTH="${1:-10}"
export OUT_V=out/scan_top.v OUT_DEF=out/scan_top.def
openroad -exit -no_splash -log out/scan_alu.log flow/run_scan_alu.tcl
tail -30 out/scan_alu.log
