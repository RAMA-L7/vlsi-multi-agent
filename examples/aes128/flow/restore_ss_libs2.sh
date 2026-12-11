#!/bin/bash
set -x
yes | volare rm 0fe599b2afb6708d281543108caf8310912f54af 2>&1 | tail -3
volare fetch 0fe599b2afb6708d281543108caf8310912f54af 2>&1 | tail -5
LIBDIR=$(echo /root/.volare/volare/sky130/versions/0fe599b2afb6708d281543108caf8310912f54af/sky130A/libs.ref/sky130_fd_sc_hd/lib)
ls -la "$LIBDIR"/sky130_fd_sc_hd__ss_100C_1v60.lib "$LIBDIR"/sky130_fd_sc_hd__ss_n40C_1v28.lib "$LIBDIR"/sky130_fd_sc_hd__tt_025C_1v80.lib
head -2 "$LIBDIR/sky130_fd_sc_hd__ss_100C_1v60.lib"
