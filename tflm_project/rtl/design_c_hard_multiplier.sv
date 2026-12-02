// Simulation model only: registered signed multiplier, one-cycle assumed latency.
module design_c_hard_multiplier #(parameter int WIDTH=16)(input logic clk, input logic valid, input logic signed [WIDTH-1:0] a,b, output logic valid_out, output logic signed [2*WIDTH-1:0] product);
  always_ff @(posedge clk) begin valid_out<=valid; if(valid) product<=a*b; end
endmodule
