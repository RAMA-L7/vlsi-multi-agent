create_clock -name clk -period 28.0 -waveform {0 14.0} [get_ports clk]
set_input_delay -clock clk -max 1.0 [get_ports {reset_n cs we address write_data}]
set_output_delay -clock clk -max 1.0 [get_ports read_data]
