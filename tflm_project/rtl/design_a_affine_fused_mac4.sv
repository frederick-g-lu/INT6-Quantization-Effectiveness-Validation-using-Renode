module design_a_affine_fused_mac4(
  input logic [23:0] packed_weight_codes,
  input logic [5:0] weight_zero_point,
  input logic [31:0] packed_activation_codes,
  input logic [7:0] activation_zero_point,
  input logic signed [31:0] accumulator,
  output logic signed [31:0] result
);
  logic signed [6:0] weight0;
  logic signed [6:0] weight1;
  logic signed [6:0] weight2;
  logic signed [6:0] weight3;
  logic signed [8:0] activation0;
  logic signed [8:0] activation1;
  logic signed [8:0] activation2;
  logic signed [8:0] activation3;
  logic signed [15:0] product0;
  logic signed [15:0] product1;
  logic signed [15:0] product2;
  logic signed [15:0] product3;

  function automatic logic signed [15:0] multiply_centered(
    input logic signed [6:0] weight,
    input logic signed [8:0] activation
  );
    logic signed [15:0] weight_extended;
    logic signed [15:0] activation_extended;
    begin
      weight_extended = {{9{weight[6]}}, weight};
      activation_extended = {{7{activation[8]}}, activation};
      multiply_centered = weight_extended * activation_extended;
    end
  endfunction

  always_comb begin
    weight0 = $signed({1'b0, packed_weight_codes[5:0]}) - $signed({1'b0, weight_zero_point});
    weight1 = $signed({1'b0, packed_weight_codes[11:6]}) - $signed({1'b0, weight_zero_point});
    weight2 = $signed({1'b0, packed_weight_codes[17:12]}) - $signed({1'b0, weight_zero_point});
    weight3 = $signed({1'b0, packed_weight_codes[23:18]}) - $signed({1'b0, weight_zero_point});
    activation0 = $signed({1'b0, packed_activation_codes[7:0]}) - $signed({1'b0, activation_zero_point});
    activation1 = $signed({1'b0, packed_activation_codes[15:8]}) - $signed({1'b0, activation_zero_point});
    activation2 = $signed({1'b0, packed_activation_codes[23:16]}) - $signed({1'b0, activation_zero_point});
    activation3 = $signed({1'b0, packed_activation_codes[31:24]}) - $signed({1'b0, activation_zero_point});
    product0 = multiply_centered(weight0, activation0);
    product1 = multiply_centered(weight1, activation1);
    product2 = multiply_centered(weight2, activation2);
    product3 = multiply_centered(weight3, activation3);
    result = accumulator
      + {{16{product0[15]}}, product0}
      + {{16{product1[15]}}, product1}
      + {{16{product2[15]}}, product2}
      + {{16{product3[15]}}, product3};
  end
endmodule
