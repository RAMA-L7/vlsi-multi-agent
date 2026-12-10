# block_A constraints - Candidate v5.3
# CPU_CLK: CHANGED to 2.1ns period (was 2.0ns) ← root cause
create_clock -name CPU_CLK -period 2.1 -waveform {0 1.05} [get_ports cpu_clk]

# Memory interface clocks - derived from CPU_CLK
create_generated_clock -name MEM_CLK -source [get_ports cpu_clk] -divide_by 2 [get_pins pll/clk_out]

# Bus interface clock - 100MHz (unchanged)
create_clock -name BUS_CLK -period 10.0 -waveform {0 5.0} [get_ports bus_clk]

# Clock groups - CHANGED: removed async relationship
# set_clock_groups -asynchronous -group {CPU_CLK MEM_CLK} -group BUS_CLK

# Input delays - data arrives 0.5ns after clock (unchanged)
set_input_delay -clock CPU_CLK -max 0.5 [get_ports data_in*]
set_input_delay -clock CPU_CLK -min 0.1 [get_ports data_in*]

# Output delays (unchanged)
set_output_delay -clock CPU_CLK -max 0.6 [get_ports data_out*]
set_output_delay -clock CPU_CLK -min 0.15 [get_ports data_out*]

# False paths - async crossings (unchanged)
set_false_path -from [get_clocks BUS_CLK] -to [get_clocks CPU_CLK]
set_false_path -from [get_clocks CPU_CLK] -to [get_clocks BUS_CLK]

# Multicycle paths - slow memories (unchanged)
set_multicycle_path -setup 2 -from [get_clocks CPU_CLK] -to [get_clocks MEM_CLK]
set_multicycle_path -hold 1 -from [get_clocks CPU_CLK] -to [get_clocks MEM_CLK]

# Max delay - critical combinational (unchanged)
set_max_delay -from [get_ports scan_in*] -to [get_pins */D] 5.0

# Path groups for reporting
group_path -name CPU -weight 5.0 -to [get_clocks CPU_CLK]
group_path -name MEM -weight 1.0 -to [get_clocks MEM_CLK]
group_path -name BUS -weight 3.0 -to [get_clocks BUS_CLK]

# Case analysis - test mode disabled
set_case_analysis 0 [get_ports test_mode]

# Operating conditions
set_operating_conditions -max_library typical -max typical_1v0_25c
