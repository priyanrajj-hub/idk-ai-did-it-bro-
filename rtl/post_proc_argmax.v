// Module 4: Post-Processing (Bias Add, ReLU, Arithmetic Shift, Saturate) + Hardware ArgMax
// - Pipelined 2-stage datapath (Stage 1: 26b bias add, Stage 2: ReLU -> >>> shift -> saturate -> ArgMax/writeback)
//   for comfortable 100 MHz timing closure on Zynq-7000.
// - Zero '*' multipliers; uses (* use_dsp = "no" *) on the 27-bit signed bias adder.

`timescale 1ns / 1ps

(* use_dsp = "no" *)
module post_proc_argmax #(
    parameter integer PE_COUNT          = 16,
    parameter integer ACC_BITS          = 26,
    parameter         B8_INIT_FILE      = "biases_8b.mem",
    parameter         B4_INIT_FILE      = "biases_4b.mem",
    parameter         SHIFTS_INIT_FILE  = "shifts.mem"
) (
    input  wire                        clk,
    input  wire                        rst_n,

    // Control from precision_ctrl_fsm
    input  wire                        mode_latch_pulse,
    input  wire                        mode_8b,
    input  wire                        layer_sel,       // 0=FC1, 1=FC2
    input  wire [1:0]                  tile_idx,
    input  wire                        post_valid,
    input  wire [3:0]                  post_idx,

    // Accumulator bus from Module 2
    input  wire [PE_COUNT*ACC_BITS-1:0] acc_in,

    // Hidden layer writeback to Module 1
    output reg                         hid_wr_en,
    output reg  [5:0]                  hid_wr_addr,
    output reg  [7:0]                  hid_wr_data,

    // Classification result to Module 5
    output reg  [2:0]                  pred_class,
    output reg  signed [7:0]           max_logit,
    output wire [4:0]                  shift1_8b_cfg,
    output wire [4:0]                  shift2_8b_cfg,
    output wire [4:0]                  shift1_4b_cfg,
    output wire [4:0]                  shift2_4b_cfg
);

    // 80-entry bias ROMs (0..63 = FC1, 64..69 = FC2, 70..79 = 0 pad)
    reg signed [ACC_BITS-1:0] bias_8b_mem [0:79];
    reg signed [ACC_BITS-1:0] bias_4b_mem [0:79];
    reg [7:0] shifts_mem [0:3];

    initial begin
        if (B8_INIT_FILE != "") begin
            $readmemh(B8_INIT_FILE, bias_8b_mem);
        end
        if (B4_INIT_FILE != "") begin
            $readmemh(B4_INIT_FILE, bias_4b_mem);
        end
        if (SHIFTS_INIT_FILE != "") begin
            $readmemh(SHIFTS_INIT_FILE, shifts_mem);
        end
    end

    assign shift1_8b_cfg = shifts_mem[0][4:0];
    assign shift2_8b_cfg = shifts_mem[1][4:0];
    assign shift1_4b_cfg = shifts_mem[2][4:0];
    assign shift2_4b_cfg = shifts_mem[3][4:0];

    // Stage 1: explicit 16:1 mux (no '*' indexing) + add 26-bit signed bias
    reg signed [ACC_BITS-1:0] acc_sel;
    always @(*) begin
        case (post_idx)
            4'd0:    acc_sel = $signed(acc_in[0*ACC_BITS  +: ACC_BITS]);
            4'd1:    acc_sel = $signed(acc_in[1*ACC_BITS  +: ACC_BITS]);
            4'd2:    acc_sel = $signed(acc_in[2*ACC_BITS  +: ACC_BITS]);
            4'd3:    acc_sel = $signed(acc_in[3*ACC_BITS  +: ACC_BITS]);
            4'd4:    acc_sel = $signed(acc_in[4*ACC_BITS  +: ACC_BITS]);
            4'd5:    acc_sel = $signed(acc_in[5*ACC_BITS  +: ACC_BITS]);
            4'd6:    acc_sel = $signed(acc_in[6*ACC_BITS  +: ACC_BITS]);
            4'd7:    acc_sel = $signed(acc_in[7*ACC_BITS  +: ACC_BITS]);
            4'd8:    acc_sel = $signed(acc_in[8*ACC_BITS  +: ACC_BITS]);
            4'd9:    acc_sel = $signed(acc_in[9*ACC_BITS  +: ACC_BITS]);
            4'd10:   acc_sel = $signed(acc_in[10*ACC_BITS +: ACC_BITS]);
            4'd11:   acc_sel = $signed(acc_in[11*ACC_BITS +: ACC_BITS]);
            4'd12:   acc_sel = $signed(acc_in[12*ACC_BITS +: ACC_BITS]);
            4'd13:   acc_sel = $signed(acc_in[13*ACC_BITS +: ACC_BITS]);
            4'd14:   acc_sel = $signed(acc_in[14*ACC_BITS +: ACC_BITS]);
            default: acc_sel = $signed(acc_in[15*ACC_BITS +: ACC_BITS]);
        endcase
    end
    wire [6:0] bias_addr = layer_sel ? (7'd64 + {3'd0, post_idx}) : {1'b0, tile_idx, post_idx};
    wire signed [ACC_BITS-1:0] bias_sel = mode_8b ? bias_8b_mem[bias_addr] : bias_4b_mem[bias_addr];

    (* use_dsp = "no" *) wire signed [ACC_BITS:0] sum_wide =
        $signed({acc_sel[ACC_BITS-1], acc_sel}) + $signed({bias_sel[ACC_BITS-1], bias_sel});

    reg signed [ACC_BITS:0] sum_reg;
    reg [3:0]               post_idx_d1;
    reg [1:0]               tile_idx_d1;
    reg                     layer_d1;
    reg                     s1_valid;

    always @(posedge clk) begin
        if (!rst_n) begin
            sum_reg     <= {(ACC_BITS+1){1'b0}};
            post_idx_d1 <= 4'd0;
            tile_idx_d1 <= 2'd0;
            layer_d1    <= 1'b0;
            s1_valid    <= 1'b0;
        end else begin
            s1_valid <= post_valid;
            if (post_valid) begin
                sum_reg     <= sum_wide;
                post_idx_d1 <= post_idx;
                tile_idx_d1 <= tile_idx;
                layer_d1    <= layer_sel;
            end
        end
    end

    // Stage 2: ReLU (FC1 only) -> arithmetic right shift -> saturate -> writeback or ArgMax
    wire signed [ACC_BITS:0] relu_val =
        (!layer_d1 && sum_reg[ACC_BITS]) ? {(ACC_BITS+1){1'b0}} : sum_reg;

    wire [4:0] shift_amt = mode_8b
        ? (layer_d1 ? shifts_mem[1][4:0] : shifts_mem[0][4:0])
        : (layer_d1 ? shifts_mem[3][4:0] : shifts_mem[2][4:0]);

    wire signed [ACC_BITS:0] shifted = $signed(relu_val) >>> shift_amt;

    reg [7:0] h_sat;
    reg signed [7:0] logit_sat;

    always @(*) begin
        // FC1 unsigned saturation: [0, 255] in 8b mode, [0, 15] in 4b mode
        if (shifted[ACC_BITS]) begin
            h_sat = 8'd0;
        end else if (mode_8b) begin
            h_sat = (shifted > 27'sd255) ? 8'd255 : shifted[7:0];
        end else begin
            h_sat = (shifted > 27'sd15) ? 8'd15 : shifted[7:0];
        end

        // FC2 signed saturation: [-128, 127] in 8b mode, [-8, 7] in 4b mode
        if (mode_8b) begin
            if ($signed(shifted) > 27'sd127)
                logit_sat = 8'sd127;
            else if ($signed(shifted) < -27'sd128)
                logit_sat = -8'sd128;
            else
                logit_sat = shifted[7:0];
        end else begin
            if ($signed(shifted) > 27'sd7)
                logit_sat = 8'sd7;
            else if ($signed(shifted) < -27'sd8)
                logit_sat = -8'sd8;
            else
                logit_sat = shifted[7:0];
        end
    end

    always @(posedge clk) begin
        if (!rst_n) begin
            hid_wr_en   <= 1'b0;
            hid_wr_addr <= 6'd0;
            hid_wr_data <= 8'd0;
            pred_class  <= 3'd0;
            max_logit   <= -8'sd128;
        end else begin
            hid_wr_en <= 1'b0;
            if (mode_latch_pulse) begin
                max_logit  <= -8'sd128;
                pred_class <= 3'd0;
            end
            if (s1_valid) begin
                if (!layer_d1) begin
                    hid_wr_en   <= 1'b1;
                    hid_wr_addr <= {tile_idx_d1, post_idx_d1};
                    hid_wr_data <= h_sat;
                end else begin
                    // Deterministic ArgMax: strict '>' keeps lowest index on exact ties
                    if (post_idx_d1 == 4'd0) begin
                        max_logit  <= logit_sat;
                        pred_class <= 3'd0;
                    end else if ($signed(logit_sat) > $signed(max_logit)) begin
                        max_logit  <= logit_sat;
                        pred_class <= post_idx_d1[2:0];
                    end
                end
            end
        end
    end

endmodule
