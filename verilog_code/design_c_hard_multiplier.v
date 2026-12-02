`timescale 1ns/1ps

module design_c_hard_multiplier #(
    parameter W_BITS = 6,
    parameter A_BITS = 8,
    parameter K = 14
)(
    input  signed [W_BITS-1:0] w0,
    input  signed [W_BITS-1:0] w1,
    input  signed [A_BITS-1:0] act,
    output signed [K-1:0] p0,
    output signed [K-1:0] p1
);
    // Explicit bit-level sign-extension to 32-bit width
    wire signed [31:0] w0_wide  = {{ (32-W_BITS){w0[W_BITS-1]} }, w0};
    wire signed [31:0] w1_wide  = {{ (32-W_BITS){w1[W_BITS-1]} }, w1};
    wire signed [31:0] act_wide = {{ (32-A_BITS){act[A_BITS-1]} }, act};

    // Operand Packing: A = (w1 << k) + w0
    wire signed [31:0] A = (w1_wide <<< K) + w0_wide;
    
    // Shared Multiplier
    wire signed [31:0] P = A * act_wide;
    
    // Low-bit remainder recovery
    assign p0 = P[K-1:0]; 
    
    // High-bit extraction with explicit width alignment
    wire signed [31:0] p0_wide = {{ (32-K){p0[K-1]} }, p0};
    wire signed [31:0] P_minus_p0 = P - p0_wide;
    wire signed [31:0] p1_shift = P_minus_p0 >>> K;
    
    assign p1 = p1_shift[K-1:0]; 
    
endmodule
