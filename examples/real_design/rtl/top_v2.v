// top_v2.v — candidate real design (v2): same interface, but the
// accumulate stage now also folds in a low-byte multiply term, lengthening
// the reg->logic->reg path (a realistic late ECO-style change).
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

    always @(posedge clk) begin
        a_r  <= a;
        b_r  <= b;
        op_r <= op;
    end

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

    // NEW in v2: full 8x8 multiply term folded into the accumulate stage
    wire [15:0] mul_full = a_r * b_r;
    wire [7:0] mix = alu_out ^ mul_full[7:0] ^ mul_full[15:8];

    always @(posedge clk) begin
        if (en)
            acc_r <= acc_r + mix + {7'b0, carry};
        else
            acc_r <= mix;
    end

    always @(posedge clk) begin
        result <= acc_r;
    end
endmodule
