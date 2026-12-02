`timescale 1ns/1ps

module tb_unpack;
    reg  signed [5:0]  w0, w1;
    reg  signed [7:0]  act;
    wire signed [13:0] p0, p1;

    design_c_hard_multiplier #(
        .W_BITS(6),
        .A_BITS(8),
        .K(14)
    ) dut (
        .w0(w0),
        .w1(w1),
        .act(act),
        .p0(p0),
        .p1(p1)
    );

    integer idx_w0, idx_w1, idx_act;
    integer errors = 0;
    reg signed [13:0] exp_p0, exp_p1;

    initial begin
        $display("Starting Exhaustive Functional Verification (INT6/INT8 | K=14)...");
        
        // Directed Corner Case Tests
        w0 = -32; w1 = -32; act = -128; #1;
        if (p0 !== 4096 || p1 !== 4096) begin
            $display("CORNER FAIL [INT_MIN * INT_MIN]: p0=%d p1=%d (Expected 4096, 4096)", p0, p1);
            errors = errors + 1;
        end else begin
            $display("CORNER PASS [INT_MIN * INT_MIN]: p0=%d p1=%d", p0, p1);
        end

        w0 = 0; w1 = 0; act = 0; #1;
        if (p0 !== 0 || p1 !== 0) begin
            $display("CORNER FAIL [ALL ZEROS]: p0=%d p1=%d", p0, p1);
            errors = errors + 1;
        end else begin
            $display("CORNER PASS [ALL ZEROS]: p0=%d p1=%d", p0, p1);
        end

        // Exhaustive loop: 64 x 64 x 256 = 1,048,576 combinations
        for (idx_w0 = -32; idx_w0 < 32; idx_w0 = idx_w0 + 1) begin
            for (idx_w1 = -32; idx_w1 < 32; idx_w1 = idx_w1 + 1) begin
                for (idx_act = -128; idx_act < 128; idx_act = idx_act + 1) begin
                    w0  = idx_w0; 
                    w1  = idx_w1; 
                    act = idx_act;
                    #1; 
                    
                    exp_p0 = idx_w0 * idx_act;
                    exp_p1 = idx_w1 * idx_act;
                    
                    if (p0 !== exp_p0 || p1 !== exp_p1) begin
                        if (errors < 10) begin
                            $display("FAIL: w0=%d w1=%d act=%d | p0=%d (exp %d) p1=%d (exp %d)", 
                                     w0, w1, act, p0, exp_p0, p1, exp_p1);
                        end
                        errors = errors + 1;
                    end
                end
            end
        end
        
        if (errors == 0)
            $display("SUCCESS: 1,048,576 / 1,048,576 tests passed with 0 mismatches.");
        else
            $display("FAILURE: %d total mismatches recorded.", errors);
            
        $finish;
    end
endmodule
