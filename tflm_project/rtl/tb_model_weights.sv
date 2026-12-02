// Integration test: reads actual AIMET-derived canonical weights.hex.
module tb_model_weights;
  // Full current artifact size, checked in the generated summary: 1,052,272 words.
  logic [23:0] mem [0:1052271]; logic [23:0] packed_word; logic signed [7:0] w0,w1,w2,w3;
  logic signed [7:0] activation; logic signed [31:0] accumulator,result;
  design_a_unpack u_unpack(.packed_word,.w0,.w1,.w2,.w3);
  design_a_top #(.INT6_MODE(1)) u_mac(.packed_or_int8({8'b0,packed_word}),.activation,.accumulator,.result);
  initial begin
    $readmemh("models_v1_int6/weights.hex", mem); packed_word=mem[0]; activation=-128; accumulator=0; #1;
    // First four conv_stem codes in the exported NPZ: 21,31,25,26.
    if (w0!==21 || w1!==31 || w2!==25 || w3!==26) $fatal(1,"model code decode mismatch");
    if (result !== -13184) $fatal(1,"model MAC mismatch: %0d",result);
    $display("PASS actual AIMET model weights: [21,31,25,26], MAC=%0d",result);
  end
endmodule
