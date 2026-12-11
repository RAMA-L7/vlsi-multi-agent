#!/bin/bash
# EXPERIMENT (not adopted into the proof flow): does fanout buffering via
# Yosys insbuf fix the extreme single-gate delays (nor4 10.8ns / a21oi 16.3ns)
# in the AES STA report? Copies mapped.v to /tmp, inserts chained buf_4
# buffers, re-times with OpenSTA TT @32ns. Compare worst slack vs +1.63 baseline.
set -e
cd "$(dirname "$0")/.."   # examples/aes128
LIB=$(echo /root/.volare/volare/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd/lib/sky130_fd_sc_hd__tt_025C_1v80.lib)
yosys -q -l /tmp/insbuf.log -p "read_verilog runs_real/baseline/mapped.v; hierarchy -top aes; insbuf -buf sky130_fd_sc_hd__buf_4 A X -chain; opt_clean; write_verilog -noattr -noexpr /tmp/mapped_buf.v"
echo "INSBUF_SYNTH_OK"
grep -c "sky130_fd_sc_hd__buf_4" /tmp/mapped_buf.v || true
bash flow/run_sta_corner.sh /tmp/mapped_buf.v constraints/baseline.sdc "$LIB" /tmp/timing_buf.rpt /tmp/worst_buf.txt 2>&1 | tail -3
