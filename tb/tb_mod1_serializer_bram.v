// Self-Checking Testbench for Module 1: bit_serial_serializer_bram
// Uses race-free nonblocking stimulus (<= on posedge clk).

`timescale 1ns / 1ps

module tb_mod1_serializer_bram;

    reg          clk;
    reg          rst_n;
    reg  [31:0]  s_axis_tdata;
    reg          s_axis_tvalid;
    wire         s_axis_tready;
    reg          s_axis_tlast;
    reg          rx_active;
    wire         axis_first_beat;
    wire         rx_done;
    wire [9:0]   rx_byte_cnt;
    reg          mode_8b;
    reg          layer_sel;
    reg  [1:0]   tile_idx;
    reg  [9:0]   in_idx_next;
    reg  [2:0]   plane_idx;
    reg          hid_wr_en;
    reg  [5:0]   hid_wr_addr;
    reg  [7:0]   hid_wr_data;
    wire [127:0] w_vec_out;
    wire         x_bit_out;

    bit_serial_serializer_bram #(
        .W8_INIT_FILE ("golden/vectors/weights_8b_tiled.mem"),
        .W4_INIT_FILE ("golden/vectors/weights_4b_tiled.mem")
    ) dut (
        .clk           (clk),
        .rst_n         (rst_n),
        .s_axis_tdata  (s_axis_tdata),
        .s_axis_tvalid (s_axis_tvalid),
        .s_axis_tready (s_axis_tready),
        .s_axis_tlast  (s_axis_tlast),
        .rx_active       (rx_active),
        .axis_first_beat (axis_first_beat),
        .rx_done         (rx_done),
        .rx_byte_cnt   (rx_byte_cnt),
        .mode_8b       (mode_8b),
        .layer_sel     (layer_sel),
        .tile_idx      (tile_idx),
        .in_idx_next   (in_idx_next),
        .plane_idx     (plane_idx),
        .hid_wr_en     (hid_wr_en),
        .hid_wr_addr   (hid_wr_addr),
        .hid_wr_data   (hid_wr_data),
        .w_vec_out     (w_vec_out),
        .x_bit_out     (x_bit_out)
    );

    reg [127:0] gold_w8 [0:2307];
    reg [63:0]  gold_w4 [0:2307];
    reg [7:0]   gold_x8 [0:2947*561-1];
    reg [7:0]   gold_x4 [0:2947*561-1];

    initial clk = 1'b0;
    always #5 clk = ~clk;

    integer err_cnt;
    integer i, b, t, beat, idx;
    integer first_beat_cnt;
    reg [127:0] exp_w128;
    reg [31:0]  beat_word;
    reg         saw_backpressure;
    reg         saw_tvalid_gap_when_ready;

    task automatic stream_vector_with_stalls(input integer vec_offset, input integer use_4b);
        integer k, stall_cyc;
        begin
            rx_active <= 1'b1;
            @(posedge clk);
            saw_backpressure          = 1'b0;
            saw_tvalid_gap_when_ready = 1'b0;
            first_beat_cnt            = 0;
            for (beat = 0; beat < 141; beat = beat + 1) begin
                k = beat * 4;
                if (beat < 140) begin
                    if (use_4b) begin
                        beat_word = {gold_x4[vec_offset + k + 3], gold_x4[vec_offset + k + 2],
                                     gold_x4[vec_offset + k + 1], gold_x4[vec_offset + k + 0]};
                    end else begin
                        beat_word = {gold_x8[vec_offset + k + 3], gold_x8[vec_offset + k + 2],
                                     gold_x8[vec_offset + k + 1], gold_x8[vec_offset + k + 0]};
                    end
                end else begin
                    beat_word = use_4b ? {24'd0, gold_x4[vec_offset + 560]} : {24'd0, gold_x8[vec_offset + 560]};
                end

                // Inject multi-cycle (>3 cyc) TVALID stall every 9th beat so TVALID drops while TREADY==1
                if ((beat % 9) == 2) begin
                    s_axis_tvalid <= 1'b0;
                    repeat (5) begin
                        @(posedge clk);
                        if (s_axis_tready && !s_axis_tvalid) saw_tvalid_gap_when_ready = 1'b1;
                    end
                end

                s_axis_tdata  <= beat_word;
                s_axis_tvalid <= 1'b1;
                s_axis_tlast  <= (beat == 140);

                @(posedge clk);
                while (!s_axis_tready) begin
                    saw_backpressure = 1'b1;
                    @(posedge clk);
                end
                if (axis_first_beat) first_beat_cnt = first_beat_cnt + 1;
                s_axis_tvalid <= 1'b0;
                s_axis_tlast  <= 1'b0;
                // Observe TREADY drop on next cycle during byte unpacking
                if (beat < 140) begin
                    @(posedge clk);
                    if (!s_axis_tready) saw_backpressure = 1'b1;
                end
            end

            stall_cyc = 0;
            while (!rx_done && stall_cyc < 20) begin
                @(posedge clk);
                stall_cyc = stall_cyc + 1;
            end
            if (first_beat_cnt !== 1) begin
                $display("FAIL [Mod1]: expected axis_first_beat count==1, got %0d", first_beat_cnt);
                err_cnt = err_cnt + 1;
            end
            if (!saw_tvalid_gap_when_ready) begin
                $display("FAIL [Mod1]: did not observe TVALID gap while TREADY==1!");
                err_cnt = err_cnt + 1;
            end
            if (!rx_done || rx_byte_cnt !== 10'd561) begin
                $display("FAIL [Mod1]: rx_done=%b rx_byte_cnt=%0d", rx_done, rx_byte_cnt);
                err_cnt = err_cnt + 1;
            end
            if (!saw_backpressure) begin
                $display("FAIL [Mod1]: expected TREADY backpressure during 32->8 unpack!");
                err_cnt = err_cnt + 1;
            end
            rx_active <= 1'b0;
            @(posedge clk);
        end
    endtask

    initial begin
        $dumpfile("tb/build/tb_mod1.vcd");
        $dumpvars(0, tb_mod1_serializer_bram);

        $readmemh("golden/vectors/weights_8b_tiled.mem", gold_w8);
        $readmemh("golden/vectors/weights_4b_tiled.mem", gold_w4);
        $readmemh("golden/vectors/test_x_8b_all.mem", gold_x8);
        $readmemh("golden/vectors/test_x_4b_all.mem", gold_x4);

        err_cnt      = 0;
        rst_n        <= 1'b0;
        s_axis_tdata <= 32'd0;
        s_axis_tvalid<= 1'b0;
        s_axis_tlast <= 1'b0;
        rx_active    <= 1'b0;
        mode_8b      <= 1'b1;
        layer_sel    <= 1'b0;
        tile_idx     <= 2'd0;
        in_idx_next  <= 10'd0;
        plane_idx    <= 3'd0;
        hid_wr_en    <= 1'b0;
        hid_wr_addr  <= 6'd0;
        hid_wr_data  <= 8'd0;

        repeat (4) @(posedge clk);
        rst_n <= 1'b1;
        @(posedge clk);

        // Test 1: 8-bit mode AXI-Stream load with stalls + verify all FC1 tiles
        stream_vector_with_stalls(0, 0);
        mode_8b     <= 1'b1;
        layer_sel   <= 1'b0;
        for (t = 0; t < 4; t = t + 1) begin
            tile_idx    <= t[1:0];
            in_idx_next <= 10'd0;
            @(posedge clk); // address registered in BRAM at next posedge
            @(posedge clk); // BRAM outputs valid now
            for (i = 0; i < 561; i = i + 1) begin
                for (b = 0; b < 8; b = b + 1) begin
                    plane_idx   <= b[2:0];
                    in_idx_next <= (b == 7 && i < 560) ? (i + 1) : i;
                    @(posedge clk);
                    if (w_vec_out !== gold_w8[t*561 + i]) begin
                        $display("FAIL [Mod1 8b W] tile=%0d i=%0d got=%h exp=%h", t, i, w_vec_out, gold_w8[t*561 + i]);
                        err_cnt = err_cnt + 1;
                    end
                    if (x_bit_out !== gold_x8[i][b]) begin
                        $display("FAIL [Mod1 8b X] i=%0d b=%0d got=%b exp=%b", i, b, x_bit_out, gold_x8[i][b]);
                        err_cnt = err_cnt + 1;
                    end
                end
            end
        end

        // Test 2: Write hidden RAM and check FC2 in 4-bit mode
        stream_vector_with_stalls(561, 1);
        for (i = 0; i < 64; i = i + 1) begin
            hid_wr_en   <= 1'b1;
            hid_wr_addr <= i[5:0];
            hid_wr_data <= (i & 8'h0F);
            @(posedge clk);
        end
        hid_wr_en   <= 1'b0;
        mode_8b     <= 1'b0;
        layer_sel   <= 1'b1;
        tile_idx    <= 2'd0;
        in_idx_next <= 10'd0;
        @(posedge clk);
        @(posedge clk);
        for (i = 0; i < 64; i = i + 1) begin
            for (b = 0; b < 4; b = b + 1) begin
                plane_idx   <= b[2:0];
                in_idx_next <= (b == 3 && i < 63) ? (i + 1) : i;
                @(posedge clk);
                for (idx = 0; idx < 16; idx = idx + 1) begin
                    exp_w128[idx*8 +: 8] = {{4{gold_w4[2244 + i][idx*4 + 3]}}, gold_w4[2244 + i][idx*4 +: 4]};
                end
                if (w_vec_out !== exp_w128) begin
                    $display("FAIL [Mod1 4b W] i=%0d got=%h exp=%h", i, w_vec_out, exp_w128);
                    err_cnt = err_cnt + 1;
                end
                if (x_bit_out !== (((i & 4'hF) >> b) & 1'b1)) begin
                    $display("FAIL [Mod1 4b H] i=%0d b=%0d got=%b", i, b, x_bit_out);
                    err_cnt = err_cnt + 1;
                end
            end
        end

        if (err_cnt == 0) begin
            $display("PASS: tb_mod1_serializer_bram (AXI-Stream stalls, TREADY backpressure, 8b/4b weights & planes)");
            $finish;
        end else begin
            $display("FAIL: tb_mod1_serializer_bram (%0d errors)", err_cnt);
            $fatal(1);
        end
    end

endmodule
