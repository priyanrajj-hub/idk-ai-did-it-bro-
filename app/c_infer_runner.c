/*
 * Native Host C Baseline Inference Daemon (exact arithmetic from sw/main.c & sw/model_data.h).
 * Compiles with gcc -O2 and executes single-sample inference requests via stdin/stdout JSON.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "../sw/model_data.h"

static inline int32_t arith_rshift(int32_t v, int s) {
    if (s <= 0) return v;
    if (v >= 0) return v >> s;
    int32_t mag = -v;
    int32_t round_up = (1 << s) - 1;
    return -((mag + round_up) >> s);
}

static uint8_t c_infer_one(const int8_t *x_vec, int mode_8b, int32_t *h1_out, int32_t *acc2_out, int8_t *logits_out) {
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
        if (h1_out) h1_out[j] = acc;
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
    static char line[16384];
    int8_t vec[PS4_N_IN1];
    int32_t h1[PS4_N_OUT1];
    int32_t acc2[PS4_N_OUT2];
    int8_t logits[PS4_N_OUT2];

    while (fgets(line, sizeof(line), stdin) != NULL) {
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '\0' || *p == '\n' || *p == '\r') continue;
        if (strncmp(p, "QUIT", 4) == 0) break;
        if (strncmp(p, "INFER", 5) != 0) {
            printf("{\"error\":\"unknown\"}\n");
            fflush(stdout);
            continue;
        }
        p += 5;
        int mode_8b = (int)strtol(p, &p, 10);
        for (int i = 0; i < PS4_N_IN1; ++i) {
            vec[i] = (int8_t)strtol(p, &p, 10);
        }

        struct timespec t0, t1;
        clock_gettime(CLOCK_MONOTONIC, &t0);
        uint8_t pred = c_infer_one(vec, mode_8b, h1, acc2, logits);
        clock_gettime(CLOCK_MONOTONIC, &t1);
        double host_us = ((t1.tv_sec - t0.tv_sec) * 1e6) + ((t1.tv_nsec - t0.tv_nsec) / 1e3);

        printf("{\"pred_class\":%u,\"host_us\":%.3f,\"logits\":[%d,%d,%d,%d,%d,%d],"
               "\"acc2\":[%d,%d,%d,%d,%d,%d],\"h1\":[",
               (unsigned)pred, host_us,
               logits[0], logits[1], logits[2], logits[3], logits[4], logits[5],
               acc2[0], acc2[1], acc2[2], acc2[3], acc2[4], acc2[5]);
        for (int j = 0; j < PS4_N_OUT1; ++j) {
            printf("%d%s", h1[j], (j < PS4_N_OUT1 - 1) ? "," : "");
        }
        printf("]}\n");
        fflush(stdout);
    }
    return 0;
}
