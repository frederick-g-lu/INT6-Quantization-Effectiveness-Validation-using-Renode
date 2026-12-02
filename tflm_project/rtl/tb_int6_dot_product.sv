module tb_int6_dot_product;
  logic clk = 0;
  logic rst_n = 0;
  logic start = 0;
  logic [15:0] group_count = 0;
  logic in_valid = 0;
  logic [23:0] weights = 0;
  logic [31:0] activations = 0;
  logic in_ready, busy, done;
  logic signed [31:0] result;
  logic [31:0] cycle_count;
  logic [23:0] weight_mem [0:1023];
  logic [31:0] activation_mem [0:1023];
  logic [31:0] expected_mem [0:0];
  logic signed [31:0] expected;
  integer groups;
  integer i;
  integer ok;
  string weight_path, activation_path, expected_path;

  always #5 clk = ~clk;
  design_int6_dot_product dut(.*);

  initial begin
    ok = $value$plusargs("weights=%s", weight_path);
    if (ok == 0) $fatal(1, "missing +weights=<path>");
    ok = $value$plusargs("activations=%s", activation_path);
    if (ok == 0) $fatal(1, "missing +activations=<path>");
    ok = $value$plusargs("expected=%s", expected_path);
    if (ok == 0) $fatal(1, "missing +expected=<path>");
    ok = $value$plusargs("groups=%d", groups);
    if (ok == 0 || groups < 1 || groups > 1024) $fatal(1, "invalid +groups");
    $readmemh(weight_path, weight_mem, 0, groups-1);
    $readmemh(activation_path, activation_mem, 0, groups-1);
    $readmemh(expected_path, expected_mem);
    expected = expected_mem[0];

    repeat (2) @(negedge clk);
    rst_n = 1;
    @(negedge clk);
    group_count = groups[15:0];
    start = 1;
    @(negedge clk);
    start = 0;
    for (i = 0; i < groups; i = i + 1) begin
      weights = weight_mem[i];
      activations = activation_mem[i];
      in_valid = 1;
      @(negedge clk);
    end
    in_valid = 0;
    wait (done);
    #1;
    if (result !== expected)
      $fatal(1, "dot product mismatch: got %0d expected %0d", result, expected);
    if (cycle_count !== groups)
      $fatal(1, "cycle count mismatch: got %0d expected %0d", cycle_count, groups);
    $display("RTL_SIM_PASS result=%0d accepted_groups=%0d rtl_cycles=%0d", result, groups, cycle_count);
    $finish;
  end
endmodule
