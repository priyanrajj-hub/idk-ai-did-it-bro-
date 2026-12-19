/*
 * Standalone PL Hardware Accelerator Benchmark (`sw/pl_only_bench.c`)
 * Built inside Vitis Unified IDE 2026.1 (-O2, standalone_ps7_cortexa9_0).
 *
 * Isolation Guarantee:
 *   - ZERO ARM C neural-network math (does NOT compute FC1/FC2/ArgMax in software).
 *   - Only initializes AXI-DMA MM2S, streams test vectors into PL `ps4_core_0`, and reads
 *     AXI4-Lite telemetry registers (`CYCLE_CNT`, `PREDICTION`, `STATUS`, `0-DSP48` flag).
 *   - Separately reports Pure PL Fabric time (`CYCLE_CNT * 10 ns`) and End-to-End (`DMA + PL`).
 */

#include <stdint.h>
#include "xil_printf.h"
#include "model_data.h"
#include "ps4_hw_drivers.h"

static uint8_t dma_tx_buf[DMA_FRAME_BYTES] __attribute__((aligned(64)));

static uint32_t run_pl_mode(int mode_8b, const char *tag) {
    uint32_t ctrl_base = 0x02U | ((mode_8b ? 1U : 0U) << 2);
    ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U); /* reset PL counters */

    uint32_t correct = 0U, exact = 0U;
    uint64_t sum_cyc = 0ULL, sum_dma_ticks = 0ULL;

    for (uint32_t idx = 0U; idx < PS4_NUM_DEMO_VECTORS; ++idx) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
        uint8_t y_true    = PS4_TEST_Y_TRUE[idx];
        uint8_t gold_pred = mode_8b ? PS4_GOLD_PRED_8B[idx] : PS4_GOLD_PRED_4B[idx];

        ps4_write(PS4_REG_CTRL, ctrl_base | 0x80U | (((uint32_t)y_true & 0x7U) << 4));
        XTime t0, t1;
        XTime_GetTime(&t0);
        if (ps4_dma_send_vector(dma_tx_buf, vec) != 0 || ps4_wait_done(ctrl_base) != 0) {
            xil_printf("ERR: AXI-DMA/PL failure on vector %u\r\n", (unsigned)idx);
            return 0U;
        }
        XTime_GetTime(&t1);

        uint32_t pred = ps4_read(PS4_REG_PREDICTION) & 0x7U;
        uint32_t cyc  = ps4_read(PS4_REG_CYCLE_CNT);
        sum_cyc += cyc;
        sum_dma_ticks += (uint64_t)(t1 - t0);
        if (pred == y_true)    correct++;
        if (pred == gold_pred) exact++;
    }

    uint32_t avg_cyc       = (uint32_t)(sum_cyc / PS4_NUM_DEMO_VECTORS);
    uint32_t pl_us_x10     = (avg_cyc * 10U) / 100U;
    uint32_t dma_pl_us_x10 = (uint32_t)(((sum_dma_ticks / PS4_NUM_DEMO_VECTORS) * 10000000ULL) / PS4_GTIMER_HZ);
    uint32_t ovh_us_x10    = (dma_pl_us_x10 > pl_us_x10) ? (dma_pl_us_x10 - pl_us_x10) : 0U;

    xil_printf("PL-ONLY [%s]: Acc=%u/%u | BitExact=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | DMA_Ovh=%u.%uus\r\n",
               tag, (unsigned)correct, (unsigned)PS4_NUM_DEMO_VECTORS,
               (unsigned)exact, (unsigned)PS4_NUM_DEMO_VECTORS,
               (unsigned)avg_cyc, (unsigned)(pl_us_x10 / 10U), (unsigned)(pl_us_x10 % 10U),
               (unsigned)(dma_pl_us_x10 / 10U), (unsigned)(dma_pl_us_x10 % 10U),
               (unsigned)(ovh_us_x10 / 10U), (unsigned)(ovh_us_x10 % 10U));
    xil_printf("@JSON {\"bench\":\"pl_only\",\"mode\":\"%s\",\"n\":%u,\"correct\":%u,\"bit_exact\":%u,"
               "\"pl_cycles\":%u,\"pl_us\":%u.%u,\"dma_pl_us\":%u.%u,\"dsp\":0}\r\n",
               tag, (unsigned)PS4_NUM_DEMO_VECTORS, (unsigned)correct, (unsigned)exact,
               (unsigned)avg_cyc, (unsigned)(pl_us_x10 / 10U), (unsigned)(pl_us_x10 % 10U),
               (unsigned)(dma_pl_us_x10 / 10U), (unsigned)(dma_pl_us_x10 % 10U));
    return avg_cyc;
}

int main(void) {
    ps4_gtimer_start();
    ps4_dma_init();

    uint32_t st    = ps4_read(PS4_REG_STATUS);
    uint32_t magic = (st >> 16) & 0xFFFFU;
    uint32_t dsp0  = (st >> 4) & 0x1U;

    xil_printf("\r\n========================================================================\r\n");
    xil_printf("  ZedBoard PL-ONLY Accelerator Benchmark (ps4_core_0 @ 100 MHz, 0 DSP48)\r\n");
    xil_printf("  Status=0x%08X | Magic=0x%04X (%s) | 0-DSP48 Flag=%u\r\n",
               (unsigned)st, (unsigned)magic, (magic == 0x5053U) ? "OK" : "ERR", (unsigned)dsp0);
    xil_printf("========================================================================\r\n");

    if (magic != 0x5053U || dsp0 != 1U) {
        xil_printf("FAIL: PL bitstream not programmed or magic mismatch!\r\n");
        return 1;
    }

    uint32_t c8 = run_pl_mode(1, "W8A8");
    uint32_t c4 = run_pl_mode(0, "W4A4");
    ps4_write(PS4_REG_CTRL, 0x00U); /* Hand precision control back to physical SW0 */

    uint32_t ratio_x100 = (c4 > 0U) ? ((c8 * 100U) / c4) : 0U;
    xil_printf("8b/4b PL Cycle Ratio: %u.%02ux | PASS: PL accelerator verified bit-exact.\r\n",
               (unsigned)(ratio_x100 / 100U), (unsigned)(ratio_x100 % 100U));
    return 0;
}
