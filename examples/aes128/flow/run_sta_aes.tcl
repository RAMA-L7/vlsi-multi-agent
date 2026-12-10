# OpenSTA via OpenROAD binary (its Verilog reader handles Yosys output
# including memory-register arrays that standalone OpenSTA rejects).
# Env: LIBERTY, MAPPED, SDC, TIMING_OUT, POWER_OUT, WORST_OUT
read_liberty $env(LIBERTY)
read_verilog $env(MAPPED)
link_design aes
read_sdc $env(SDC)
report_checks -path_delay max -format full_clock_expanded -group_count 25 > $env(TIMING_OUT)
report_worst_slack > $env(WORST_OUT)
report_power > $env(POWER_OUT)
puts "STA_OK"
