create_clock -name clk -period 4.0 -waveform {0 2.0} [get_ports clk]
set_input_delay -clock clk -max 0.5 [get_ports {en a b op}]
set_output_delay -clock clk -max 0.5 [get_ports result]
