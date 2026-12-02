module design_c_native16_top(input logic clk, input logic valid, input logic signed [15:0] a,b, output logic valid_out, output logic signed [31:0] product);
  design_c_hard_multiplier #(.WIDTH(16)) u(.clk,.valid,.a,.b,.valid_out,.product);
endmodule
