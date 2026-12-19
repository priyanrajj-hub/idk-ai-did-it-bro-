// Top-Level Wrapper: PS 4 MAC-Free Bit-Serial Neural Computation Engine
// Instantiates all 5 mandatory PL modules under a single 100 MHz clock domain (clk / rst_n)
// and exposes standard AXI4-Stream Slave (from AXI-DMA) + AXI4-Lite Slave (from Zynq PS GP0)
// plus ZedBoard SW0 slide switch and LD[7:0] LEDs.

`timescale 1ns / 1ps

(* use_dsp = "no" *)
module ps4_bitserial_top #(
    parameter integer N_IN_1             = 561,
    parameter integer N_OUT_1            = 64,
    parameter integer N_IN_2             = 64,
    parameter integer N_OUT_2            = 6,
    parameter integer PE_COUNT           = 16,
    parameter integer ACC_BITS           = 26,
    parameter integer C_S_AXI_ADDR_WIDTH = 6,
    parameter integer C_S_AXI_DATA_WIDTH = 32,
    parameter         W8_INIT_FILE       = "weights_8b_tiled.mem",
    parameter         W4_INIT_FILE       = "weights_4b_tiled.mem",
    parameter         B8_INIT_FILE       = "biases_8b.mem",
    parameter         B4_INIT_FILE       = "biases_4b.mem",
    parameter         SHIFTS_INIT_FILE   = "shifts.mem"
) (
    input  wire                          clk,
    input  wire                          rst_n,

    // ZedBoard slide switch SW0 (0 = 4-bit fast mode, 1 = 8-bit high-accuracy mode)
    input  wire                          sw0,

    // AXI4-Stream Slave (32-bit, from AXI-DMA MM2S)
    input  wire [31:0]                   s_axis_tdata,
    input  wire                          s_axis_tvalid,
    output wire                          s_axis_tready,
    input  wire                          s_axis_tlast,

    // AXI4-Lite Slave (from Zynq PS M_AXI_GP0)
    input  wire [C_S_AXI_ADDR_WIDTH-1:0] s_axi_awaddr,
    input  wire                          s_axi_awvalid,
    output wire                          s_axi_awready,
    input  wire [C_S_AXI_DATA_WIDTH-1:0] s_axi_wdata,
    input  wire [3:0]                    s_axi_wstrb,
    input  wire                          s_axi_wvalid,
    output wire                          s_axi_wready,
    output wire [1:0]                    s_axi_bresp,
    output wire                          s_axi_bvalid,
    input  wire                          s_axi_bready,
    input  wire [C_S_AXI_ADDR_WIDTH-1:0] s_axi_araddr,
    input  wire                          s_axi_arvalid,
    output wire                          s_axi_arready,
    output wire [C_S_AXI_DATA_WIDTH-1:0] s_axi_rdata,
    output wire [1:0]                    s_axi_rresp,
    output wire                          s_axi_rvalid,
    input  wire                          s_axi_rready,

    // ZedBoard LEDs LD[7:0]
    output wire [7:0]                    leds
);

    wire        rx_active;
    wire        axis_first_beat;
    wire        rx_done;
    wire [9:0]  rx_byte_cnt;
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
    wire        sw_override_en;
    wire        sw_override_mode;
    wire        rerun_pulse;
    wire        sw0_live;
    wire        busy;
    wire        done_pulse;
    wire [31:0] cycle_count;

    wire [PE_COUNT*8-1:0]        w_vec;
    wire                         x_bit;
    wire [PE_COUNT*ACC_BITS-1:0] acc_bus;
    wire                         hid_wr_en;
    wire [5:0]                   hid_wr_addr;
    wire [7:0]                   hid_wr_data;
    wire [2:0]                   pred_class;
    wire signed [7:0]            max_logit;
    wire [4:0]                   shift1_8b_cfg;
    wire [4:0]                   shift2_8b_cfg;
    wire [4:0]                   shift1_4b_cfg;
    wire [4:0]                   shift2_4b_cfg;

    // 1. Bit-plane serializer & BRAM controller
    bit_serial_serializer_bram #(
        .N_IN_1       (N_IN_1),
        .N_IN_2       (N_IN_2),
        .PE_COUNT     (PE_COUNT),
        .W8_INIT_FILE (W8_INIT_FILE),
        .W4_INIT_FILE (W4_INIT_FILE)
    ) u_serializer_bram (
        .clk          (clk),
        .rst_n        (rst_n),
        .s_axis_tdata (s_axis_tdata),
        .s_axis_tvalid(s_axis_tvalid),
        .s_axis_tready(s_axis_tready),
        .s_axis_tlast (s_axis_tlast),
        .rx_active       (rx_active),
        .axis_first_beat (axis_first_beat),
        .rx_done         (rx_done),
        .rx_byte_cnt  (rx_byte_cnt),
        .mode_8b      (active_mode),
        .layer_sel    (layer_sel),
        .tile_idx     (tile_idx),
        .in_idx_next  (in_idx_next),
        .plane_idx    (plane_idx),
        .hid_wr_en    (hid_wr_en),
        .hid_wr_addr  (hid_wr_addr),
        .hid_wr_data  (hid_wr_data),
        .w_vec_out    (w_vec),
        .x_bit_out    (x_bit)
    );

    // 2. MAC-free bit-serial PE array (16 PEs, 26-bit accumulators, 0 DSP48)
    bit_serial_pe_array #(
        .PE_COUNT (PE_COUNT),
        .W_BITS   (8),
        .ACC_BITS (ACC_BITS)
    ) u_pe_array (
        .clk        (clk),
        .rst_n      (rst_n),
        .acc_clear  (acc_clear),
        .pe_en      (pe_en),
        .plane_idx  (plane_idx),
        .sign_plane (sign_plane),
        .x_bit      (x_bit),
        .w_vec_in   (w_vec),
        .acc_out    (acc_bus)
    );

    // 3. Dynamic precision controller & sequencer
    precision_ctrl_fsm #(
        .N_IN_1   (N_IN_1),
        .N_OUT_1  (N_OUT_1),
        .N_IN_2   (N_IN_2),
        .N_OUT_2  (N_OUT_2),
        .PE_COUNT (PE_COUNT)
    ) u_ctrl_fsm (
        .clk              (clk),
        .rst_n            (rst_n),
        .sw0_raw          (sw0),
        .sw_override_en   (sw_override_en),
        .sw_override_mode (sw_override_mode),
        .rerun_pulse      (rerun_pulse),
        .axis_first_beat  (axis_first_beat),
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

    // 4. Post-processing (bias, ReLU, shift, saturate) & ArgMax
    post_proc_argmax #(
        .PE_COUNT         (PE_COUNT),
        .ACC_BITS         (ACC_BITS),
        .B8_INIT_FILE     (B8_INIT_FILE),
        .B4_INIT_FILE     (B4_INIT_FILE),
        .SHIFTS_INIT_FILE (SHIFTS_INIT_FILE)
    ) u_post_proc (
        .clk              (clk),
        .rst_n            (rst_n),
        .mode_latch_pulse (mode_latch_pulse),
        .mode_8b          (active_mode),
        .layer_sel        (layer_sel),
        .tile_idx         (tile_idx),
        .post_valid       (post_valid),
        .post_idx         (post_idx),
        .acc_in           (acc_bus),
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

    // 5. Live demo AXI4-Lite & LED interface
    axi_demo_if #(
        .C_S_AXI_ADDR_WIDTH (C_S_AXI_ADDR_WIDTH),
        .C_S_AXI_DATA_WIDTH (C_S_AXI_DATA_WIDTH)
    ) u_axi_demo_if (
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
        .shift1_8b_cfg    (shift1_8b_cfg),
        .shift2_8b_cfg    (shift2_8b_cfg),
        .shift1_4b_cfg    (shift1_4b_cfg),
        .shift2_4b_cfg    (shift2_4b_cfg),
        .rx_byte_cnt      (rx_byte_cnt),
        .leds             (leds)
    );

endmodule
