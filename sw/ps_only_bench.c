/*
 * Standalone Zynq-7000 ARM Cortex-A9 PS-Only Benchmark (`sw/ps_only_bench.c`)
 * Built inside Vitis Unified IDE 2026.1 (-O2, standalone_ps7_cortexa9_0).
 *
 * Isolation Guarantee:
 *   - Uses ONLY ARM Cortex-A9 CPU, DDR3, UART1 (115200 8N1), and Global Timer (333.33 MHz).
 *   - ZERO references to PL AXI4-Lite (0x4000_0000) or AXI-DMA (0x4040_0000).
 *   - Measures standalone PS C baseline latency (`arm_8b_us`, `arm_4b_us`) and throughput.
 */

#include <stdint.h>
#include <stdio.h>
#include "xil_io.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xiltimer.h"
#include "sleep.h"
#include "model_data.h"
#include "ps4_c_infer.h"

#ifdef XPAR_CPU_CORE_CLOCK_FREQ_HZ
#define PS4_GTIMER_HZ ((uint64_t)(XPAR_CPU_CORE_CLOCK_FREQ_HZ) / 2ULL)
#else
#define PS4_GTIMER_HZ (666666687ULL / 2ULL)
#endif

#define GTIMER_CTRL_ADDR 0xF8F00208U

static void global_timer_ensure_started(void) {
    usleep(1);
    Xil_Out32(GTIMER_CTRL_ADDR, 0x00000001U);
}

static void run_ps_mode(int mode_8b, const char *tag) {
    uint32_t correct = 0U;
    uint32_t golden_match = 0U;
    uint64_t total_ticks = 0ULL;
    volatile uint32_t sink = 0U;
    int8_t logits[PS4_N_OUT2];

    /* Single warm-up inference so L1 instruction/data caches settle cleanly */
    sink += ps4_c_infer(mode_8b ? PS4_TEST_X_8B[0] : PS4_TEST_X_4B[0], mode_8b, NULL);

    for (uint32_t idx = 0U; idx < PS4_NUM_DEMO_VECTORS; ++idx) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
        uint8_t y_true    = PS4_TEST_Y_TRUE[idx];
        uint8_t gold_pred = mode_8b ? PS4_GOLD_PRED_8B[idx] : PS4_GOLD_PRED_4B[idx];

        XTime t0, t1;
        XTime_GetTime(&t0);
        uint8_t pred = ps4_c_infer(vec, mode_8b, logits);
        XTime_GetTime(&t1);

        total_ticks += (uint64_t)(t1 - t0);
        sink += pred;
        if (pred == y_true)    correct++;
        if (pred == gold_pred) golden_match++;
    }

    uint32_t avg_us_x10 = (uint32_t)(((total_ticks / PS4_NUM_DEMO_VECTORS) * 10000000ULL) / PS4_GTIMER_HZ);
    uint32_t total_ms   = (uint32_t)((total_ticks * 1000ULL) / PS4_GTIMER_HZ);
    xil_printf("PS-ONLY [%s]: Acc=%u/%u | GoldenExact=%u/%u | AvgARM=%u.%uus | Total300=%ums\r\n",
               tag, (unsigned)correct, (unsigned)PS4_NUM_DEMO_VECTORS,
               (unsigned)golden_match, (unsigned)PS4_NUM_DEMO_VECTORS,
               (unsigned)(avg_us_x10 / 10U), (unsigned)(avg_us_x10 % 10U),
               (unsigned)total_ms);
    xil_printf("@JSON {\"bench\":\"ps_only\",\"mode\":\"%s\",\"n\":%u,\"correct\":%u,\"golden_exact\":%u,"
               "\"arm_us\":%u.%u,\"arm_us_x10\":%u,\"total_ms\":%u,\"pl_used\":false}\r\n",
               tag, (unsigned)PS4_NUM_DEMO_VECTORS, (unsigned)correct, (unsigned)golden_match,
               (unsigned)(avg_us_x10 / 10U), (unsigned)(avg_us_x10 % 10U),
               (unsigned)avg_us_x10, (unsigned)total_ms);
    (void)sink;
}

int main(void) {
    global_timer_ensure_started();

    xil_printf("\r\n========================================================================\r\n");
    xil_printf("  ZedBoard PS-ONLY Benchmark (ARM Cortex-A9 @ 666.67 MHz, -O2, No PL)\n");
    xil_printf("  Global Timer Freq = %u Hz | Dataset = UCI HAR (N=%u vectors)\r\n",
               (unsigned)PS4_GTIMER_HZ, (unsigned)PS4_NUM_DEMO_VECTORS);
    xil_printf("========================================================================\r\n");

    run_ps_mode(1, "W8A8");
    run_ps_mode(0, "W4A4");

    xil_printf("PASS: Standalone PS-only Cortex-A9 C benchmark complete.\r\n");
    return 0;
}
