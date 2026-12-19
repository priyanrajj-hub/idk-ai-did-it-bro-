// Module 5: Live Demo AXI4-Lite Slave Register File & ZedBoard LED Interface
// Register Map (32-bit word aligned):
//   0x00 CTRL          (RW): [0]=rerun_pulse, [1]=sw_override_en, [2]=sw_override_mode,
//                            [3]=clr_stats_pulse, [6:4]=expected_label, [7]=expected_valid
//   0x04 STATUS        (RO): [0]=busy, [1]=done_sticky, [2]=active_mode, [3]=sw0_live,
//                            [4]=dsp48_zero_flag(1), [7:5]=pred_class, [8]=match_flag, [31:16]=16'h5053
//   0x08 PREDICTION    (RO): [2:0]=pred_class, [6:4]=expected_label, [7]=match_flag,
//                            [15:8]=max_logit, [16]=active_mode
//   0x0C CYCLE_COUNT   (RO): latest inference cycle count
//   0x10 TOTAL_COUNT   (RO): total completed inferences
//   0x14 CORRECT_COUNT (RO): total correct inferences (when expected_valid=1)
//   0x18 CYCLE_4B_LAST (RO): most recent 4-bit mode cycle count
//   0x1C CYCLE_8B_LAST (RO): most recent 8-bit mode cycle count
//   0x20 CONFIG_META   (RO): {2'd0, shift2_4b, shift1_4b, shift2_8b, shift1_8b, 10'd16}

