create_clock -name clk -period 10.0 -waveform {0 5.0} [get_ports clk]
set_input_delay -clock clk 1.0 [get_ports {d0 d1 en}]
set_output_delay -clock clk 1.0 [get_ports {q0 q1}]
