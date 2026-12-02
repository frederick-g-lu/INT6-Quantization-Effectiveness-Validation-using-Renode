module tb_int6_translator;
  logic [23:0] packed_word;
  logic signed [7:0] w0, w1, w2, w3;
  integer code;
  integer lane;
  integer signed_expected;
  design_int6_translator dut(.*);

  initial begin
    for (code = 0; code < 64; code = code + 1) begin
      for (lane = 0; lane < 4; lane = lane + 1) begin
        packed_word = 0;
        packed_word[lane * 6 +: 6] = code[5:0];
        #1;
        signed_expected = (code & 32) ? code - 64 : code;
        case (lane)
          0: if (w0 !== signed_expected) $fatal(1, "lane 0 mismatch code=%0d", code);
          1: if (w1 !== signed_expected) $fatal(1, "lane 1 mismatch code=%0d", code);
          2: if (w2 !== signed_expected) $fatal(1, "lane 2 mismatch code=%0d", code);
          3: if (w3 !== signed_expected) $fatal(1, "lane 3 mismatch code=%0d", code);
        endcase
      end
    end
    $display("RTL_SIM_PASS translator_codes=64 lanes=4");
    $finish;
  end
endmodule