`timescale 1ns / 1ps

module axi_demo_if #(
    parameter integer C_S_AXI_ADDR_WIDTH = 6,
    parameter integer C_S_AXI_DATA_WIDTH = 32
) (
    input  wire                          clk,
    input  wire                          rst_n,

    // AXI4-Lite Slave Interface
    input  wire [C_S_AXI_ADDR_WIDTH-1:0] s_axi_awaddr,
    input  wire                          s_axi_awvalid,
    output reg                           s_axi_awready,
    input  wire [C_S_AXI_DATA_WIDTH-1:0] s_axi_wdata,
    input  wire [3:0]                    s_axi_wstrb,
    input  wire                          s_axi_wvalid,
    output reg                           s_axi_wready,
    output reg  [1:0]                    s_axi_bresp,
    output reg                           s_axi_bvalid,
    input  wire                          s_axi_bready,

    input  wire [C_S_AXI_ADDR_WIDTH-1:0] s_axi_araddr,
    input  wire                          s_axi_arvalid,
    output reg                           s_axi_arready,
    output reg  [C_S_AXI_DATA_WIDTH-1:0] s_axi_rdata,
    output reg  [1:0]                    s_axi_rresp,
    output reg                           s_axi_rvalid,
    input  wire                          s_axi_rready,

    // Controls to FSM
    output reg                           sw_override_en,
    output reg                           sw_override_mode,
    output reg                           rerun_pulse,

    // Telemetry from FSM & Post-Proc
    input  wire                          busy,
    input  wire                          done_pulse,
    input  wire                          mode_latch_pulse,
    input  wire                          active_mode,
    input  wire                          sw0_live,
    input  wire [2:0]                    pred_class,
    input  wire signed [7:0]             max_logit,
    input  wire [31:0]                   cycle_count,
    input  wire [4:0]                    shift1_8b_cfg,
    input  wire [4:0]                    shift2_8b_cfg,
    input  wire [4:0]                    shift1_4b_cfg,
    input  wire [4:0]                    shift2_4b_cfg,
    input  wire [9:0]                    rx_byte_cnt,

    // ZedBoard LEDs
    output wire [7:0]                    leds
);

    reg        done_sticky;
    reg [2:0]  expected_label;
    reg        expected_valid;
    reg        match_flag;
    reg [31:0] total_count;
    reg [31:0] correct_count;
    reg [31:0] cycle_last;
    reg [31:0] cycle_4b_last;
    reg [31:0] cycle_8b_last;
    reg        done_toggle;

    // AXI4-Lite write channel state (word-addressed, ignores byte offset [1:0])
    reg        aw_latched;
    reg        w_latched;
    reg [3:0]  aw_word_reg;
    reg [7:0]  w_byte0_reg;
    reg        w_strb0_reg;
    wire       _unused_axi_bits = &{1'b0, s_axi_wstrb[3:1], s_axi_awaddr[1:0], s_axi_araddr[1:0], s_axi_wdata[31:8]};

    wire       wr_commit = aw_latched && w_latched && !s_axi_bvalid;

    always @(posedge clk) begin
        if (!rst_n) begin
            s_axi_awready    <= 1'b0;
            s_axi_wready     <= 1'b0;
            s_axi_bvalid     <= 1'b0;
            s_axi_bresp      <= 2'b00;
            s_axi_arready    <= 1'b0;
            s_axi_rvalid     <= 1'b0;
            s_axi_rresp      <= 2'b00;
            s_axi_rdata      <= 32'd0;
            aw_latched       <= 1'b0;
            w_latched        <= 1'b0;
            aw_word_reg      <= 4'd0;
            w_byte0_reg      <= 8'd0;
            w_strb0_reg      <= 1'b0;
            sw_override_en   <= 1'b0;
            sw_override_mode <= 1'b0;
            rerun_pulse      <= 1'b0;
            expected_label   <= 3'd0;
            expected_valid   <= 1'b0;
            done_sticky      <= 1'b0;
            match_flag       <= 1'b0;
            total_count      <= 32'd0;
            correct_count    <= 32'd0;
            cycle_last       <= 32'd0;
            cycle_4b_last    <= 32'd0;
            cycle_8b_last    <= 32'd0;
            done_toggle      <= 1'b0;
        end else begin
            rerun_pulse <= 1'b0;

            // Write address & data handshake (supports simultaneous or skewed AW/W)
            s_axi_awready <= !aw_latched && s_axi_awvalid && !s_axi_bvalid;
            if (s_axi_awready && s_axi_awvalid) begin
                aw_latched  <= 1'b1;
                aw_word_reg <= s_axi_awaddr[5:2];
            end

            s_axi_wready <= !w_latched && s_axi_wvalid && !s_axi_bvalid;
            if (s_axi_wready && s_axi_wvalid) begin
                w_latched   <= 1'b1;
                w_byte0_reg <= s_axi_wdata[7:0];
                w_strb0_reg <= s_axi_wstrb[0];
            end

            if (wr_commit) begin
                s_axi_bvalid <= 1'b1;
                s_axi_bresp  <= 2'b00;
                aw_latched   <= 1'b0;
                w_latched    <= 1'b0;
                if (aw_word_reg == 4'h0) begin
                    if (w_strb0_reg) begin
                        rerun_pulse      <= w_byte0_reg[0];
                        sw_override_en   <= w_byte0_reg[1];
                        sw_override_mode <= w_byte0_reg[2];
                        if (w_byte0_reg[3]) begin
                            total_count   <= 32'd0;
                            correct_count <= 32'd0;
                            cycle_last    <= 32'd0;
                            cycle_4b_last <= 32'd0;
                            cycle_8b_last <= 32'd0;
                            match_flag    <= 1'b0;
                        end
                        expected_label <= w_byte0_reg[6:4];
                        expected_valid <= w_byte0_reg[7];
                        done_sticky    <= 1'b0;
                    end
                end
            end else if (s_axi_bvalid && s_axi_bready) begin
                s_axi_bvalid <= 1'b0;
            end

            // Telemetry tracking
            if (mode_latch_pulse) begin
                done_sticky <= 1'b0;
            end

            if (done_pulse) begin
                done_sticky <= 1'b1;
                done_toggle <= ~done_toggle;
                cycle_last  <= cycle_count;
                total_count <= total_count + 32'd1;
                if (active_mode) begin
                    cycle_8b_last <= cycle_count;
                end else begin
                    cycle_4b_last <= cycle_count;
                end
                if (expected_valid && (pred_class == expected_label)) begin
                    match_flag    <= 1'b1;
                    correct_count <= correct_count + 32'd1;
                end else begin
                    match_flag    <= 1'b0;
                end
            end

            // AXI4-Lite read channel
            s_axi_arready <= !s_axi_rvalid && s_axi_arvalid && !s_axi_arready;
            if (s_axi_arready && s_axi_arvalid) begin
                s_axi_rvalid <= 1'b1;
                s_axi_rresp  <= 2'b00;
                case (s_axi_araddr[5:2])
                    4'h0: s_axi_rdata <= {24'd0, expected_valid, expected_label, 1'b0,
                                          sw_override_mode, sw_override_en, 1'b0};
                    4'h1: s_axi_rdata <= {16'h5053, 7'd0, match_flag, pred_class,
                                          1'b1, sw0_live, active_mode, done_sticky, busy};
                    4'h2: s_axi_rdata <= {15'd0, active_mode, max_logit, match_flag,
                                          expected_label, 1'b0, pred_class};
                    4'h3: s_axi_rdata <= cycle_last;
                    4'h4: s_axi_rdata <= total_count;
                    4'h5: s_axi_rdata <= correct_count;
                    4'h6: s_axi_rdata <= cycle_4b_last;
                    4'h7: s_axi_rdata <= cycle_8b_last;
                    4'h8: s_axi_rdata <= {2'd0, shift2_4b_cfg, shift1_4b_cfg,
                                          shift2_8b_cfg, shift1_8b_cfg, rx_byte_cnt};
                    default: s_axi_rdata <= 32'hDEAD_BEEF;
                endcase
            end else if (s_axi_rvalid && s_axi_rready) begin
                s_axi_rvalid <= 1'b0;
            end
        end
    end

    // ZedBoard LED mapping: [2:0]=class, [3]=mode(8b=1), [4]=match, [5]=busy, [6]=done_tgl, [7]=0-DSP48 OK
    assign leds = {1'b1, done_toggle, busy, match_flag, active_mode, pred_class};

endmodule
