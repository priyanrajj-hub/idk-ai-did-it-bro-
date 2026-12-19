// Self-Checking Testbench for Module 3: precision_ctrl_fsm
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_mod3_precision_ctrl;

    reg         clk;
    reg         rst_n;
    reg         sw0_raw;
    reg         sw_override_en;
    reg         sw_override_mode;
    reg         rerun_pulse;
    reg         rx_done;

    wire        rx_active;
    wire        active_mode;
    wire        layer_sel;
    wire [1:0]  tile_idx;
    wire [9:0]  in_idx_next;
    wire [2:0]  plane_idx;
    wire        acc_clear;
    wire        pe_en;
    wire        sign_plane;
    wire        post_valid;
    wire [3:0]  post_idx;
    wire        mode_latch_pulse;
    wire        sw0_live;
    wire        busy;
    wire        done_pulse;
    wire [31:0] cycle_count;

    precision_ctrl_fsm dut (
        .clk              (clk),
        .rst_n            (rst_n),
        .sw0_raw          (sw0_raw),
        .sw_override_en   (sw_override_en),
        .sw_override_mode (sw_override_mode),
        .rerun_pulse      (rerun_pulse),
        .rx_done          (rx_done),
        .rx_active        (rx_active),
        .active_mode      (active_mode),
        .layer_sel        (layer_sel),
        .tile_idx         (tile_idx),
        .in_idx_next      (in_idx_next),
        .plane_idx        (plane_idx),
        .acc_clear        (acc_clear),
        .pe_en            (pe_en),
        .sign_plane       (sign_plane),
        .post_valid       (post_valid),
        .post_idx         (post_idx),
        .mode_latch_pulse (mode_latch_pulse),
        .sw0_live         (sw0_live),
        .busy             (busy),
        .done_pulse       (done_pulse),
        .cycle_count      (cycle_count)
    );

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer cyc_8b, cyc_4b;
    integer pe_en_cnt;
    integer sign_fc2_cnt;

    task automatic run_mode(input integer use_8b, input integer use_override, output integer out_cycles);
        integer guard;
        begin
            if (use_override) begin
                sw_override_en   <= 1'b1;
                sw_override_mode <= use_8b[0];
                sw0_raw          <= ~use_8b[0];
            end else begin
                sw_override_en   <= 1'b0;
                sw0_raw          <= use_8b[0];
                repeat (4) @(posedge clk);
            end

            rx_done <= 1'b1;
            @(posedge clk);
            rx_done <= 1'b0;
            @(posedge clk);

            pe_en_cnt    = 0;
            sign_fc2_cnt = 0;
            guard        = 0;
            while (!done_pulse && guard < 30000) begin
                if (pe_en) pe_en_cnt = pe_en_cnt + 1;
                if (sign_plane && layer_sel) sign_fc2_cnt = sign_fc2_cnt + 1;
                @(posedge clk);
                guard = guard + 1;
            end
            if (!done_pulse) begin
                $display("FAIL [Mod3] timeout waiting for done_pulse!");
                err_cnt = err_cnt + 1;
            end
            out_cycles = cycle_count;
            if (active_mode !== use_8b[0]) begin
                $display("FAIL [Mod3] active_mode=%b exp=%b", active_mode, use_8b[0]);
                err_cnt = err_cnt + 1;
            end
            if (sign_fc2_cnt !== 0) begin
                $display("FAIL [Mod3] sign_plane asserted %0d times during unsigned FC2!", sign_fc2_cnt);
                err_cnt = err_cnt + 1;
            end
            if (pe_en_cnt !== (use_8b ? 2308 * 8 : 2308 * 4)) begin
                $display("FAIL [Mod3] pe_en count=%0d exp=%0d", pe_en_cnt, use_8b ? 2308 * 8 : 2308 * 4);
                err_cnt = err_cnt + 1;
            end
            @(posedge clk);
        end
    endtask

    initial begin
        $dumpfile("tb/build/tb_mod3.vcd");
        $dumpvars(0, tb_mod3_precision_ctrl);

        err_cnt          = 0;
        rst_n            <= 1'b0;
        sw0_raw          <= 1'b1;
        sw_override_en   <= 1'b0;
        sw_override_mode <= 1'b0;
        rerun_pulse      <= 1'b0;
        rx_done          <= 1'b0;
        repeat (4) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        run_mode(1, 0, cyc_8b);
        if (cyc_8b !== 18544) begin
            $display("FAIL [Mod3] 8-bit cycles=%0d exp=18544", cyc_8b);
            err_cnt = err_cnt + 1;
        end

        run_mode(0, 0, cyc_4b);
        if (cyc_4b !== 9312) begin
            $display("FAIL [Mod3] 4-bit cycles=%0d exp=9312", cyc_4b);
            err_cnt = err_cnt + 1;
        end

        // Check override mode + rerun_pulse
        sw_override_en   <= 1'b1;
        sw_override_mode <= 1'b1;
        sw0_raw          <= 1'b0;
        rerun_pulse      <= 1'b1;
        @(posedge clk);
        rerun_pulse      <= 1'b0;
        @(posedge clk);
        while (!done_pulse) @(posedge clk);
        if (cycle_count !== 18544 || active_mode !== 1'b1) begin
            $display("FAIL [Mod3] override rerun got cyc=%0d mode=%b", cycle_count, active_mode);
            err_cnt = err_cnt + 1;
        end

        if (err_cnt == 0) begin
            $display("PASS: tb_mod3_precision_ctrl (8b=%0d cyc, 4b=%0d cyc, speedup=%.3fx)",
                     cyc_8b, cyc_4b, (1.0 * cyc_8b) / cyc_4b);
            $finish;
        end else begin
            $display("FAIL: tb_mod3_precision_ctrl (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
