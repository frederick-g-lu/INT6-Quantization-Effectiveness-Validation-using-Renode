`timescale 1ns/1ps

module design_a_top (
    input clk,
    input rst,
    input [9:0] layer_rom_addr,
    input signed [7:0] act_in,
    output reg signed [31:0] mac_accumulator
);
    reg [11:0] weight_mem [0:1023];
    
    initial begin
        $readmemh("weights.hex", weight_mem);
    end

    wire [11:0] packed_word = weight_mem[layer_rom_addr];
    wire signed [5:0] w0 = packed_word[5:0];
    wire signed [5:0] w1 = packed_word[11:6];
    
    wire signed [13:0] p0, p1;
    
    design_c_hard_multiplier core_mult (
        .w0(w0), .w1(w1), .act(act_in),
        .p0(p0), .p1(p1)
    );

    // Explicitly sign-extend 14-bit products to 32 bits
    wire signed [31:0] p0_32 = {{18{p0[13]}}, p0};
    wire signed [31:0] p1_32 = {{18{p1[13]}}, p1};

    always @(posedge clk) begin
        if (rst) begin
            mac_accumulator <= 0;
        end else begin
            mac_accumulator <= mac_accumulator + p0_32 + p1_32;
        end
    end
endmodule
