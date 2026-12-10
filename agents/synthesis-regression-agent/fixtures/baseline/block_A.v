// block_A.v — Baseline v5.2
// CPU pipeline block with timing regression in v5.3

module block_A (
    input wire cpu_clk,
    input wire bus_clk,
    input wire rst_n,
    input wire [31:0] data_in,
    output reg [31:0] data_out,
    input wire scan_in,
    output wire scan_out,
    input wire test_mode,
    output wire data_valid
);

    // Internal registers
    reg [31:0] pipeline_reg;
    reg [31:0] alu_out_reg;
    reg [1:0] state_reg;
    reg [31:0] reg_bank [0:7];

    // Latch inferred for data_valid (known issue from baseline)
    always @(*) begin
        if (state_reg == 2'b10)
            data_valid = 1'b1;
        else
            data_valid = 1'b0;
    end

    // Pipeline stage 1
    always @(posedge cpu_clk or negedge rst_n) begin
        if (!rst_n)
            pipeline_reg <= 32'd0;
        else
            pipeline_reg <= data_in + reg_bank[state_reg];
    end

    // ALU execution
    always @(posedge cpu_clk or negedge rst_n) begin
        if (!rst_n)
            alu_out_reg <= 32'd0;
        else begin
            case (state_reg)
                2'b00: alu_out_reg <= pipeline_reg & 32'hFFFF_0000;
                2'b01: alu_out_reg <= pipeline_reg | 32'h0000_FFFF;
                2'b10: alu_out_reg <= pipeline_reg ^ 32'hFFFF_FFFF;
                default: alu_out_reg <= pipeline_reg;
            endcase
        end
    end

    // Output register
    always @(posedge cpu_clk or negedge rst_n) begin
        if (!rst_n)
            data_out <= 32'd0;
        else
            data_out <= alu_out_reg;
    end

    // State machine
    always @(posedge cpu_clk or negedge rst_n) begin
        if (!rst_n)
            state_reg <= 2'd0;
        else if (data_in[31])
            state_reg <= state_reg + 1'b1;
    end

    // Register bank writes
    always @(posedge cpu_clk) begin
        reg_bank[state_reg] <= pipeline_reg;
    end

    assign scan_out = scan_in;

endmodule
