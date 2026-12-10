# block_A constraints — seeded defects for demo/test
create_clock -name CPU_CLK -waveform {0 1.0} [get_ports cpu_clk]
create_clock -name BUS_CLK -period 10.0 [get_ports bus_clk]
set_clock_groups -asynchronous -group {CPU_CLK} -group {UART_CLK}
