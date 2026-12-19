// Module 3: Dynamic Bit-Precision Controller & Layer/Tile Sequencer
// - Synchronizes slide switch SW0 (0 = 4-bit fast mode B=4, 1 = 8-bit high-accuracy mode B=8)
//   with a 2-FF metastability synchronizer, plus optional AXI4-Lite software override.
// - Sequences: IDLE -> PREFETCH -> COMPUTE -> POST -> POST_DRAIN across FC1 (4 tiles x 561)
//   and FC2 (1 tile x 64) -> DONE.
// - Cycle formula (first AXIS beat accepted -> done_pulse, zero-stall):
//   rx_handshake (562) + prefetch/post (80) + compute (ceil(N_out/16)*N_in*B = 2308*B)
//   = 19,106 cycles (8-bit W8A8) | 9,874 cycles (4-bit W4A4). Rerun-only = 2308*B + 80.

`timescale 1ns / 1ps

module precision_ctrl_fsm #(
    parameter integer N_IN_1      = 561,
    parameter integer N_OUT_1     = 64,
    parameter integer N_IN_2      = 64,
    parameter integer N_OUT_2     = 6,
    parameter integer PE_COUNT    = 16
) (
    input  wire        clk,
    input  wire        rst_n,

    // Mode & start controls
    input  wire        sw0_raw,           // Slide switch SW0: 0 = 4b, 1 = 8b
    input  wire        sw_override_en,
    input  wire        sw_override_mode,
    input  wire        rerun_pulse,       // Re-run on already-loaded input BRAM
    input  wire        axis_first_beat,   // First AXIS beat accepted (starts cycle_count & latches SW0)
    input  wire        rx_done,           // Pulsed by Module 1 when 561 features loaded

    // Handshake with Module 1 (serializer / BRAM)
    output reg         rx_active,
    output reg         active_mode,       // Latched for entire inference: 1=8b, 0=4b
    output reg         layer_sel,         // 0=FC1, 1=FC2
    output reg  [1:0]  tile_idx,          // 0..3 for FC1, 0 for FC2
    output reg  [9:0]  in_idx_next,       // Combinational lookahead BRAM read index
    output reg  [2:0]  plane_idx,         // 0..7 (8b) or 0..3 (4b)

    // Control to Module 2 (PE array)
    output reg         acc_clear,
    output reg         pe_en,
    output reg         sign_plane,

    // Control to Module 4 (post-processing + ArgMax)
    output reg         post_valid,
    output reg  [3:0]  post_idx,
    output reg         mode_latch_pulse,  // Pulses at inference start to clear ArgMax

    // Telemetry to Module 5 (AXI4-Lite & LEDs)
    output wire        sw0_live,
    output reg         busy,
    output reg         done_pulse,
    output reg  [31:0] cycle_count
);

    localparam [2:0] ST_IDLE       = 3'd0;
    localparam [2:0] ST_PREFETCH   = 3'd1;
    localparam [2:0] ST_COMPUTE    = 3'd2;
    localparam [2:0] ST_POST       = 3'd3;
    localparam [2:0] ST_POST_DRAIN = 3'd4;
    localparam [2:0] ST_DONE       = 3'd5;

    // 2-stage synchronizer for asynchronous slide switch SW0
    reg sw0_meta;
    reg sw0_sync;
    always @(posedge clk) begin
        if (!rst_n) begin
            sw0_meta <= 1'b1;
            sw0_sync <= 1'b1;
        end else begin
            sw0_meta <= sw0_raw;
            sw0_sync <= sw0_meta;
        end
    end
    assign sw0_live = sw0_sync;

    reg [2:0] state;
    reg [9:0] in_idx;
    reg       rx_started;

    localparam integer TILES_1_MAX_INT = (N_OUT_1 / PE_COUNT) - 1;
    localparam [1:0]   TILES_1_MAX     = TILES_1_MAX_INT[1:0];
    wire [2:0] max_plane   = active_mode ? 3'd7 : 3'd3;
    wire       last_plane  = (plane_idx == max_plane);
    wire [9:0] max_in_idx  = layer_sel ? (N_IN_2[9:0] - 10'd1) : (N_IN_1[9:0] - 10'd1);
    wire       last_in     = (in_idx == max_in_idx);
    wire [3:0] max_post    = layer_sel ? (N_OUT_2[3:0] - 4'd1) : (PE_COUNT[3:0] - 4'd1);

    // Combinational outputs for zero-bubble BRAM prefetch and PE control
    always @(*) begin
        rx_active        = (state == ST_IDLE);
        acc_clear        = (state == ST_PREFETCH);
        pe_en            = (state == ST_COMPUTE);
        // Signed two's-complement subtraction only on MSB plane of FC1 signed input
        sign_plane       = (state == ST_COMPUTE) && (!layer_sel) && last_plane;
        post_valid       = (state == ST_POST);
        busy             = (state != ST_IDLE) || rx_started;
        done_pulse       = (state == ST_DONE);
        // Latch/clear downstream telemetry at the exact start of inference
        mode_latch_pulse = (state == ST_IDLE) && (axis_first_beat || (!rx_started && rx_done) || rerun_pulse);

        if (state == ST_PREFETCH) begin
            in_idx_next = 10'd0;
        end else if (state == ST_COMPUTE) begin
            in_idx_next = (last_plane && !last_in) ? (in_idx + 10'd1) : in_idx;
        end else begin
            in_idx_next = 10'd0;
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            state       <= ST_IDLE;
            active_mode <= 1'b1;
            rx_started  <= 1'b0;
            layer_sel   <= 1'b0;
            tile_idx    <= 2'd0;
            in_idx      <= 10'd0;
            plane_idx   <= 3'd0;
            post_idx    <= 4'd0;
            cycle_count <= 32'd0;
        end else begin
            // Count every cycle from first accepted AXIS beat through ST_POST_DRAIN -> ST_DONE
            if (state == ST_PREFETCH || state == ST_COMPUTE ||
                state == ST_POST || state == ST_POST_DRAIN) begin
                cycle_count <= cycle_count + 32'd1;
            end

            case (state)
                ST_IDLE: begin
                    if (axis_first_beat) begin
                        // Mode is latched ONLY at inference start so mid-flight SW0 switches cannot corrupt results
                        active_mode <= sw_override_en ? sw_override_mode : sw0_sync;
                        rx_started  <= 1'b1;
                        cycle_count <= 32'd1;
                    end else if (rx_started && !rx_done) begin
                        cycle_count <= cycle_count + 32'd1;
                    end

                    if (rx_done || rerun_pulse) begin
                        if (!rx_started) begin
                            active_mode <= sw_override_en ? sw_override_mode : sw0_sync;
                            cycle_count <= 32'd0;
                        end else begin
                            cycle_count <= cycle_count + 32'd1;
                        end
                        rx_started  <= 1'b0;
                        layer_sel   <= 1'b0;
                        tile_idx    <= 2'd0;
                        in_idx      <= 10'd0;
                        plane_idx   <= 3'd0;
                        post_idx    <= 4'd0;
                        state       <= ST_PREFETCH;
                    end
                end

                ST_PREFETCH: begin
                    in_idx    <= 10'd0;
                    plane_idx <= 3'd0;
                    state     <= ST_COMPUTE;
                end

                ST_COMPUTE: begin
                    if (!last_plane) begin
                        plane_idx <= plane_idx + 3'd1;
                    end else begin
                        plane_idx <= 3'd0;
                        if (last_in) begin
                            post_idx <= 4'd0;
                            state    <= ST_POST;
                        end else begin
                            in_idx <= in_idx + 10'd1;
                        end
                    end
                end

                ST_POST: begin
                    if (post_idx == max_post) begin
                        state <= ST_POST_DRAIN;
                    end else begin
                        post_idx <= post_idx + 4'd1;
                    end
                end

                ST_POST_DRAIN: begin
                    in_idx    <= 10'd0;
                    plane_idx <= 3'd0;
                    post_idx  <= 4'd0;
                    if (!layer_sel) begin
                        if (tile_idx == TILES_1_MAX) begin
                            // All FC1 hidden neurons complete; proceed to FC2
                            layer_sel <= 1'b1;
                            tile_idx  <= 2'd0;
                            state     <= ST_PREFETCH;
                        end else begin
                            tile_idx <= tile_idx + 2'd1;
                            state    <= ST_PREFETCH;
                        end
                    end else begin
                        // FC2 complete and neuron 5 committed to ArgMax
                        state <= ST_DONE;
                    end
                end

                ST_DONE: begin
                    state <= ST_IDLE;
                end

                default: begin
                    state <= ST_IDLE;
                end
            endcase
        end
    end

endmodule
