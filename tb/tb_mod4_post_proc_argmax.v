// Self-Checking Testbench for Module 4: post_proc_argmax
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_mod4_post_proc_argmax;

    reg          clk;
    reg          rst_n;
    reg          mode_latch_pulse;
    reg          mode_8b;
    reg          layer_sel;
    reg  [1:0]   tile_idx;
    reg          post_valid;
    reg  [3:0]   post_idx;
    reg  [415:0] acc_in;

    wire         hid_wr_en;
    wire [5:0]   hid_wr_addr;
    wire [7:0]   hid_wr_data;
    wire [2:0]   pred_class;
    wire signed [7:0] max_logit;
    wire [4:0]   shift1_8b_cfg, shift2_8b_cfg, shift1_4b_cfg, shift2_4b_cfg;

    post_proc_argmax #(
        .B8_INIT_FILE     ("golden/vectors/biases_8b.mem"),
        .B4_INIT_FILE     ("golden/vectors/biases_4b.mem"),
        .SHIFTS_INIT_FILE ("golden/vectors/shifts.mem")
    ) dut (
        .clk              (clk),
        .rst_n            (rst_n),
        .mode_latch_pulse (mode_latch_pulse),
        .mode_8b          (mode_8b),
        .layer_sel        (layer_sel),
        .tile_idx         (tile_idx),
        .post_valid       (post_valid),
        .post_idx         (post_idx),
        .acc_in           (acc_in),
        .hid_wr_en        (hid_wr_en),
        .hid_wr_addr      (hid_wr_addr),
        .hid_wr_data      (hid_wr_data),
        .pred_class       (pred_class),
        .max_logit        (max_logit),
        .shift1_8b_cfg    (shift1_8b_cfg),
        .shift2_8b_cfg    (shift2_8b_cfg),
        .shift1_4b_cfg    (shift1_4b_cfg),
        .shift2_4b_cfg    (shift2_4b_cfg)
    );

    reg signed [25:0] gold_b8     [0:79];
    reg signed [25:0] gold_b4     [0:79];
    reg signed [25:0] gold_acc2_8 [0:1799];
    reg [3:0]         gold_pred_8 [0:2946];
    reg signed [25:0] gold_acc2_4 [0:1799];
    reg [3:0]         gold_pred_4 [0:2946];

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer s, c;
    reg signed [25:0] raw_dot;

    task automatic check_fc1_corner(input integer use_8b, input integer signed acc_val, input integer exp_h);
        begin
            mode_8b      <= use_8b[0];
            layer_sel    <= 1'b0;
            tile_idx     <= 2'd0;
            acc_in       <= 416'd0;
            acc_in[25:0] <= acc_val - (use_8b ? gold_b8[0] : gold_b4[0]);
            post_valid   <= 1'b1;
            post_idx     <= 4'd0;
            @(posedge clk); // Stage 1 latches sum_reg & s1_valid <= 1
            post_valid   <= 1'b0;
            @(posedge clk); // Stage 2 latches hid_wr_en <= 1 & hid_wr_data
            #1;             // Read settled NBA outputs cleanly during Stage 2 output cycle
            if (!hid_wr_en || hid_wr_addr !== 6'd0 || hid_wr_data !== exp_h[7:0]) begin
                $display("FAIL [Mod4 FC1] 8b=%0d val=%0d wr_en=%b got=%0d exp=%0d",
                         use_8b, acc_val, hid_wr_en, hid_wr_data, exp_h);
                err_cnt = err_cnt + 1;
            end
            @(posedge clk);
        end
    endtask

    initial begin
        $dumpfile("tb/build/tb_mod4.vcd");
        $dumpvars(0, tb_mod4_post_proc_argmax);

        $readmemh("golden/vectors/biases_8b.mem", gold_b8);
        $readmemh("golden/vectors/biases_4b.mem", gold_b4);
        $readmemh("golden/vectors/golden_acc2_8b_300.mem", gold_acc2_8);
        $readmemh("golden/vectors/test_pred_8b_all.mem", gold_pred_8);
        $readmemh("golden/vectors/golden_acc2_4b_300.mem", gold_acc2_4);
        $readmemh("golden/vectors/test_pred_4b_all.mem", gold_pred_4);

        err_cnt          = 0;
        rst_n            <= 1'b0;
        mode_latch_pulse <= 1'b0;
        mode_8b          <= 1'b1;
        layer_sel        <= 1'b0;
        tile_idx         <= 2'd0;
        post_valid       <= 1'b0;
        post_idx         <= 4'd0;
        acc_in           <= 416'd0;
        repeat (4) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        check_fc1_corner(1, -50000, 0);
        check_fc1_corner(1, 2000000, 255);
        check_fc1_corner(0, -100, 0);
        check_fc1_corner(0, 100000, 15);

        for (s = 0; s < 10; s = s + 1) begin
            // 8b mode
            mode_8b          <= 1'b1;
            layer_sel        <= 1'b1;
            tile_idx         <= 2'd0;
            mode_latch_pulse <= 1'b1;
            @(posedge clk);
            mode_latch_pulse <= 1'b0;

            acc_in <= 416'd0;
            for (c = 0; c < 6; c = c + 1) begin
                raw_dot = gold_acc2_8[s*6 + c] - gold_b8[64 + c];
                acc_in[c*26 +: 26] <= raw_dot;
            end
            for (c = 0; c < 6; c = c + 1) begin
                post_valid <= 1'b1;
                post_idx   <= c[3:0];
                @(posedge clk);
            end
            post_valid <= 1'b0;
            repeat (3) @(posedge clk);
            if (pred_class !== gold_pred_8[s][2:0]) begin
                $display("FAIL [Mod4 8b s=%0d] got=%0d exp=%0d", s, pred_class, gold_pred_8[s]);
                err_cnt = err_cnt + 1;
            end

            // 4b mode
            mode_8b          <= 1'b0;
            mode_latch_pulse <= 1'b1;
            @(posedge clk);
            mode_latch_pulse <= 1'b0;

            acc_in <= 416'd0;
            for (c = 0; c < 6; c = c + 1) begin
                raw_dot = gold_acc2_4[s*6 + c] - gold_b4[64 + c];
                acc_in[c*26 +: 26] <= raw_dot;
            end
            for (c = 0; c < 6; c = c + 1) begin
                post_valid <= 1'b1;
                post_idx   <= c[3:0];
                @(posedge clk);
            end
            post_valid <= 1'b0;
            repeat (3) @(posedge clk);
            if (pred_class !== gold_pred_4[s][2:0]) begin
                $display("FAIL [Mod4 4b s=%0d] got=%0d exp=%0d", s, pred_class, gold_pred_4[s]);
                err_cnt = err_cnt + 1;
            end
        end

        // Tie-break test: class 1 and class 4 both saturate to +7 -> class 1 must win
        mode_8b          <= 1'b0;
        layer_sel        <= 1'b1;
        mode_latch_pulse <= 1'b1;
        @(posedge clk);
        mode_latch_pulse <= 1'b0;
        acc_in <= 416'd0;
        for (c = 0; c < 6; c = c + 1) begin
            if (c == 1 || c == 4) raw_dot = 26'sd5000 - gold_b4[64 + c];
            else                   raw_dot = -26'sd5000 - gold_b4[64 + c];
            acc_in[c*26 +: 26] <= raw_dot;
        end
        for (c = 0; c < 6; c = c + 1) begin
            post_valid <= 1'b1;
            post_idx   <= c[3:0];
            @(posedge clk);
        end
        post_valid <= 1'b0;
        repeat (3) @(posedge clk);
        if (pred_class !== 3'd1 || max_logit !== 8'sd7) begin
            $display("FAIL [Mod4 Tie-break] got=%0d max=%0d exp=1/7", pred_class, max_logit);
            err_cnt = err_cnt + 1;
        end

        if (err_cnt == 0) begin
            $display("PASS: tb_mod4_post_proc_argmax (ReLU, shifts, saturation, 20 golden FC2 vectors, tie-break)");
            $finish;
        end else begin
            $display("FAIL: tb_mod4_post_proc_argmax (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
