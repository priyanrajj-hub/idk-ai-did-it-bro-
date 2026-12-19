// Self-Checking Testbench for Module 2: bit_serial_pe_array
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_mod2_pe_array;

    reg          clk;
    reg          rst_n;
    reg          acc_clear;
    reg          pe_en;
    reg  [2:0]   plane_idx;
    reg          sign_plane;
    reg          x_bit;
    reg  [127:0] w_vec_in;
    wire [415:0] acc_out;

    bit_serial_pe_array dut (
        .clk        (clk),
        .rst_n      (rst_n),
        .acc_clear  (acc_clear),
        .pe_en      (pe_en),
        .plane_idx  (plane_idx),
        .sign_plane (sign_plane),
        .x_bit      (x_bit),
        .w_vec_in   (w_vec_in),
        .acc_out    (acc_out)
    );

    reg [127:0] gold_w8 [0:2307];
    reg [7:0]   gold_x8 [0:2947*561-1];

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer i, b, p;
    reg signed [25:0] exp_acc [0:15];
    reg signed [7:0]  w_lane;
    reg signed [8:0]  x_signed;
    reg signed [25:0] got_lane;
    reg [127:0]       w_word_tmp;

    task automatic run_dot(input integer n_in, input integer n_bits, input integer is_signed, input integer use_worst_case);
        begin
            acc_clear  <= 1'b1;
            pe_en      <= 1'b0;
            plane_idx  <= 3'd0;
            sign_plane <= 1'b0;
            x_bit      <= 1'b0;
            for (p = 0; p < 16; p = p + 1) exp_acc[p] = 26'sd0;
            @(posedge clk);
            acc_clear <= 1'b0;
            @(posedge clk);

            for (i = 0; i < n_in; i = i + 1) begin
                if (use_worst_case) begin
                    x_signed = -9'sd128;
                    for (p = 0; p < 16; p = p + 1) begin
                        w_word_tmp[p*8 +: 8] = (p[0]) ? 8'sh7F : 8'sh80;
                        w_lane = $signed(w_word_tmp[p*8 +: 8]);
                        exp_acc[p] = exp_acc[p] + (x_signed * w_lane);
                    end
                end else begin
                    w_word_tmp = gold_w8[i];
                    if (n_bits == 4) begin
                        x_signed = is_signed ? $signed({{5{gold_x8[i][3]}}, gold_x8[i][3:0]})
                                             : $signed({5'd0, gold_x8[i][3:0]});
                    end else begin
                        x_signed = is_signed ? $signed({gold_x8[i][7], gold_x8[i]})
                                             : $signed({1'b0, gold_x8[i]});
                    end
                    for (p = 0; p < 16; p = p + 1) begin
                        w_lane = $signed(w_word_tmp[p*8 +: 8]);
                        exp_acc[p] = exp_acc[p] + (x_signed * w_lane);
                    end
                end

                for (b = 0; b < n_bits; b = b + 1) begin
                    w_vec_in   <= w_word_tmp;
                    pe_en      <= 1'b1;
                    plane_idx  <= b[2:0];
                    sign_plane <= (is_signed && (b == n_bits - 1));
                    x_bit      <= use_worst_case ? ((8'h80 >> b) & 1'b1) : ((gold_x8[i] >> b) & 1'b1);
                    @(posedge clk);
                end
            end
            pe_en <= 1'b0;
            @(posedge clk);
            @(posedge clk);
            for (p = 0; p < 16; p = p + 1) begin
                got_lane = $signed(acc_out[p*26 +: 26]);
                if (got_lane !== exp_acc[p]) begin
                    $display("FAIL [Mod2] PE=%0d got=%0d exp=%0d", p, got_lane, exp_acc[p]);
                    err_cnt = err_cnt + 1;
                end
            end
        end
    endtask

    initial begin
        $dumpfile("tb/build/tb_mod2.vcd");
        $dumpvars(0, tb_mod2_pe_array);

        $readmemh("golden/vectors/weights_8b_tiled.mem", gold_w8);
        $readmemh("golden/vectors/test_x_8b_all.mem", gold_x8);

        err_cnt    = 0;
        rst_n      <= 1'b0;
        acc_clear  <= 1'b0;
        pe_en      <= 1'b0;
        plane_idx  <= 3'd0;
        sign_plane <= 1'b0;
        x_bit      <= 1'b0;
        w_vec_in   <= 128'd0;
        repeat (4) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        run_dot(561, 8, 1, 0);
        run_dot(64,  8, 0, 0);
        run_dot(64,  4, 1, 0);
        run_dot(64,  4, 0, 0);
        run_dot(561, 8, 1, 1);

        if (err_cnt == 0) begin
            $display("PASS: tb_mod2_pe_array (16 PEs, 8b/4b signed & unsigned, +/-9.19M worst-case verified)");
            $finish;
        end else begin
            $display("FAIL: tb_mod2_pe_array (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
