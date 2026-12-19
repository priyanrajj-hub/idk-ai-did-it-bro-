// Self-Checking Testbench for Module 5: axi_demo_if
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_mod5_axi_demo_if;

    reg         clk;
    reg         rst_n;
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

    wire        sw_override_en, sw_override_mode, rerun_pulse;
    reg         busy, done_pulse, mode_latch_pulse, active_mode, sw0_live;
    reg  [2:0]  pred_class;
    reg  signed [7:0] max_logit;
    reg  [31:0] cycle_count;
    wire [7:0]  leds;

    axi_demo_if dut (
        .clk              (clk),
        .rst_n            (rst_n),
        .s_axi_awaddr     (s_axi_awaddr),
        .s_axi_awvalid    (s_axi_awvalid),
        .s_axi_awready    (s_axi_awready),
        .s_axi_wdata      (s_axi_wdata),
        .s_axi_wstrb      (s_axi_wstrb),
        .s_axi_wvalid     (s_axi_wvalid),
        .s_axi_wready     (s_axi_wready),
        .s_axi_bresp      (s_axi_bresp),
        .s_axi_bvalid     (s_axi_bvalid),
        .s_axi_bready     (s_axi_bready),
        .s_axi_araddr     (s_axi_araddr),
        .s_axi_arvalid    (s_axi_arvalid),
        .s_axi_arready    (s_axi_arready),
        .s_axi_rdata      (s_axi_rdata),
        .s_axi_rresp      (s_axi_rresp),
        .s_axi_rvalid     (s_axi_rvalid),
        .s_axi_rready     (s_axi_rready),
        .sw_override_en   (sw_override_en),
        .sw_override_mode (sw_override_mode),
        .rerun_pulse      (rerun_pulse),
        .busy             (busy),
        .done_pulse       (done_pulse),
        .mode_latch_pulse (mode_latch_pulse),
        .active_mode      (active_mode),
        .sw0_live         (sw0_live),
        .pred_class       (pred_class),
        .max_logit        (max_logit),
        .cycle_count      (cycle_count),
        .shift1_8b_cfg    (5'd11),
        .shift2_8b_cfg    (5'd7),
        .shift1_4b_cfg    (5'd7),
        .shift2_4b_cfg    (5'd3),
        .rx_byte_cnt      (10'd561),
        .leds             (leds)
    );

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    reg [31:0] rd_val;

    task automatic axi_write_skewed(input [5:0] addr, input [31:0] data, input integer skew_mode);
        reg aw_done, w_done;
        begin
            aw_done = 1'b0;
            w_done  = 1'b0;
            if (skew_mode == 0) begin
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
            end else if (skew_mode == 1) begin
                s_axi_awaddr  <= addr; s_axi_awvalid <= 1'b1;
                @(posedge clk);
                while (!(s_axi_awvalid && s_axi_awready)) @(posedge clk);
                s_axi_awvalid <= 1'b0;
                s_axi_wdata   <= data; s_axi_wstrb <= 4'hF; s_axi_wvalid <= 1'b1;
                @(posedge clk);
                while (!(s_axi_wvalid && s_axi_wready)) @(posedge clk);
                s_axi_wvalid  <= 1'b0;
            end else begin
                s_axi_wdata   <= data; s_axi_wstrb <= 4'hF; s_axi_wvalid <= 1'b1;
                @(posedge clk);
                while (!(s_axi_wvalid && s_axi_wready)) @(posedge clk);
                s_axi_wvalid  <= 1'b0;
                s_axi_awaddr  <= addr; s_axi_awvalid <= 1'b1;
                @(posedge clk);
                while (!(s_axi_awvalid && s_axi_awready)) @(posedge clk);
                s_axi_awvalid <= 1'b0;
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

    initial begin
        $dumpfile("tb/build/tb_mod5.vcd");
        $dumpvars(0, tb_mod5_axi_demo_if);

        err_cnt          = 0;
        rst_n            <= 1'b0;
        s_axi_awaddr     <= 6'd0; s_axi_awvalid <= 1'b0;
        s_axi_wdata      <= 32'd0; s_axi_wstrb  <= 4'd0; s_axi_wvalid <= 1'b0;
        s_axi_bready     <= 1'b0;
        s_axi_araddr     <= 6'd0; s_axi_arvalid <= 1'b0; s_axi_rready <= 1'b0;
        busy             <= 1'b0; done_pulse    <= 1'b0; mode_latch_pulse <= 1'b0;
        active_mode      <= 1'b1; sw0_live      <= 1'b1;
        pred_class       <= 3'd0; max_logit     <= 8'sd0; cycle_count <= 32'd0;
        repeat (4) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        // 1. Write CTRL with expected_valid=1, expected_label=3 (W-before-AW skew)
        axi_write_skewed(6'h00, 32'h0000_00B0, 2);

        mode_latch_pulse <= 1'b1; @(posedge clk); mode_latch_pulse <= 1'b0; @(posedge clk);
        active_mode <= 1'b1; pred_class <= 3'd3; max_logit <= 8'sd42; cycle_count <= 32'd18544;
        done_pulse  <= 1'b1; @(posedge clk); done_pulse <= 1'b0; @(posedge clk); @(posedge clk);

        axi_read(6'h04, rd_val);
        if (rd_val[31:16] !== 16'h5053 || rd_val[4] !== 1'b1 || rd_val[8] !== 1'b1 || rd_val[1] !== 1'b1) begin
            $display("FAIL [Mod5 STATUS] got=%h", rd_val);
            err_cnt = err_cnt + 1;
        end
        if (leds[7] !== 1'b1 || leds[4] !== 1'b1 || leds[3] !== 1'b1 || leds[2:0] !== 3'd3) begin
            $display("FAIL [Mod5 LEDs] got=%b", leds);
            err_cnt = err_cnt + 1;
        end

        // 2. Simulate 4-bit inference mismatch (AW-before-W skew)
        axi_write_skewed(6'h00, 32'h0000_00A0, 1); // expected_label=2, valid=1
        active_mode <= 1'b0; pred_class <= 3'd5; max_logit <= 8'sd6; cycle_count <= 32'd9312;
        done_pulse  <= 1'b1; @(posedge clk); done_pulse <= 1'b0; @(posedge clk); @(posedge clk);

        axi_read(6'h10, rd_val); if (rd_val !== 32'd2)     begin $display("FAIL tot=%0d", rd_val); err_cnt = err_cnt + 1; end
        axi_read(6'h14, rd_val); if (rd_val !== 32'd1)     begin $display("FAIL cor=%0d", rd_val); err_cnt = err_cnt + 1; end
        axi_read(6'h18, rd_val); if (rd_val !== 32'd9312)  begin $display("FAIL c4=%0d",  rd_val); err_cnt = err_cnt + 1; end
        axi_read(6'h1C, rd_val); if (rd_val !== 32'd18544) begin $display("FAIL c8=%0d",  rd_val); err_cnt = err_cnt + 1; end

        // 3. Clear stats via simultaneous AW+W
        axi_write_skewed(6'h00, 32'h0000_0008, 0);
        @(posedge clk);
        axi_read(6'h10, rd_val); if (rd_val !== 32'd0) begin $display("FAIL clr=%0d", rd_val); err_cnt = err_cnt + 1; end

        if (err_cnt == 0) begin
            $display("PASS: tb_mod5_axi_demo_if (AXI4-Lite skews, 0-DSP flag, 4b/8b telemetry, LEDs)");
            $finish;
        end else begin
            $display("FAIL: tb_mod5_axi_demo_if (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
