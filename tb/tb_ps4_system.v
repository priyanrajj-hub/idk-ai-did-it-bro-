// Full-System Self-Checking Testbench for ps4_bitserial_top
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_ps4_system;

    localparam integer N_ALL = 2947;
    localparam integer N_IN1 = 561;

    reg         clk;
    reg         rst_n;
    reg         sw0;
    reg  [31:0] s_axis_tdata;
    reg         s_axis_tvalid;
    wire        s_axis_tready;
    reg         s_axis_tlast;

    reg  [5:0]  s_axi_awaddr;
    reg         s_axi_awvalid;
    wire        s_axi_awready;
    reg  [31:0] s_axi_wdata;
    reg  [3:0]  s_axi_wstrb;
    reg         s_axi_wvalid;
    wire        s_axi_wready;
    wire [1:0]  s_axi_bresp;
    wire        s_axi_bvalid;
    reg         s_axi_bready;
    reg  [5:0]  s_axi_araddr;
    reg         s_axi_arvalid;
    wire        s_axi_arready;
    wire [31:0] s_axi_rdata;
    wire [1:0]  s_axi_rresp;
    wire        s_axi_rvalid;
    reg         s_axi_rready;
    wire [7:0]  leds;

    ps4_bitserial_top #(
        .W8_INIT_FILE     ("golden/vectors/weights_8b_tiled.mem"),
        .W4_INIT_FILE     ("golden/vectors/weights_4b_tiled.mem"),
        .B8_INIT_FILE     ("golden/vectors/biases_8b.mem"),
        .B4_INIT_FILE     ("golden/vectors/biases_4b.mem"),
        .SHIFTS_INIT_FILE ("golden/vectors/shifts.mem")
    ) dut (
        .clk           (clk),
        .rst_n         (rst_n),
        .sw0           (sw0),
        .s_axis_tdata  (s_axis_tdata),
        .s_axis_tvalid (s_axis_tvalid),
        .s_axis_tready (s_axis_tready),
        .s_axis_tlast  (s_axis_tlast),
        .s_axi_awaddr  (s_axi_awaddr),
        .s_axi_awvalid (s_axi_awvalid),
        .s_axi_awready (s_axi_awready),
        .s_axi_wdata   (s_axi_wdata),
        .s_axi_wstrb   (s_axi_wstrb),
        .s_axi_wvalid  (s_axi_wvalid),
        .s_axi_wready  (s_axi_wready),
        .s_axi_bresp   (s_axi_bresp),
        .s_axi_bvalid  (s_axi_bvalid),
        .s_axi_bready  (s_axi_bready),
        .s_axi_araddr  (s_axi_araddr),
        .s_axi_arvalid (s_axi_arvalid),
        .s_axi_arready (s_axi_arready),
        .s_axi_rdata   (s_axi_rdata),
        .s_axi_rresp   (s_axi_rresp),
        .s_axi_rvalid  (s_axi_rvalid),
        .s_axi_rready  (s_axi_rready),
        .leds          (leds)
    );

    reg [7:0] test_x8      [0:N_ALL*N_IN1-1];
    reg [7:0] test_x4      [0:N_ALL*N_IN1-1];
    reg [3:0] gold_pred8   [0:N_ALL-1];
    reg [3:0] gold_pred4   [0:N_ALL-1];
    reg [3:0] y_true       [0:N_ALL-1];
    reg [7:0] gold_h1_8    [0:300*64-1];
    reg [7:0] gold_h1_4    [0:300*64-1];

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer cyc_8b, cyc_4b;
    integer correct_8b, correct_4b;
    integer n_samples;
    integer s, h;
    reg [31:0] rd_val;

    task automatic axi_write(input [5:0] addr, input [31:0] data);
        reg aw_done, w_done;
        begin
            aw_done = 1'b0;
            w_done  = 1'b0;
            s_axi_awaddr  <= addr; s_axi_awvalid <= 1'b1;
            s_axi_wdata   <= data; s_axi_wstrb   <= 4'hF; s_axi_wvalid <= 1'b1;
            @(posedge clk);
            while (!aw_done || !w_done) begin
                @(posedge clk);
                if (s_axi_awvalid && s_axi_awready) begin
                    s_axi_awvalid <= 1'b0;
                    aw_done = 1'b1;
                end
                if (s_axi_wvalid && s_axi_wready) begin
                    s_axi_wvalid <= 1'b0;
                    w_done = 1'b1;
                end
            end
            s_axi_bready <= 1'b1;
            @(posedge clk);
            while (!s_axi_bvalid) @(posedge clk);
            s_axi_bready <= 1'b0;
            @(posedge clk);
        end
    endtask

    task automatic axi_read(input [5:0] addr, output [31:0] val);
        begin
            s_axi_araddr  <= addr;
            s_axi_arvalid <= 1'b1;
            s_axi_rready  <= 1'b1;
            @(posedge clk);
            while (!(s_axi_arvalid && s_axi_arready)) @(posedge clk);
            s_axi_arvalid <= 1'b0;
            @(posedge clk);
            while (!s_axi_rvalid) @(posedge clk);
            val = s_axi_rdata;
            s_axi_rready <= 1'b0;
            @(posedge clk);
        end
    endtask

    task automatic run_sample(
        input integer idx,
        input integer use_8b,
        input integer inject_stalls,
        input integer check_hidden,
        output integer out_pred,
        output integer out_cycles
    );
        integer beat, base, k, wall_cyc, stall_added, sc;
        reg [31:0] beat_word;
        reg [31:0] status_r, pred_r, cyc_r;
        reg        started;
        begin
            base = idx * N_IN1;
            sw0  <= use_8b[0];
            axi_write(6'h00, {24'd0, 1'b1, y_true[idx][2:0], 4'd0});
            repeat (3) @(posedge clk);

            wall_cyc    = 0;
            stall_added = 0;
            started     = 1'b0;

            for (beat = 0; beat < 141; beat = beat + 1) begin
                k = beat * 4;
                if (beat < 140) begin
                    if (use_8b) begin
                        beat_word = {test_x8[base+k+3], test_x8[base+k+2],
                                     test_x8[base+k+1], test_x8[base+k+0]};
                    end else begin
                        beat_word = {test_x4[base+k+3], test_x4[base+k+2],
                                     test_x4[base+k+1], test_x4[base+k+0]};
                    end
                end else begin
                    beat_word = use_8b ? {24'd0, test_x8[base+560]} : {24'd0, test_x4[base+560]};
                end

                // Multi-cycle TVALID stalls (>4 clocks so TVALID drops while TREADY==1) after beat 0
                if (inject_stalls && (beat > 0) && ((beat % 35) == 7)) begin
                    s_axis_tvalid <= 1'b0;
                    for (sc = 0; sc < 5; sc = sc + 1) begin
                        @(posedge clk);
                        if (started) wall_cyc = wall_cyc + 1;
                    end
                end

                s_axis_tdata  <= beat_word;
                s_axis_tvalid <= 1'b1;
                s_axis_tlast  <= (beat == 140);
                @(posedge clk); // NBA updates tvalid <= 1 after this edge
                if (started) wall_cyc = wall_cyc + 1;
                while (!s_axis_tready) begin
                    @(posedge clk);
                    if (started) wall_cyc = wall_cyc + 1;
                end
                // Here both s_axis_tvalid and s_axis_tready are 1 entering this posedge -> beat accepted!
                @(posedge clk);
                if (!started) begin
                    started  = 1'b1;
                    wall_cyc = 1; // Beat 0 accepted on this posedge
                    // Flip live SW0 on sample 1 mid-stream to prove mode locked at beat 0
                    if (inject_stalls && idx == 1) sw0 <= ~use_8b[0];
                end else begin
                    wall_cyc = wall_cyc + 1;
                end
                s_axis_tvalid <= 1'b0;
                s_axis_tlast  <= 1'b0;
            end

            // Wait for hardware inference completion (done_pulse)
            while (!dut.u_ctrl_fsm.done_pulse) begin
                @(posedge clk);
                wall_cyc = wall_cyc + 1;
            end
            // Restore SW0 before post checks
            sw0 <= use_8b[0];
            @(posedge clk);
            @(posedge clk);

            if (check_hidden) begin
                for (h = 0; h < 64; h = h + 1) begin
                    if (use_8b) begin
                        if (dut.u_serializer_bram.act_hid_mem[h] !== gold_h1_8[idx*64 + h]) begin
                            $display("FAIL [Sys 8b H1] s=%0d h=%0d got=%0d exp=%0d",
                                     idx, h, dut.u_serializer_bram.act_hid_mem[h], gold_h1_8[idx*64 + h]);
                            err_cnt = err_cnt + 1;
                        end
                    end else begin
                        if (dut.u_serializer_bram.act_hid_mem[h] !== gold_h1_4[idx*64 + h]) begin
                            $display("FAIL [Sys 4b H1] s=%0d h=%0d got=%0d exp=%0d",
                                     idx, h, dut.u_serializer_bram.act_hid_mem[h], gold_h1_4[idx*64 + h]);
                            err_cnt = err_cnt + 1;
                        end
                    end
                end
            end

            if (inject_stalls || idx == 0 || idx == (n_samples - 1) || idx < 5) begin
                axi_read(6'h04, status_r);
                axi_read(6'h08, pred_r);
                axi_read(6'h0C, cyc_r);
                out_pred   = pred_r[2:0];
                out_cycles = cyc_r;
                if (cyc_r !== wall_cyc) begin
                    $display("FAIL [Sys CYCLE_MISMATCH] s=%0d rtl_cyc=%0d tb_wall=%0d", idx, cyc_r, wall_cyc);
                    err_cnt = err_cnt + 1;
                end
                if (!inject_stalls) begin
                    if (cyc_r !== (use_8b ? 19106 : 9874)) begin
                        $display("FAIL [Sys ZERO_STALL_CYC] s=%0d mode=%0d got=%0d exp=%0d",
                                 idx, use_8b, cyc_r, use_8b ? 19106 : 9874);
                        err_cnt = err_cnt + 1;
                    end
                end
                if (status_r[4] !== 1'b1 || leds[7] !== 1'b1 || leds[2:0] !== out_pred[2:0]) begin
                    $display("FAIL [Sys AXI/LED] s=%0d status=%h leds=%b pred=%0d", idx, status_r, leds, out_pred);
                    err_cnt = err_cnt + 1;
                end
            end else begin
                out_pred   = dut.u_post_proc.pred_class;
                out_cycles = dut.u_ctrl_fsm.cycle_count;
            end
        end
    endtask

    integer p_out, c_out;
    integer vcd_only;

    initial begin
        if (!$value$plusargs("N_SAMPLES=%d", n_samples)) n_samples = 20;
        if (!$value$plusargs("DUMP_VCD=%d", vcd_only))   vcd_only  = 0;

        if (vcd_only) begin
            $dumpfile("docs/waveforms/ps4_system_demo.vcd");
            $dumpvars(1, tb_ps4_system.dut);
            $dumpvars(1, tb_ps4_system.dut.u_ctrl_fsm);
            $dumpvars(1, tb_ps4_system.dut.u_serializer_bram);
            $dumpvars(1, tb_ps4_system.dut.u_pe_array);
            $dumpvars(1, tb_ps4_system.dut.u_post_proc);
            $dumpvars(1, tb_ps4_system.dut.u_axi_demo_if);
        end

        $readmemh("golden/vectors/test_x_8b_all.mem", test_x8);
        $readmemh("golden/vectors/test_x_4b_all.mem", test_x4);
        $readmemh("golden/vectors/test_pred_8b_all.mem", gold_pred8);
        $readmemh("golden/vectors/test_pred_4b_all.mem", gold_pred4);
        $readmemh("golden/vectors/test_y_true_all.mem", y_true);
        $readmemh("golden/vectors/golden_h1_8b_300.mem", gold_h1_8);
        $readmemh("golden/vectors/golden_h1_4b_300.mem", gold_h1_4);

        err_cnt      = 0;
        correct_8b   = 0;
        correct_4b   = 0;
        rst_n        <= 1'b0;
        sw0          <= 1'b1;
        s_axis_tdata <= 32'd0; s_axis_tvalid <= 1'b0; s_axis_tlast <= 1'b0;
        s_axi_awaddr <= 6'd0;  s_axi_awvalid <= 1'b0;
        s_axi_wdata  <= 32'd0; s_axi_wstrb   <= 4'd0; s_axi_wvalid <= 1'b0; s_axi_bready <= 1'b0;
        s_axi_araddr <= 6'd0;  s_axi_arvalid <= 1'b0; s_axi_rready <= 1'b0;
        repeat (5) @(posedge clk);
        rst_n <= 1'b1;
        repeat (3) @(posedge clk);

        for (s = 0; s < n_samples; s = s + 1) begin
            run_sample(s, 1, (s > 0 && s < (n_samples - 1) && s < 20), (s < 20), p_out, c_out);
            cyc_8b = c_out;
            if (p_out !== gold_pred8[s]) begin
                $display("FAIL [Sys 8b pred] s=%0d got=%0d exp=%0d", s, p_out, gold_pred8[s]);
                err_cnt = err_cnt + 1;
            end
            if (p_out == y_true[s]) correct_8b = correct_8b + 1;
        end

        for (s = 0; s < n_samples; s = s + 1) begin
            run_sample(s, 0, (s > 0 && s < (n_samples - 1) && s < 20), (s < 20), p_out, c_out);
            cyc_4b = c_out;
            if (p_out !== gold_pred4[s]) begin
                $display("FAIL [Sys 4b pred] s=%0d got=%0d exp=%0d", s, p_out, gold_pred4[s]);
                err_cnt = err_cnt + 1;
            end
            if (p_out == y_true[s]) correct_4b = correct_4b + 1;
        end

        axi_read(6'h18, rd_val);
        if (rd_val !== cyc_4b) begin
            $display("FAIL [Sys CYCLE_4B_LAST] got=%0d exp=%0d", rd_val, cyc_4b);
            err_cnt = err_cnt + 1;
        end
        axi_read(6'h1C, rd_val);
        if (rd_val !== cyc_8b) begin
            $display("FAIL [Sys CYCLE_8B_LAST] got=%0d exp=%0d", rd_val, cyc_8b);
            err_cnt = err_cnt + 1;
        end

        if (err_cnt == 0) begin
            $display("PASS: tb_ps4_system (N=%0d | 8b acc=%0d/%0d (%0.2f%%) @ %0d cyc | 4b acc=%0d/%0d (%0.2f%%) @ %0d cyc | speedup=%.3fx)",
                     n_samples,
                     correct_8b, n_samples, (100.0 * correct_8b) / n_samples, cyc_8b,
                     correct_4b, n_samples, (100.0 * correct_4b) / n_samples, cyc_4b,
                     (1.0 * cyc_8b) / cyc_4b);
            $finish;
        end else begin
            $display("FAIL: tb_ps4_system (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
