// Streaming four-lane INT6 x INT8 dot-product engine.
// One 24-bit weight word contains w0 in [5:0], w1 [11:6], w2 [17:12],
// w3 [23:18]. Activation lane ordering is little-lane-first by byte.
// Each accepted group contributes four signed products to a 32-bit sum.
module design_int6_dot_product (
  input  logic         clk,
  input  logic         rst_n,
  input  logic         start,
  input  logic [15:0]  group_count,
  input  logic         in_valid,
  input  logic [23:0]  weights,
  input  logic [31:0]  activations,
  output logic         in_ready,
  output logic         busy,
  output logic         done,
  output logic signed [31:0] result,
  output logic [31:0]  cycle_count
);
  logic [15:0] groups_remaining;
  logic signed [31:0] accum;
  logic signed [7:0] w0, w1, w2, w3;
  logic signed [7:0] a0, a1, a2, a3;
  logic signed [15:0] p0, p1, p2, p3;
  logic signed [31:0] group_sum;

  assign w0 = {{2{weights[5]}}, weights[5:0]};
  assign w1 = {{2{weights[11]}}, weights[11:6]};
  assign w2 = {{2{weights[17]}}, weights[17:12]};
  assign w3 = {{2{weights[23]}}, weights[23:18]};
  assign a0 = activations[7:0];
  assign a1 = activations[15:8];
  assign a2 = activations[23:16];
  assign a3 = activations[31:24];
  assign p0 = $signed({{8{w0[7]}}, w0}) * $signed({{8{a0[7]}}, a0});
  assign p1 = $signed({{8{w1[7]}}, w1}) * $signed({{8{a1[7]}}, a1});
  assign p2 = $signed({{8{w2[7]}}, w2}) * $signed({{8{a2[7]}}, a2});
  assign p3 = $signed({{8{w3[7]}}, w3}) * $signed({{8{a3[7]}}, a3});
  assign group_sum = {{16{p0[15]}}, p0} + {{16{p1[15]}}, p1} +
                     {{16{p2[15]}}, p2} + {{16{p3[15]}}, p3};

  assign in_ready = busy;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      groups_remaining <= 0;
      accum <= 0;
      result <= 0;
      cycle_count <= 0;
      busy <= 0;
      done <= 0;
    end else begin
      done <= 0;
      if (start && !busy) begin
        groups_remaining <= group_count;
        accum <= 0;
        result <= 0;
        cycle_count <= 0;
        busy <= (group_count != 0);
        done <= (group_count == 0);
      end else if (busy) begin
        cycle_count <= cycle_count + 1;
        if (in_valid) begin
          accum <= accum + group_sum;
          if (groups_remaining == 1) begin
            result <= accum + group_sum;
            groups_remaining <= 0;
            busy <= 0;
            done <= 1;
          end else begin
            groups_remaining <= groups_remaining - 1;
          end
        end
      end
    end
  end
endmodule
