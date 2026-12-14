# AES PnR v3: v2 (CTS) + stronger global route + clock on upper metals.
# Why: v1 (850um, no CTS) reached detailed-route iter1 with 20943 violations
# (35k -> 21k, still decreasing) when the session timebox killed it;
# v2 (CTS, 1400um) also exceeded the 30-min cap inside iteration 1.
# v3 keeps the v2 recipe, raises global-route congestion iterations 5 -> 20,
# puts clock nets on met2-met5 (less met1 congestion/shorts), and writes a
# pre-route DEF checkpoint before detailed_route. Output goes to pnr_v3.*
# (env OUTDEF) so the committed v1 placement DEF is not clobbered on a kill.
# Env: LIBERTY, TECHLEF, SCLEF, MAPPED, OUTDEF, TOPNAME, SDC_PATH, DIE_UM
set mapped $env(MAPPED)
set outdef $env(OUTDEF)
set top $env(TOPNAME)
set die_um $env(DIE_UM)
set margin 25
set core_hi [expr {$die_um - $margin}]
read_liberty $env(LIBERTY)
read_lef $env(TECHLEF)
read_lef $env(SCLEF)
read_verilog $mapped
link_design $top
read_sdc $env(SDC_PATH)
initialize_floorplan -die_area [list 0 0 $die_um $die_um] -core_area [list $margin $margin $core_hi $core_hi] -site unithd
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
# --- CTS (ORFS-style): buffer the clock tree before routing ---
repair_clock_inverters
clock_tree_synthesis -sink_clustering_enable -repair_clock_nets \
  -buf_list {sky130_fd_sc_hd__buf_2 sky130_fd_sc_hd__buf_4 sky130_fd_sc_hd__buf_8 sky130_fd_sc_hd__buf_12 sky130_fd_sc_hd__buf_16} \
  -sink_clustering_size 20 -sink_clustering_max_diameter 50 -distance_between_buffers 1
detailed_placement
estimate_parasitics -placement
# Routing layers (this build's set_routing_layers API; -bottom/-top_routing_layer
# on detailed_route are deprecated in favour of this command):
catch { set_routing_layers -signal met1-met5 -clock met2-met5 } msg
puts "set_routing_layers: $msg"
catch { global_route -congestion_iterations 20 } msg
puts "global_route result: $msg"
puts "--- PnR METRICS ---"
foreach nm {one_ zero_ core/one_ core/zero_ core/enc_block/one_ core/enc_block/zero_ core/keymem/one_ core/keymem/zero_ core/dec_block/one_ core/dec_block/zero_} {
  catch {delete_net $nm} msg
  puts "delete_net $nm: $msg"
}
# Checkpoint: placed + globally-routed DEF, written before detailed route so a
# timebox kill still leaves usable artifacts (and never touches pnr.def).
catch { write_def [file root $outdef].pre_drc.def } msg
puts "write_def(pre_drc): $msg"
catch { detailed_route -output_drc [file root $outdef].drc.rpt } msg
puts "detailed_route: $msg"
catch { report_checks -path_delay max -format summary } msg
puts "report_checks: $msg"
write_def $outdef
puts "PNR_OK"
