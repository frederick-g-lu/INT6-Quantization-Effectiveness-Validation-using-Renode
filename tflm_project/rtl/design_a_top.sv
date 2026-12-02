module design_a_top #(parameter bit INT6_MODE=1)(input logic [31:0] packed_or_int8, input logic signed [7:0] activation, input logic signed [31:0] accumulator, output logic signed [31:0] result);
  generate if(INT6_MODE) begin: g6 design_a_fused_mac_lane #(.LANES(4)) lane(.weights(packed_or_int8[23:0]), .activation, .accumulator, .result); end
  else begin: g8 logic signed [7:0] a,b,c,d; always_comb begin a=packed_or_int8[7:0];b=packed_or_int8[15:8];c=packed_or_int8[23:16];d=packed_or_int8[31:24]; result=accumulator+a*activation+b*activation+c*activation+d*activation; end end endgenerate
endmodule
