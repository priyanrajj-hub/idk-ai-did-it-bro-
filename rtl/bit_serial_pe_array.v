// Module 2: MAC-Free Bit-Serial Processing Element Array (P = 16 PEs, 26-bit Accumulators)
// - Hard Rule: ZERO DSP48E1 slices and ZERO '*' hardware multipliers.
// - Annotates accumulators and add/sub units with (* use_dsp = "no" *).
// - Each PE computes: acc[p] <= acc[p] +/- (sext(w[p]) << plane_idx) when x_bit == 1.
// - Subtracts on sign_plane (MSB bit plane of signed FC1 inputs); adds on all other planes
//   including all planes of unsigned post-ReLU FC2 hidden activations.

`timescale 1ns / 1ps

(* use_dsp = "no" *)
module bit_serial_pe_array #(
    parameter integer PE_COUNT = 16,
    parameter integer W_BITS   = 8,
    parameter integer ACC_BITS = 26
) (
    input  wire                        clk,
    input  wire                        rst_n,
    input  wire                        acc_clear,
    input  wire                        pe_en,
    input  wire [2:0]                  plane_idx,
    input  wire                        sign_plane,
    input  wire                        x_bit,
    input  wire [PE_COUNT*W_BITS-1:0]  w_vec_in,
    output wire [PE_COUNT*ACC_BITS-1:0] acc_out
);

    genvar p;
    generate
        for (p = 0; p < PE_COUNT; p = p + 1) begin : gen_pe
            (* use_dsp = "no" *) reg signed [ACC_BITS-1:0] acc_reg;
            wire signed [W_BITS-1:0] w_lane = $signed(w_vec_in[p*W_BITS +: W_BITS]);
            wire signed [ACC_BITS-1:0] w_sext = {{(ACC_BITS-W_BITS){w_lane[W_BITS-1]}}, w_lane};
            // Bit-plane shift is pure wiring mux (0..7 bits left), zero multipliers
            wire signed [ACC_BITS-1:0] w_shifted = w_sext <<< plane_idx;

            (* use_dsp = "no" *) wire signed [ACC_BITS-1:0] acc_add = acc_reg + w_shifted;
            (* use_dsp = "no" *) wire signed [ACC_BITS-1:0] acc_sub = acc_reg - w_shifted;
            (* use_dsp = "no" *) wire signed [ACC_BITS-1:0] acc_next = sign_plane ? acc_sub : acc_add;

            always @(posedge clk) begin
                if (!rst_n) begin
                    acc_reg <= {ACC_BITS{1'b0}};
                end else if (acc_clear) begin
                    acc_reg <= {ACC_BITS{1'b0}};
                end else if (pe_en && x_bit) begin
                    acc_reg <= acc_next;
                end
            end

            assign acc_out[p*ACC_BITS +: ACC_BITS] = acc_reg;
        end
    endgenerate

endmodule
