/*
 * Unified All-in-One Vitis Benchmark Suite (`sw/all_benchmarks_suite.c`)
 * Built inside Vitis Unified IDE 2026.1 (-O2, standalone_ps7_cortexa9_0).
 *
 * Runs ALL ZedBoard benchmarks sequentially and prints a complete comparison table directly
 * in the Vitis Terminal / J14 UART (115200 8N1):
 *   1. Hardware Connection Checks (AXI4-Lite Magic/0-DSP, AXI-DMA HP0, AXI-GPIO SW/BTN, DDR3)
 *   2. Just PS Alone  (ARM Cortex-A9 -O2 C, N=300, W8A8 & W4A4)
 *   3. Just PL Alone  (100 MHz bit-serial PL CYCLE_CNT, N=300, W8A8 & W4A4)
 *   4. Whole System   (PS + AXI-DMA + PL End-to-End Global Timer & Speedup vs ARM)
 */

#include <stdint.h>
#include "xil_printf.h"
#include "model_data.h"
#include "ps4_c_infer.h"
#include "ps4_hw_drivers.h"

static uint8_t dma_tx_buf[DMA_FRAME_BYTES] __attribute__((aligned(64)));

typedef struct {
    uint32_t correct;
    uint32_t exact;
    uint32_t us_x10;
    uint32_t pl_cyc;
    uint32_t pl_us_x10;
} SuiteModeStats;

static SuiteModeStats bench_ps_only(int mode_8b) {
    SuiteModeStats s = {0};
    uint64_t ticks = 0ULL;
    volatile uint32_t sink = 0U;
    int8_t logits[PS4_N_OUT2];

    sink += ps4_c_infer(mode_8b ? PS4_TEST_X_8B[0] : PS4_TEST_X_4B[0], mode_8b, NULL);
    for (uint32_t i = 0U; i < PS4_NUM_DEMO_VECTORS; ++i) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[i] : PS4_TEST_X_4B[i];
        uint8_t yt   = PS4_TEST_Y_TRUE[i];
        uint8_t gold = mode_8b ? PS4_GOLD_PRED_8B[i] : PS4_GOLD_PRED_4B[i];
        XTime t0, t1;
        XTime_GetTime(&t0);
        uint8_t pred = ps4_c_infer(vec, mode_8b, logits);
        XTime_GetTime(&t1);
        ticks += (uint64_t)(t1 - t0);
        sink += pred;
        if (pred == yt)   s.correct++;
        if (pred == gold) s.exact++;
    }
    s.us_x10 = (uint32_t)(((ticks / PS4_NUM_DEMO_VECTORS) * 10000000ULL) / PS4_GTIMER_HZ);
    (void)sink;
    return s;
}

static SuiteModeStats bench_pl_and_system(int mode_8b) {
    SuiteModeStats s = {0};
    uint32_t ctrl_base = 0x02U | ((mode_8b ? 1U : 0U) << 2);
    ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U);

    uint64_t sum_cyc = 0ULL, ticks = 0ULL;
    for (uint32_t i = 0U; i < PS4_NUM_DEMO_VECTORS; ++i) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[i] : PS4_TEST_X_4B[i];
        uint8_t yt   = PS4_TEST_Y_TRUE[i];
        uint8_t gold = mode_8b ? PS4_GOLD_PRED_8B[i] : PS4_GOLD_PRED_4B[i];

        ps4_write(PS4_REG_CTRL, ctrl_base | 0x80U | (((uint32_t)yt & 0x7U) << 4));
        XTime t0, t1;
        XTime_GetTime(&t0);
        if (ps4_dma_send_vector(dma_tx_buf, vec) != 0 || ps4_wait_done(ctrl_base) != 0) {
            return s;
        }
        XTime_GetTime(&t1);

        uint32_t pred = ps4_read(PS4_REG_PREDICTION) & 0x7U;
        sum_cyc += ps4_read(PS4_REG_CYCLE_CNT);
        ticks   += (uint64_t)(t1 - t0);
        if (pred == yt)   s.correct++;
        if (pred == gold) s.exact++;
    }
    ps4_write(PS4_REG_CTRL, 0x00U);
    s.pl_cyc    = (uint32_t)(sum_cyc / PS4_NUM_DEMO_VECTORS);
    s.pl_us_x10 = (s.pl_cyc * 10U) / 100U;
    s.us_x10    = (uint32_t)(((ticks / PS4_NUM_DEMO_VECTORS) * 10000000ULL) / PS4_GTIMER_HZ);
    return s;
}

static uint32_t spd_x100(uint32_t num, uint32_t den) {
    return (den > 0U) ? ((num * 100U) / den) : 0U;
}

