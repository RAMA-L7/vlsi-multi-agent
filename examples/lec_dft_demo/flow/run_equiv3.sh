#!/bin/bash
# LEC-lite v3: gold RTLIL vs mapped gate RTLIL, equiv_make + equiv_simple.
set -e
cd "$(dirname "$0")/.."   # examples/lec_dft_demo
mkdir -p out
LIB=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
RTLS="../real_design/rtl/top.v"
PREP="read_verilog $RTLS; hierarchy -top top; proc; opt; memory; memory_map; opt; techmap; opt"
yosys -q -l out/gold.log -p "$PREP; write_rtlil out/gold.il"
yosys -q -l out/gate.log -p "$PREP; abc -liberty $LIB; dfflibmap -liberty $LIB; write_rtlil out/gate.il"
echo "PREP_DONE"
yosys -l out/equiv3.log -p "read_rtlil out/gold.il; rename top gold; read_rtlil out/gate.il; rename top gate; equiv_make gold gate equiv; equiv_simple; equiv_induct -seq 10; equiv_simple; equiv_status"
echo "EQUIV3_DONE"
python3 flow/make_lec_report.py out/equiv3.log out/lec_report.txt
grep -i -A6 "equiv_status\|proved" out/equiv3.log | tail -25 || true
