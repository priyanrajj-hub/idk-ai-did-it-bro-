// Reference Conventional Parallel MAC Baseline (FOR AREA/POWER COMPARISON ONLY — NOT IN BITSTREAM)
// Implements the identical P=16 PE array using conventional 8b x 8b parallel multipliers (*)
// so Vivado & Yosys can report LUT/FF/DSP/power side-by-side against our MAC-free bit-serial core.

`timescale 1ns / 1ps

module mac_baseline_ref #(
    parameter integer PE_COUNT   = 16,
    parameter integer W_BITS     = 8,
    parameter integer ACC_BITS   = 26,
    parameter integer FORCE_LUT  = 0   // 0 = standard DSP/Vivado choice, 1 = force LUT multipliers for LUT-area comparison
) (
    input  wire                        clk,
    input  wire                        rst_n,
    input  wire                        acc_clear,
    input  wire                        mac_en,
    input  wire                        is_signed_x,
    input  wire [7:0]                  x_in,
    input  wire [PE_COUNT*W_BITS-1:0]  w_vec_in,
    output wire [PE_COUNT*ACC_BITS-1:0] acc_out
);

    wire signed [8:0] x_ext = is_signed_x ? $signed({x_in[7], x_in}) : $signed({1'b0, x_in});

    genvar p;
    generate
        for (p = 0; p < PE_COUNT; p = p + 1) begin : gen_mac_pe
            wire signed [W_BITS-1:0] w_lane = $signed(w_vec_in[p*W_BITS +: W_BITS]);

            if (FORCE_LUT) begin : gen_lut_mul
                (* use_dsp = "no" *) reg signed [ACC_BITS-1:0] acc_lane;
                (* use_dsp = "no" *) wire signed [16:0] prod = x_ext * w_lane;
                (* use_dsp = "no" *) wire signed [ACC_BITS-1:0] acc_next = acc_lane + {{(ACC_BITS-17){prod[16]}}, prod};
                always @(posedge clk) begin
                    if (!rst_n)          acc_lane <= {ACC_BITS{1'b0}};
                    else if (acc_clear)  acc_lane <= {ACC_BITS{1'b0}};
                    else if (mac_en)     acc_lane <= acc_next;
                end
                assign acc_out[p*ACC_BITS +: ACC_BITS] = acc_lane;
            end else begin : gen_dsp_mul
                (* use_dsp = "yes" *) reg signed [ACC_BITS-1:0] acc_lane;
                (* use_dsp = "yes" *) wire signed [16:0] prod = x_ext * w_lane;
                (* use_dsp = "yes" *) wire signed [ACC_BITS-1:0] acc_next = acc_lane + {{(ACC_BITS-17){prod[16]}}, prod};
                always @(posedge clk) begin
                    if (!rst_n)          acc_lane <= {ACC_BITS{1'b0}};
                    else if (acc_clear)  acc_lane <= {ACC_BITS{1'b0}};
                    else if (mac_en)     acc_lane <= acc_next;
                end
                assign acc_out[p*ACC_BITS +: ACC_BITS] = acc_lane;
            end
        end
    endgenerate

endmodule