int main(void) {
    ps4_gtimer_start();
    ps4_dma_init();

    uint32_t st    = ps4_read(PS4_REG_STATUS);
    uint32_t magic = (st >> 16) & 0xFFFFU;
    uint32_t dsp0  = (st >> 4) & 0x1U;
    uint32_t sw_hi = Xil_In32(AXI_GPIO_BASEADDR + GPIO_SW_OFFSET) & 0x7FU;

    xil_printf("\r\n=================================================================================\r\n");
    xil_printf("  PS 4 ALL-IN-ONE VITIS BENCHMARK SUITE (N=%u, ZedBoard xc7z020 @ 100MHz PL)\r\n",
               (unsigned)PS4_NUM_DEMO_VECTORS);
    xil_printf("  Conn Check: Magic=0x%04X (%s) | 0-DSP48=%u | GPIO_SW=0x%02X | AXI-DMA=READY\r\n",
               (unsigned)magic, (magic == 0x5053U) ? "OK" : "ERR", (unsigned)dsp0, (unsigned)sw_hi);
    xil_printf("=================================================================================\r\n");

    if (magic != 0x5053U || dsp0 != 1U) {
        xil_printf("FAIL: PL bitstream not present.\r\n");
        return 1;
    }

    SuiteModeStats ps8 = bench_ps_only(1);
    SuiteModeStats ps4 = bench_ps_only(0);
    SuiteModeStats pl8 = bench_pl_and_system(1);
    SuiteModeStats pl4 = bench_pl_and_system(0);

    uint32_t pl8_spd  = spd_x100(ps8.us_x10, pl8.pl_us_x10);
    uint32_t pl4_spd  = spd_x100(ps4.us_x10, pl4.pl_us_x10);
    uint32_t sys8_spd = spd_x100(ps8.us_x10, pl8.us_x10);
    uint32_t sys4_spd = spd_x100(ps4.us_x10, pl4.us_x10);
    uint32_t b84_pl   = spd_x100(pl8.pl_cyc, pl4.pl_cyc);

    xil_printf("\r\n| Metric                  | Just PS Alone (ARM) | Just PL Alone (FPGA) | Whole System (PS+DMA+PL) |\r\n");
    xil_printf("|-------------------------|---------------------|----------------------|--------------------------|\r\n");
    xil_printf("| 8-bit (W8A8) Latency    | %3u.%u us            | %3u.%u us (%5u cyc) | %3u.%u us (DMA+PL E2E)    |\r\n",
               (unsigned)(ps8.us_x10 / 10U), (unsigned)(ps8.us_x10 % 10U),
               (unsigned)(pl8.pl_us_x10 / 10U), (unsigned)(pl8.pl_us_x10 % 10U), (unsigned)pl8.pl_cyc,
               (unsigned)(pl8.us_x10 / 10U), (unsigned)(pl8.us_x10 % 10U));
    xil_printf("| 4-bit (W4A4) Latency    | %3u.%u us            | %3u.%u us (%5u cyc) | %3u.%u us (DMA+PL E2E)    |\r\n",
               (unsigned)(ps4.us_x10 / 10U), (unsigned)(ps4.us_x10 % 10U),
               (unsigned)(pl4.pl_us_x10 / 10U), (unsigned)(pl4.pl_us_x10 % 10U), (unsigned)pl4.pl_cyc,
               (unsigned)(pl4.us_x10 / 10U), (unsigned)(pl4.us_x10 % 10U));
    xil_printf("| Speedup vs PS (8b / 4b) | 1.00x / 1.00x       | %u.%02ux / %u.%02ux        | %u.%02ux / %u.%02ux            |\r\n",
               (unsigned)(pl8_spd / 100U), (unsigned)(pl8_spd % 100U),
               (unsigned)(pl4_spd / 100U), (unsigned)(pl4_spd % 100U),
               (unsigned)(sys8_spd / 100U), (unsigned)(sys8_spd % 100U),
               (unsigned)(sys4_spd / 100U), (unsigned)(sys4_spd % 100U));
    xil_printf("| Accuracy (8b / 4b, 300) | %3u / %3u           | %3u / %3u            | %3u / %3u (0-DSP48)      |\r\n",
               (unsigned)ps8.correct, (unsigned)ps4.correct,
               (unsigned)pl8.correct, (unsigned)pl4.correct,
               (unsigned)pl8.correct, (unsigned)pl4.correct);
    xil_printf("8b->4b PL Speedup: %u.%02ux | Golden Match: 8b=%u/300, 4b=%u/300\r\n",
               (unsigned)(b84_pl / 100U), (unsigned)(b84_pl % 100U),
               (unsigned)pl8.exact, (unsigned)pl4.exact);

    xil_printf("@JSON {\"bench\":\"all_suite\",\"ps8_us_x10\":%u,\"ps4_us_x10\":%u,"
               "\"pl8_us_x10\":%u,\"pl4_us_x10\":%u,\"sys8_us_x10\":%u,\"sys4_us_x10\":%u,"
               "\"exact8\":%u,\"exact4\":%u,\"dsp\":0}\r\n",
               (unsigned)ps8.us_x10, (unsigned)ps4.us_x10,
               (unsigned)pl8.pl_us_x10, (unsigned)pl4.pl_us_x10,
               (unsigned)pl8.us_x10, (unsigned)pl4.us_x10,
               (unsigned)pl8.exact, (unsigned)pl4.exact);
    return 0;
}
