/*
 * Shared Exact Quantized Integer Neural Network C Implementation (`sw/ps4_c_infer.h`)
 * Matches golden/bitserial_ref.py and PL Verilog hardware bit-for-bit:
 *   - Topology : 561 -> 64 (FC1 + ReLU + floor-rshift + sat) -> 6 (FC2 + floor-rshift + sat + ArgMax)
 *   - Modes    : mode_8b=1 (W8A8, shifts 11/7, hidden [0..255], out [-128..127])
 *                mode_8b=0 (W4A4, shifts 7/3,  hidden [0..15],  out [-8..7])
 *
 * Pure C99: zero Xilinx/Vivado header dependencies so both standalone host C (`gcc -O2`)
 * and Vitis bare-metal Cortex-A9 PS benchmarks execute the identical C code path.
 */
#ifndef PS4_C_INFER_H
#define PS4_C_INFER_H

#include <stddef.h>
#include <stdint.h>
#include "model_data.h"

/* Exact floor-division arithmetic right shift matching Python >> and Verilog >>> */
static inline int32_t ps4_arith_rshift(int32_t v, int s) {
    if (s <= 0) return v;
    if (v >= 0) return v >> s;
    int32_t mag = -v;
    int32_t round_up = (1 << s) - 1;
    return -((mag + round_up) >> s);
}

static uint8_t ps4_c_infer(const int8_t *x_vec, int mode_8b, int8_t *logits_out) {
    int32_t h1[PS4_N_OUT1];
    const int32_t h_max   = mode_8b ? 255 : 15;
    const int32_t out_min = mode_8b ? -128 : -8;
    const int32_t out_max = mode_8b ? 127 : 7;
    const int shift1 = mode_8b ? PS4_SHIFT1_8B : PS4_SHIFT1_4B;
    const int shift2 = mode_8b ? PS4_SHIFT2_8B : PS4_SHIFT2_4B;

    /* FC1: signed activations x signed weights + bias -> ReLU -> floor right shift -> saturate */
    for (int j = 0; j < PS4_N_OUT1; ++j) {
        int32_t acc = mode_8b ? PS4_B1_8B[j] : PS4_B1_4B[j];
        const int8_t *w_row = mode_8b ? PS4_W1_8B[j] : PS4_W1_4B[j];
        for (int i = 0; i < PS4_N_IN1; ++i) {
            acc += (int32_t)x_vec[i] * (int32_t)w_row[i];
        }
        if (acc < 0) acc = 0;
        acc >>= shift1;
        if (acc > h_max) acc = h_max;
        h1[j] = acc;
    }

    /* FC2: unsigned hidden x signed weights + bias -> floor right shift -> saturate -> ArgMax */
    int32_t best_logit = -2147483647;
    uint8_t best_cls   = 0U;
    for (int c = 0; c < PS4_N_OUT2; ++c) {
        int32_t acc = mode_8b ? PS4_B2_8B[c] : PS4_B2_4B[c];
        const int8_t *w_row = mode_8b ? PS4_W2_8B[c] : PS4_W2_4B[c];
        for (int i = 0; i < PS4_N_IN2; ++i) {
            acc += h1[i] * (int32_t)w_row[i];
        }
        acc = ps4_arith_rshift(acc, shift2);
        if (acc < out_min) acc = out_min;
        if (acc > out_max) acc = out_max;
        if (logits_out != NULL) {
            logits_out[c] = (int8_t)acc;
        }
        /* Strict greater-than ensures lowest class index wins exact ties */
        if (c == 0 || acc > best_logit) {
            best_logit = acc;
            best_cls   = (uint8_t)c;
        }
    }
    return best_cls;
}

#endif /* PS4_C_INFER_H */
