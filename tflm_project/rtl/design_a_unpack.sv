module design_a_unpack(input logic [23:0] packed_word, output logic signed [7:0] w0, w1, w2, w3);
  function automatic logic signed [7:0] sx6(input logic [5:0] x); sx6 = {{2{x[5]}}, x}; endfunction
  always_comb begin w0=sx6(packed_word[5:0]); w1=sx6(packed_word[11:6]); w2=sx6(packed_word[17:12]); w3=sx6(packed_word[23:18]); end
endmodule
