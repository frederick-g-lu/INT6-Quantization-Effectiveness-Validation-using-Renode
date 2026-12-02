module design_int6_translator(
  input logic [23:0] packed_word,
  output logic signed [7:0] w0,
  output logic signed [7:0] w1,
  output logic signed [7:0] w2,
  output logic signed [7:0] w3
);
  always_comb begin
    w0 = {{2{packed_word[5]}}, packed_word[5:0]};
    w1 = {{2{packed_word[11]}}, packed_word[11:6]};
    w2 = {{2{packed_word[17]}}, packed_word[17:12]};
    w3 = {{2{packed_word[23]}}, packed_word[23:18]};
  end
endmodule