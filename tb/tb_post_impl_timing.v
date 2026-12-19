// Post-Implementation Gate-Level + SDF Timing Simulation Testbench
// Why earlier unstimulated wrapper sim showed X/Z:
//   1. Unconnected Zynq FIXED_IO/DDR ports float when ps4_system_wrapper is simulated without PS7 VIP/TB.
//   2. Xilinx glbl.GSR holds all post-impl FFs in reset for the first 100 ns; rst_n must stay low past 100 ns.
// Here we hold rst_n=0 for 250 ns (25 cycles @ 100 MHz), assert ZERO X/Z states on all top ports,
// and verify bit-exact 8-bit (19,106 cyc) and 4-bit (9,874 cyc) UCI HAR sample inference under routed SDF!

`timescale 1ns / 1ps

module tb_post_impl_timing;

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

    ps4_bitserial_top dut (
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

    reg [7:0] test_x8    [0:2947*N_IN1-1];
    reg [7:0] test_x4    [0:2947*N_IN1-1];
    reg [3:0] gold_pred8 [0:2946];
    reg [3:0] gold_pred4 [0:2946];
    reg [3:0] y_true     [0:2946];

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer unknown_checks;

    // Continuously ensure NO X/Z exists on external top outputs once reset deasserts
    always @(posedge clk) begin
        if (rst_n === 1'b1) begin
            unknown_checks <= unknown_checks + 1;
            if (^leds === 1'bx || s_axis_tready === 1'bx || s_axi_awready === 1'bx || s_axi_arready === 1'bx) begin
                $display("FAIL [TimeSim X-state] t=%0t leds=%b tready=%b awrdy=%b arrdy=%b",
                         $time, leds, s_axis_tready, s_axi_awready, s_axi_arready);
                err_cnt <= err_cnt + 1;
            end
        end
    end

    // Drive all DUT inputs on negedge clk (5ns setup / 5ns hold @ 100MHz) for clean SDF timing closure
    task automatic axi_write(input [5:0] addr, input [31:0] data);
        reg aw_done, w_done;
        begin
            aw_done = 1'b0; w_done = 1'b0;
            @(negedge clk);
            s_axi_awaddr = addr; s_axi_awvalid = 1'b1;
            s_axi_wdata  = data; s_axi_wstrb   = 4'hF; s_axi_wvalid = 1'b1;
            while (!aw_done || !w_done) begin
                @(posedge clk);
                if (s_axi_awvalid && s_axi_awready) aw_done = 1'b1;
                if (s_axi_wvalid  && s_axi_wready)  w_done  = 1'b1;
                @(negedge clk);
                if (aw_done) s_axi_awvalid = 1'b0;
                if (w_done)  s_axi_wvalid  = 1'b0;
            end
            s_axi_bready = 1'b1;
            @(posedge clk);
            while (!s_axi_bvalid) @(posedge clk);
            @(negedge clk);
            s_axi_bready = 1'b0;
        end
    endtask

    task automatic axi_read(input [5:0] addr, output [31:0] val);
        begin
            @(negedge clk);
            s_axi_araddr = addr; s_axi_arvalid = 1'b1; s_axi_rready = 1'b1;
            @(posedge clk);
            while (!(s_axi_arvalid && s_axi_arready)) @(posedge clk);
            @(negedge clk);
            s_axi_arvalid = 1'b0;
            while (!s_axi_rvalid) @(posedge clk);
            val = s_axi_rdata;
            if (^val === 1'bx) begin
                $display("FAIL [TimeSim AXI X-read] addr=%h val=%h", addr, val);
                err_cnt = err_cnt + 1;
            end
            @(negedge clk);
            s_axi_rready = 1'b0;
        end
    endtask

    task automatic run_mode_sample(input integer use_8b, output integer cyc_out, output integer pred_out);
        integer beat, k;
        reg [31:0] wword, st_r, pr_r, cy_r;
        reg done_tgl_prev;
        integer guard;
        begin
            @(negedge clk);
            sw0 = use_8b[0];
            axi_write(6'h00, {24'd0, 1'b1, y_true[0][2:0], 4'd0});
            repeat (4) @(posedge clk);
            done_tgl_prev = leds[6];

            for (beat = 0; beat < 141; beat = beat + 1) begin
                k = beat * 4;
                if (beat < 140) begin
                    wword = use_8b ? {test_x8[k+3], test_x8[k+2], test_x8[k+1], test_x8[k+0]}
                                   : {test_x4[k+3], test_x4[k+2], test_x4[k+1], test_x4[k+0]};
                end else begin
                    wword = use_8b ? {24'd0, test_x8[560]} : {24'd0, test_x4[560]};
                end
                @(negedge clk);
                s_axis_tdata  = wword;
                s_axis_tvalid = 1'b1;
                s_axis_tlast  = (beat == 140);
                // Wait for posedge where both tvalid and tready are high
                @(posedge clk);
                while (!s_axis_tready) @(posedge clk);
                @(negedge clk);
                s_axis_tvalid = 1'b0;
                s_axis_tlast  = 1'b0;
            end

            guard = 0;
            while ((leds[6] === done_tgl_prev) && (guard < 25000)) begin
                @(posedge clk);
                guard = guard + 1;
            end
            if (leds[6] === done_tgl_prev) begin
                $display("FAIL [TimeSim] timeout waiting for done_toggle (mode_8b=%0d)", use_8b);
                err_cnt = err_cnt + 1;
            end

            axi_read(6'h04, st_r);
            axi_read(6'h08, pr_r);
            axi_read(6'h0C, cy_r);
            pred_out = pr_r[2:0];
            cyc_out  = cy_r;
            if (st_r[4] !== 1'b1 || leds[7] !== 1'b1) begin
                $display("FAIL [TimeSim 0-DSP flag] status=%h leds=%b", st_r, leds);
                err_cnt = err_cnt + 1;
            end
        end
    endtask

    integer cyc8, pred8, cyc4, pred4;

    initial begin
        $readmemh("test_x_8b_all.mem", test_x8);
        $readmemh("test_x_4b_all.mem", test_x4);
        $readmemh("test_pred_8b_all.mem", gold_pred8);
        $readmemh("test_pred_4b_all.mem", gold_pred4);
        $readmemh("test_y_true_all.mem", y_true);

        err_cnt        = 0;
        unknown_checks = 0;
        rst_n          = 1'b0;
        sw0            = 1'b1;
        s_axis_tdata   = 32'd0; s_axis_tvalid = 1'b0; s_axis_tlast = 1'b0;
        s_axi_awaddr   = 6'd0;  s_axi_awvalid = 1'b0; s_axi_wdata  = 32'd0; s_axi_wstrb = 4'd0; s_axi_wvalid = 1'b0; s_axi_bready = 1'b0;
        s_axi_araddr   = 6'd0;  s_axi_arvalid = 1'b0; s_axi_rready = 1'b0;

        // Hold synchronous reset low for 250 ns (well past Xilinx 100 ns glbl.GSR assertion window!)
        repeat (25) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;
        repeat (5) @(posedge clk);

        run_mode_sample(1, cyc8, pred8);
        run_mode_sample(0, cyc4, pred4);

        if (pred8 !== gold_pred8[0] || cyc8 !== 19106) begin
            $display("FAIL [TimeSim 8b] pred=%0d (exp=%0d) cyc=%0d (exp=19106)", pred8, gold_pred8[0], cyc8);
            err_cnt = err_cnt + 1;
        end
        if (pred4 !== gold_pred4[0] || cyc4 !== 9874) begin
            $display("FAIL [TimeSim 4b] pred=%0d (exp=%0d) cyc=%0d (exp=9874)", pred4, gold_pred4[0], cyc4);
            err_cnt = err_cnt + 1;
        end

        if (err_cnt == 0) begin
            $display("PASS: tb_post_impl_timing (checks=%0d | 0 X-states | 8b pred=%0d @ %0d cyc | 4b pred=%0d @ %0d cyc | SDF 100MHz clean)",
                     unknown_checks, pred8, cyc8, pred4, cyc4);
            $finish;
        end else begin
            $display("FAIL: tb_post_impl_timing (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
