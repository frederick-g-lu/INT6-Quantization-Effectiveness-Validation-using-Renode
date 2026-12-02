module design_a_fused_mac_lane #(parameter int LANES=4)(input logic [LANES*6-1:0] weights, input logic signed [7:0] activation, input logic signed [31:0] accumulator, output logic signed [31:0] result);
  integer i; logic signed [31:0] sum; logic signed [7:0] weight;
  always_comb begin sum=accumulator; for(i=0;i<LANES;i=i+1) begin weight={{2{weights[i*6+5]}},weights[i*6+:6]}; sum=sum+weight*activation; end result=sum; end
endmodule
