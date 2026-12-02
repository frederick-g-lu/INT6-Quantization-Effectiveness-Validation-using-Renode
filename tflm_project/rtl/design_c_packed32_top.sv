module design_c_packed32_top(input logic clk, input logic valid, input logic signed [31:0] a,b, output logic valid_out, output logic signed [63:0] product);
  design_c_hard_multiplier #(.WIDTH(32)) u(.clk,.valid,.a,.b,.valid_out,.product);
endmodule
