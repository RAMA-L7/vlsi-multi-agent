# block_A constraints — clean example
create_clock -name CPU_CLK -period 2.0 -waveform {0 1.0} [get_ports cpu_clk]
create_generated_clock -name MEM_CLK -source [get_ports cpu_clk] -divide_by 2 [get_pins pll/clk_out]
create_clock -name BUS_CLK -period 10.0 -waveform {0 5.0} [get_ports bus_clk]
set_clock_groups -asynchronous -group {CPU_CLK MEM_CLK} -group {BUS_CLK}
set_clock_uncertainty -setup 0.1 [get_clocks CPU_CLK]
set_input_delay -clock CPU_CLK -max 0.5 [get_ports data_in]
set_output_delay -clock CPU_CLK -max 0.5 [get_ports data_out]
set_false_path -from [get_clocks CPU_CLK] -to [get_clocks BUS_CLK]
