/*
 * Host self-checking test for the exact C fixed-point baseline in sw/main.c.
 * Verifies all 300 embedded UCI HAR vectors in both W8A8 and W4A4 modes
 * against PS4_GOLD_PRED_8B / PS4_GOLD_PRED_4B and first 10 FC2 accumulators.
 */

#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <time.h>
#include "../sw/model_data.h"

static inline int32_t arith_rshift(int32_t v, int s) {
    if (s <= 0) return v;
    if (v >= 0) return v >> s;
    int32_t mag = -v;
    int32_t round_up = (1 << s) - 1;
    return -((mag + round_up) >> s);
}

static uint8_t c_baseline_infer(const int8_t *x_vec, int mode_8b, int32_t *acc2_out, int8_t *logits_out) {
    int32_t h1[PS4_N_OUT1];
    const int32_t h_max   = mode_8b ? 255 : 15;
    const int32_t out_min = mode_8b ? -128 : -8;
    const int32_t out_max = mode_8b ? 127 : 7;
    const int shift1 = mode_8b ? PS4_SHIFT1_8B : PS4_SHIFT1_4B;
    const int shift2 = mode_8b ? PS4_SHIFT2_8B : PS4_SHIFT2_4B;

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

    int32_t best_logit = -2147483647;
    uint8_t best_cls   = 0U;
    for (int c = 0; c < PS4_N_OUT2; ++c) {
        int32_t acc = mode_8b ? PS4_B2_8B[c] : PS4_B2_4B[c];
        const int8_t *w_row = mode_8b ? PS4_W2_8B[c] : PS4_W2_4B[c];
        for (int i = 0; i < PS4_N_IN2; ++i) {
            acc += h1[i] * (int32_t)w_row[i];
        }
        if (acc2_out) acc2_out[c] = acc;
        int32_t logit = arith_rshift(acc, shift2);
        if (logit < out_min) logit = out_min;
        if (logit > out_max) logit = out_max;
        if (logits_out) logits_out[c] = (int8_t)logit;
        if (c == 0 || logit > best_logit) {
            best_logit = logit;
            best_cls   = (uint8_t)c;
        }
    }
    return best_cls;
}

int main(void) {
    int err = 0;
    int cor8 = 0, cor4 = 0;
    int32_t acc2[PS4_N_OUT2];
    int8_t logits[PS4_N_OUT2];

    for (int idx = 0; idx < PS4_NUM_DEMO_VECTORS; ++idx) {
        uint8_t p8 = c_baseline_infer(PS4_TEST_X_8B[idx], 1, acc2, logits);
        if (p8 != PS4_GOLD_PRED_8B[idx]) {
            fprintf(stderr, "FAIL 8b idx=%d got=%u exp=%u\n", idx, p8, PS4_GOLD_PRED_8B[idx]);
            err++;
        }
        if (idx < 10) {
            for (int c = 0; c < PS4_N_OUT2; ++c) {
                if (acc2[c] != PS4_GOLD_ACC2_8B_SAMPLE[idx][c]) {
                    fprintf(stderr, "FAIL 8b acc2 idx=%d c=%d got=%d exp=%d\n",
                            idx, c, acc2[c], PS4_GOLD_ACC2_8B_SAMPLE[idx][c]);
                    err++;
                }
            }
        }
        if (p8 == PS4_TEST_Y_TRUE[idx]) cor8++;

        uint8_t p4 = c_baseline_infer(PS4_TEST_X_4B[idx], 0, acc2, logits);
        if (p4 != PS4_GOLD_PRED_4B[idx]) {
            fprintf(stderr, "FAIL 4b idx=%d got=%u exp=%u\n", idx, p4, PS4_GOLD_PRED_4B[idx]);
            err++;
        }
        if (idx < 10) {
            for (int c = 0; c < PS4_N_OUT2; ++c) {
                if (acc2[c] != PS4_GOLD_ACC2_4B_SAMPLE[idx][c]) {
                    fprintf(stderr, "FAIL 4b acc2 idx=%d c=%d got=%d exp=%d\n",
                            idx, c, acc2[c], PS4_GOLD_ACC2_4B_SAMPLE[idx][c]);
                    err++;
                }
            }
        }
        if (p4 == PS4_TEST_Y_TRUE[idx]) cor4++;
    }

    if (err != 0) {
        fprintf(stderr, "FAIL: test_c_baseline had %d mismatches\n", err);
        return 1;
    }
    printf("PASS: test_c_baseline (N=%d | 8b=%d/%d | 4b=%d/%d | 0 mismatches against golden)\n",
           PS4_NUM_DEMO_VECTORS, cor8, PS4_NUM_DEMO_VECTORS, cor4, PS4_NUM_DEMO_VECTORS);
    return 0;
}
