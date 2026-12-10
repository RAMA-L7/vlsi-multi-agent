# Real OpenROAD PnR attempt for examples/real_design (WSL/Linux).
# Usage via run_pnr.sh: openroad -exit flow/run_pnr.tcl <mapped.v> <out.log> <out.def>
# Env: LIBERTY, TECHLEF, SCLEF must be set (see run_pnr.sh wrapper).
# openroad takes a single cmd_file positional; pass paths via env (see run_pnr.sh)
set mapped $env(MAPPED)
set outlog $env(OUTLOG)
set outdef $env(OUTDEF)
# logging handled by `openroad -log $OUTLOG` in run_pnr.sh
read_liberty $env(LIBERTY)
read_lef $env(TECHLEF)
read_lef $env(SCLEF)
read_verilog $mapped
link_design top
read_sdc constraints/design.sdc
initialize_floorplan -die_area {0 0 160 160} -core_area {15 15 145 145} -site unithd
# sky130 pitches from techLEF (met1 .34 met2 .46 met3 .68 met4 .92 met5 3.4), offset = pitch/2
make_tracks met1 -x_offset 0.17 -x_pitch 0.34 -y_offset 0.17 -y_pitch 0.34
make_tracks met2 -x_offset 0.23 -x_pitch 0.46 -y_offset 0.23 -y_pitch 0.46
make_tracks met3 -x_offset 0.34 -x_pitch 0.68 -y_offset 0.34 -y_pitch 0.68
make_tracks met4 -x_offset 0.46 -x_pitch 0.92 -y_offset 0.46 -y_pitch 0.92
make_tracks met5 -x_offset 1.70 -x_pitch 3.40 -y_offset 1.70 -y_pitch 3.40
make_tracks li1 -x_offset 0.23 -x_pitch 0.46 -y_offset 0.17 -y_pitch 0.34
place_pins -hor_layers met1 -ver_layers met2
global_placement
detailed_placement
catch { report_design_area } msg
puts "report_design_area: $msg"
estimate_parasitics -placement
catch { global_route -congestion_iterations 5 } msg
puts "global_route result: $msg"
puts "--- PnR METRICS ---"
catch { report_wirelength } msg
puts "report_wirelength: $msg"
catch { detailed_route -output_drc [file root $outdef].drc.rpt } msg
puts "detailed_route: $msg"
catch { report_wirelength } msg
puts "report_wirelength(final): $msg"
catch { report_checks -path_delay max -format summary } msg
puts "report_checks: $msg"
write_def $outdef
puts "PNR_OK"
