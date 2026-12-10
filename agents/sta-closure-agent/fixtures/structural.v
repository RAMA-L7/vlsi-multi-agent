module top(input wire clk, input wire d0, input wire d1, input wire en, output wire q0, output wire q1);
  wire n1, n2, n3, n4, n5, n6, n7;
  sky130_fd_sc_hd__dfxtp_2 flop_d (.CLK(clk), .D(d0), .Q(n1));
  sky130_fd_sc_hd__and2_1 gate_a (.A(n1), .B(en), .X(n2));
  sky130_fd_sc_hd__xor2_1 gate_x (.A(n2), .B(d1), .X(n3));
  sky130_fd_sc_hd__dfxtp_2 flop_mid (.CLK(clk), .D(n3), .Q(n4));
  sky130_fd_sc_hd__or2_1 gate_o (.A(n4), .B(n1), .X(n5));
  sky130_fd_sc_hd__and2_1 gate_b (.A(n5), .B(en), .X(n6));
  sky130_fd_sc_hd__dfxtp_2 flop_q0 (.CLK(clk), .D(n6), .Q(q0));
  sky130_fd_sc_hd__xor2_1 gate_y (.A(n4), .B(d1), .X(n7));
  sky130_fd_sc_hd__dfxtp_2 flop_q1 (.CLK(clk), .D(n7), .Q(q1));
endmodule
