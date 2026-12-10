# Real OpenROAD PnR for secworks AES-128 (WSL/Linux), parameterized by env:
# LIBERTY, TECHLEF, SCLEF, MAPPED, OUTDEF, TOPNAME, SDC_PATH, DIE_UM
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
# sky130 tracks (pitches from techLEF: li1 .46/.34 met1 .34 met2 .46 met3 .68 met4 .92 met5 3.4)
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
# Dangling POWER/ground tie nets (one_/zero_) created by the reader abort
# TritonRoute (DRT-0305); they have no connections — delete them first.
foreach nm {one_ zero_ core/one_ core/zero_ core/enc_block/one_ core/enc_block/zero_ core/keymem/one_ core/keymem/zero_ core/dec_block/one_ core/dec_block/zero_} {
  catch {delete_net $nm} msg
  puts "delete_net $nm: $msg"
}
catch { detailed_route -output_drc [file root $outdef].drc.rpt } msg
puts "detailed_route: $msg"
catch { report_checks -path_delay max -format summary } msg
puts "report_checks: $msg"
write_def $outdef
puts "PNR_OK"
