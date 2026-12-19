// Module 1: Bit-Plane Serializer + Weight/Activation BRAM Controller
// - Receives 32-bit AXI4-Stream beats (4x 8-bit features/beat) with full TVALID/TREADY backpressure.
// - Stores input activations (561 x 8b) and post-ReLU hidden activations (64 x 8b).
// - Stores tiled 8-bit (2308 x 128b) and 4-bit (2308 x 64b) weights in Block RAM.
// - Reads each 16-weight word once per input i and holds it stable across all B bit-plane cycles.
// - Emits LSB-first bit x_bit_out = act[plane_idx] with zero hardware multipliers (*).

`timescale 1ns / 1ps

module bit_serial_serializer_bram #(
    parameter integer N_IN_1        = 561,
    parameter integer N_IN_2        = 64,
    parameter integer PE_COUNT      = 16,
    parameter integer W8_DEPTH      = 2308,
    parameter integer W4_DEPTH      = 2308,
    parameter         W8_INIT_FILE  = "weights_8b_tiled.mem",
    parameter         W4_INIT_FILE  = "weights_4b_tiled.mem"
) (
    input  wire                        clk,
    input  wire                        rst_n,

    // AXI4-Stream slave (32-bit beats packing 4x 8-bit features per beat, little-endian bytes)
    input  wire [31:0]                 s_axis_tdata,
    input  wire                        s_axis_tvalid,
    output wire                        s_axis_tready,
    input  wire                        s_axis_tlast,

    // Stream load control/status
    input  wire                        rx_active,
    output wire                        axis_first_beat, // Pulses when beat 0 is accepted
    output reg                         rx_done,
    output reg  [9:0]                  rx_byte_cnt,

    // Compute addressing & control from precision_ctrl_fsm
    input  wire                        mode_8b,      // 1 = 8-bit W8A8, 0 = 4-bit W4A4
    input  wire                        layer_sel,    // 0 = FC1, 1 = FC2
    input  wire [1:0]                  tile_idx,     // 0..3 for FC1, 0 for FC2
    input  wire [9:0]                  in_idx_next,  // Lookahead address for 1-cycle sync BRAM
    input  wire [2:0]                  plane_idx,    // Current bit-plane 0..7 (LSB first)

    // Hidden layer writeback from post_proc_argmax
    input  wire                        hid_wr_en,
    input  wire [5:0]                  hid_wr_addr,
    input  wire [7:0]                  hid_wr_data,

    // Outputs to bit_serial_pe_array
    output wire [PE_COUNT*8-1:0]       w_vec_out,
    output wire                        x_bit_out
);

    // Weight BRAMs: separated by precision to pack 4-bit weights tightly (64b vs 128b wide)
    (* ram_style = "block" *) reg [PE_COUNT*8-1:0] w8_mem [0:W8_DEPTH-1];
    (* ram_style = "block" *) reg [PE_COUNT*4-1:0] w4_mem [0:W4_DEPTH-1];

    // Activation memories: both input (561x8b) and post-ReLU hidden (64x8b) use Block RAM
    // (synchronous write + lookahead sync read avoids write/read collision across tiles)
    (* ram_style = "block" *) reg [7:0] act_in_mem  [0:N_IN_1-1];
    (* ram_style = "block" *) reg [7:0] act_hid_mem [0:N_IN_2-1];

    initial begin
        if (W8_INIT_FILE != "") begin
            $readmemh(W8_INIT_FILE, w8_mem);
        end
        if (W4_INIT_FILE != "") begin
            $readmemh(W4_INIT_FILE, w4_mem);
        end
    end

    // -------------------------------------------------------------------------
    // 1. AXI4-Stream 32b -> 8b byte unpacker with explicit backpressure
    // -------------------------------------------------------------------------
    reg [9:0]  rx_wr_addr;
    reg [23:0] unpack_buf;
    reg [1:0]  unpack_rem;

    // Only accept a new 32-bit beat when unpack buffer is empty and frame isn't complete
    assign s_axis_tready   = rx_active && (unpack_rem == 2'd0) && !rx_done && (rx_wr_addr < N_IN_1[9:0]);
    // Marks exact clock of first accepted AXIS beat so cycle counter captures full PL latency
    assign axis_first_beat = rx_active && (rx_wr_addr == 10'd0) && s_axis_tvalid && s_axis_tready;

    wire [9:0] rem_after_first = N_IN_1[9:0] - rx_wr_addr - 10'd1;

    always @(posedge clk) begin
        if (!rst_n) begin
            rx_wr_addr  <= 10'd0;
            unpack_buf  <= 24'd0;
            unpack_rem  <= 2'd0;
            rx_done     <= 1'b0;
            rx_byte_cnt <= 10'd0;
        end else if (!rx_active) begin
            rx_wr_addr  <= 10'd0;
            unpack_buf  <= 24'd0;
            unpack_rem  <= 2'd0;
            rx_done     <= 1'b0;
            rx_byte_cnt <= 10'd0;
        end else begin
            if (unpack_rem != 2'd0) begin
                // Drain remaining bytes from the latched 32-bit beat (TREADY held low)
                act_in_mem[rx_wr_addr] <= unpack_buf[7:0];
                unpack_buf             <= {8'd0, unpack_buf[23:8]};
                rx_wr_addr             <= rx_wr_addr + 10'd1;
                rx_byte_cnt            <= rx_byte_cnt + 10'd1;
                if (rx_wr_addr == (N_IN_1[9:0] - 10'd1)) begin
                    unpack_rem <= 2'd0;
                    rx_done    <= 1'b1;
                end else begin
                    unpack_rem <= unpack_rem - 2'd1;
                end
            end else if (s_axis_tvalid && s_axis_tready) begin
                act_in_mem[rx_wr_addr] <= s_axis_tdata[7:0];
                rx_wr_addr             <= rx_wr_addr + 10'd1;
                rx_byte_cnt            <= rx_byte_cnt + 10'd1;
                if (rem_after_first == 10'd0 || s_axis_tlast && (rem_after_first == 10'd0)) begin
                    unpack_rem <= 2'd0;
                    rx_done    <= 1'b1;
                end else if (s_axis_tlast && (rem_after_first < 10'd4)) begin
                    // Last beat may carry 1..3 valid trailing bytes
                    unpack_buf <= s_axis_tdata[31:8];
                    unpack_rem <= rem_after_first[1:0];
                end else begin
                    unpack_buf <= s_axis_tdata[31:8];
                    unpack_rem <= (rem_after_first >= 10'd3) ? 2'd3 : rem_after_first[1:0];
                end
            end
        end
    end

    // -------------------------------------------------------------------------
    // 2. Multiplier-free tile base address computation (tile * 561 via LUT mux)
    // -------------------------------------------------------------------------
    reg [11:0] w_base_addr;
    always @(*) begin
        if (layer_sel) begin
            // FC2 starts immediately after 4 * 561 = 2244 FC1 words
            w_base_addr = 12'd2244;
        end else begin
            case (tile_idx)
                2'd0:    w_base_addr = 12'd0;
                2'd1:    w_base_addr = 12'd561;
                2'd2:    w_base_addr = 12'd1122;
                default: w_base_addr = 12'd1683;
            endcase
        end
    end

    wire [11:0] w_rd_addr = w_base_addr + {2'd0, in_idx_next};

    // -------------------------------------------------------------------------
    // 3. Synchronous 1-cycle BRAM reads (held constant for B bit-plane cycles)
    // -------------------------------------------------------------------------
    reg [PE_COUNT*8-1:0] w8_rdata;
    reg [PE_COUNT*4-1:0] w4_rdata;
    reg [7:0]            act_in_rdata;
    reg [7:0]            act_hid_rdata;

    always @(posedge clk) begin
        w8_rdata     <= w8_mem[w_rd_addr];
        w4_rdata     <= w4_mem[w_rd_addr];
        act_in_rdata <= act_in_mem[in_idx_next];
        if (hid_wr_en) begin
            act_hid_mem[hid_wr_addr] <= hid_wr_data;
        end
        act_hid_rdata <= act_hid_mem[in_idx_next[5:0]];
    end

    // Sign-extend 4-bit weights to 8-bit lanes when mode_8b == 0
    genvar p;
    generate
        for (p = 0; p < PE_COUNT; p = p + 1) begin : gen_w_mux
            wire [3:0] w4_nibble = w4_rdata[p*4 +: 4];
            wire [7:0] w4_sext   = {{4{w4_nibble[3]}}, w4_nibble};
            assign w_vec_out[p*8 +: 8] = mode_8b ? w8_rdata[p*8 +: 8] : w4_sext;
        end
    endgenerate

    // LSB-first bit-plane selection on the active layer's activation word
    wire [7:0] act_word_curr = layer_sel ? act_hid_rdata : act_in_rdata;
    assign x_bit_out = act_word_curr[plane_idx];

endmodule
