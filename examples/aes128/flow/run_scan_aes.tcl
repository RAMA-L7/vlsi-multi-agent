# Real DFT scan insertion on secworks AES-128 (WSL/Linux, this OpenROAD build).
# Same discovered API as the ALU demo (examples/lec_dft_demo/flow/run_scan_alu.tcl):
#   set_dft_config -> scan_replace -> placement -> report_dft_plan ->
#   execute_dft_plan -> report_chain_metrics
# Env: LIBERTY, TECHLEF, SCLEF, MAPPED, SDC_PATH, OUT_V, OUT_DEF, MAX_LENGTH, DIE_UM
set mapped $env(MAPPED)
set die_um $env(DIE_UM)
set margin 25
set core_hi [expr {$die_um - $margin}]
read_liberty $env(LIBERTY)
read_lef $env(TECHLEF)
read_lef $env(SCLEF)
read_verilog $mapped
link_design aes
read_sdc $env(SDC_PATH)
puts "--- DFT CONFIG ---"
catch { report_dft_config } msg
puts "report_dft_config: $msg"
set_dft_config -max_length $env(MAX_LENGTH) -clock_mixing no_mix
catch { scan_replace } msg
puts "scan_replace: $msg"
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
puts "--- DFT PLAN (verbose) ---"
catch { report_dft_plan -verbose } msg
puts "report_dft_plan: $msg"
catch { execute_dft_plan } msg
puts "execute_dft_plan: $msg"
puts "--- CHAIN METRICS (CSV) ---"
catch { report_chain_metrics } msg
puts "report_chain_metrics: $msg"
write_verilog $env(OUT_V)
write_def $env(OUT_DEF)
puts "SCAN_OK"
