// top.v — baseline real design (v1): registered 8-bit ALU datapath.
// Inputs are registered, result passes through one pipeline register.
module top (
    input  wire        clk,
    input  wire        en,
    input  wire [7:0]  a,
    input  wire [7:0]  b,
    input  wire [1:0]  op,
    output reg  [7:0]  result
);
    reg [7:0] a_r, b_r;
    reg [1:0] op_r;
    reg [7:0] acc_r;

    // Stage 1: register inputs
    always @(posedge clk) begin
        a_r  <= a;
        b_r  <= b;
        op_r <= op;
    end

    // Combinational ALU
    reg [7:0] alu_out;
    reg       carry;
    always @* begin
        carry = 1'b0;
        case (op_r)
            2'b00: begin {carry, alu_out} = {1'b0, a_r} + {1'b0, b_r}; end
            2'b01: begin alu_out = a_r - b_r; end
            2'b10: begin alu_out = a_r & b_r; end
            default: begin alu_out = a_r ^ b_r; end
        endcase
    end

    // Stage 2: accumulate + pipeline register
    always @(posedge clk) begin
        if (en)
            acc_r <= acc_r + alu_out + {7'b0, carry};
        else
            acc_r <= alu_out;
    end

    // Stage 3: output register
    always @(posedge clk) begin
        result <= acc_r;
    end
endmodule
