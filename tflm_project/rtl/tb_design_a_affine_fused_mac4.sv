module tb_design_a_affine_fused_mac4;
  logic [23:0] packed_weight_codes;
  logic [5:0] weight_zero_point;
  logic [31:0] packed_activation_codes;
  logic [7:0] activation_zero_point;
  logic signed [31:0] accumulator;
  logic signed [31:0] result;
  integer expected;
  integer trial;
  integer lane;
  integer weight_value;
  integer activation_value;
  integer fail_count;

  design_a_affine_fused_mac4 dut(
    .packed_weight_codes,
    .weight_zero_point,
    .packed_activation_codes,
    .activation_zero_point,
    .accumulator,
    .result
  );

  task automatic check_result;
    begin
      #1;
      expected = accumulator;
      for (lane = 0; lane < 4; lane = lane + 1) begin
        weight_value = (packed_weight_codes >> (lane * 6)) & 63;
        activation_value = (packed_activation_codes >> (lane * 8)) & 255;
        expected = expected + (weight_value - weight_zero_point) * (activation_value - activation_zero_point);
      end
      if (result !== expected) begin
        $display("FAIL trial=%0d got=%0d expected=%0d", trial, result, expected);
        fail_count = fail_count + 1;
      end
    end
  endtask

  initial begin
    fail_count = 0;
    trial = 0;
    packed_weight_codes = {6'd32, 6'd31, 6'd63, 6'd0};
    weight_zero_point = 6'd31;
    packed_activation_codes = {8'd128, 8'd127, 8'd255, 8'd0};
    activation_zero_point = 8'd127;
    accumulator = -32'sd17;
    check_result();
    for (trial = 1; trial <= 1000; trial = trial + 1) begin
      packed_weight_codes[5:0] = $urandom_range(0, 63);
      packed_weight_codes[11:6] = $urandom_range(0, 63);
      packed_weight_codes[17:12] = $urandom_range(0, 63);
      packed_weight_codes[23:18] = $urandom_range(0, 63);
      packed_activation_codes[7:0] = $urandom_range(0, 255);
      packed_activation_codes[15:8] = $urandom_range(0, 255);
      packed_activation_codes[23:16] = $urandom_range(0, 255);
      packed_activation_codes[31:24] = $urandom_range(0, 255);
      weight_zero_point = $urandom_range(0, 63);
      activation_zero_point = $urandom_range(0, 255);
      accumulator = $signed($urandom);
      check_result();
    end
    if (fail_count != 0) $fatal(1, "affine MAC mismatches=%0d", fail_count);
    $display("PASS affine INT6 x affine A8 MAC vectors=1001");
    $finish;
  end
endmodule
