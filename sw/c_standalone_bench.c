/*
 * Standalone Pure-C Implementation Benchmark (`sw/c_standalone_bench.c`)
 * Compiles & runs cleanly WITHOUT Vivado, Vitis, or ZedBoard hardware:
 *   gcc -O2 -Wall -Wextra sw/c_standalone_bench.c -o c_standalone_bench && ./c_standalone_bench
 *
 * Verifies exact accuracy & golden parity on all 300 embedded UCI HAR vectors in sw/model_data.h
 * and measures C inference latency on the host CPU (50 warm repetitions x 300 = 15,000 runs/mode).
 */
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#ifdef _WIN32
#include <windows.h>
#endif

#include "model_data.h"
#include "ps4_c_infer.h"

static double now_sec(void) {
#ifdef _WIN32
    static LARGE_INTEGER freq = {0};
    LARGE_INTEGER cnt;
    if (freq.QuadPart == 0) QueryPerformanceFrequency(&freq);
    QueryPerformanceCounter(&cnt);
    return (double)cnt.QuadPart / (double)freq.QuadPart;
#else
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec * 1e-9;
#endif
}

typedef struct {
    uint32_t correct;
    uint32_t golden_match;
    double   us_per_infer;
    double   ips;
    uint64_t sink;
} CBenchStats;

static CBenchStats run_c_mode(int mode_8b, int reps) {
    CBenchStats st = {0, 0, 0.0, 0.0, 0ULL};
    int8_t logits[PS4_N_OUT2];

    /* Pass 1: single correctness verification vs UCI HAR truth and golden dump */
    for (int i = 0; i < PS4_NUM_DEMO_VECTORS; ++i) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[i] : PS4_TEST_X_4B[i];
        uint8_t pred = ps4_c_infer(vec, mode_8b, logits);
        uint8_t gold = mode_8b ? PS4_GOLD_PRED_8B[i] : PS4_GOLD_PRED_4B[i];
        if (pred == PS4_TEST_Y_TRUE[i]) st.correct++;
        if (pred == gold) st.golden_match++;
    }

    /* Warm-up cache */
    volatile uint64_t sink = 0ULL;
    for (int i = 0; i < PS4_NUM_DEMO_VECTORS; ++i) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[i] : PS4_TEST_X_4B[i];
        sink += ps4_c_infer(vec, mode_8b, NULL);
    }

    /* Pass 2: high-precision timing over reps * 300 inferences */
    double t0 = now_sec();
    for (int r = 0; r < reps; ++r) {
        for (int i = 0; i < PS4_NUM_DEMO_VECTORS; ++i) {
            const int8_t *vec = mode_8b ? PS4_TEST_X_8B[i] : PS4_TEST_X_4B[i];
            sink += ps4_c_infer(vec, mode_8b, NULL);
        }
    }
    double elapsed = now_sec() - t0;
    double total_inf = (double)reps * (double)PS4_NUM_DEMO_VECTORS;
    st.us_per_infer = (elapsed * 1e6) / total_inf;
    st.ips = total_inf / elapsed;
    st.sink = sink;
    return st;
}

int main(int argc, char **argv) {
    int reps = (argc > 1) ? atoi(argv[1]) : 50;
    if (reps < 1) reps = 1;

    printf("========================================================================\n");
    printf("  PS 4 Standalone C Code Implementation Benchmark (Pure C99, -O2)\n");
    printf("  Network: 561 -> 64 -> 6 | Source: sw/model_data.h (N=%d x %d reps)\n",
           PS4_NUM_DEMO_VECTORS, reps);
    printf("========================================================================\n");

    CBenchStats s8 = run_c_mode(1, reps);
    CBenchStats s4 = run_c_mode(0, reps);

    double acc8 = 100.0 * (double)s8.correct / (double)PS4_NUM_DEMO_VECTORS;
    double acc4 = 100.0 * (double)s4.correct / (double)PS4_NUM_DEMO_VECTORS;

    printf("W8A8 (8-bit C): Acc=%u/%d (%.2f%%) | GoldenExact=%u/%d | HostLatency=%.3f us/vec | Throughput=%.1f inf/s\n",
           s8.correct, PS4_NUM_DEMO_VECTORS, acc8, s8.golden_match, PS4_NUM_DEMO_VECTORS, s8.us_per_infer, s8.ips);
    printf("W4A4 (4-bit C): Acc=%u/%d (%.2f%%) | GoldenExact=%u/%d | HostLatency=%.3f us/vec | Throughput=%.1f inf/s\n",
           s4.correct, PS4_NUM_DEMO_VECTORS, acc4, s4.golden_match, PS4_NUM_DEMO_VECTORS, s4.us_per_infer, s4.ips);
    printf("{\n"
           "  \"bench\": \"c_standalone\",\n"
           "  \"n_vectors\": %d,\n"
           "  \"reps\": %d,\n"
           "  \"w8a8\": {\"correct\": %u, \"acc_pct\": %.2f, \"golden_match\": %u, \"mismatches\": %d, \"host_us_per_infer\": %.4f, \"host_ips\": %.1f},\n"
           "  \"w4a4\": {\"correct\": %u, \"acc_pct\": %.2f, \"golden_match\": %u, \"mismatches\": %d, \"host_us_per_infer\": %.4f, \"host_ips\": %.1f}\n"
           "}\n",
           PS4_NUM_DEMO_VECTORS, reps,
           s8.correct, acc8, s8.golden_match, PS4_NUM_DEMO_VECTORS - (int)s8.golden_match, s8.us_per_infer, s8.ips,
           s4.correct, acc4, s4.golden_match, PS4_NUM_DEMO_VECTORS - (int)s4.golden_match, s4.us_per_infer, s4.ips);

    if (s8.golden_match != PS4_NUM_DEMO_VECTORS || s4.golden_match != PS4_NUM_DEMO_VECTORS) {
        fprintf(stderr, "FAIL: Golden mismatch in C standalone benchmark!\n");
        return 1;
    }
    if ((s8.sink + s4.sink) == 0ULL) {
        fprintf(stderr, "Unexpected zero sink\n");
    }
    printf("PASS: Pure C standalone implementation matches golden bit-exact on all 300x2 vectors.\n");
    return 0;
}
