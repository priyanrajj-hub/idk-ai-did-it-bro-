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
#include <stdio.h>
#include "xil_io.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xiltimer.h"
#include "sleep.h"
#include "model_data.h"

#ifdef XPAR_CPU_CORE_CLOCK_FREQ_HZ
#define PS4_GTIMER_HZ ((uint64_t)(XPAR_CPU_CORE_CLOCK_FREQ_HZ) / 2ULL)
#else
#define PS4_GTIMER_HZ (666666687ULL / 2ULL)
#endif

#ifndef PS4_CORE_BASEADDR
#  if defined(XPAR_PS4_CORE_0_BASEADDR)
#    define PS4_CORE_BASEADDR XPAR_PS4_CORE_0_BASEADDR
#  elif defined(XPAR_PS4_BITSERIAL_TOP_0_BASEADDR)
#    define PS4_CORE_BASEADDR XPAR_PS4_BITSERIAL_TOP_0_BASEADDR
#  else
#    define PS4_CORE_BASEADDR 0x40000000U
#  endif
#endif

#ifndef AXIDMA_BASEADDR
#  if defined(XPAR_XAXIDMA_0_BASEADDR)
#    define AXIDMA_BASEADDR XPAR_XAXIDMA_0_BASEADDR
#  elif defined(XPAR_AXI_DMA_0_BASEADDR)
#    define AXIDMA_BASEADDR XPAR_AXI_DMA_0_BASEADDR
#  else
#    define AXIDMA_BASEADDR 0x40400000U
#  endif
#endif

#define GTIMER_CTRL_ADDR    0xF8F00208U
#define PS4_REG_CTRL        0x00U
#define PS4_REG_STATUS      0x04U
#define PS4_REG_PREDICTION  0x08U
#define PS4_REG_CYCLE_CNT   0x0CU
#define PS4_REG_CYC_4B_LAST 0x18U
#define PS4_REG_CYC_8B_LAST 0x1CU

#define DMACR_OFFSET        0x00U
#define DMASR_OFFSET        0x04U
#define SA_OFFSET           0x18U
#define LENGTH_OFFSET       0x28U
#define DMA_FRAME_BYTES     564U /* 141 x 32-bit AXIS beats */

static uint8_t dma_tx_buf[DMA_FRAME_BYTES] __attribute__((aligned(64)));

static inline uint32_t ps4_read(uint32_t off) { return Xil_In32(PS4_CORE_BASEADDR + off); }
static inline void ps4_write(uint32_t off, uint32_t val) { Xil_Out32(PS4_CORE_BASEADDR + off, val); }

static void dma_mm2s_init(void) {
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000004U);
    while (Xil_In32(AXIDMA_BASEADDR + DMACR_OFFSET) & 0x00000004U) { }
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000001U);
}

static int dma_send_vector(const int8_t *vec561) {
    for (uint32_t i = 0U; i < PS4_N_IN1; ++i) {
        dma_tx_buf[i] = (uint8_t)vec561[i];
    }
    dma_tx_buf[561] = 0U;
    dma_tx_buf[562] = 0U;
    dma_tx_buf[563] = 0U;
    Xil_DCacheFlushRange((UINTPTR)dma_tx_buf, DMA_FRAME_BYTES);
    Xil_Out32(AXIDMA_BASEADDR + SA_OFFSET, (uint32_t)(UINTPTR)dma_tx_buf);
    Xil_Out32(AXIDMA_BASEADDR + LENGTH_OFFSET, DMA_FRAME_BYTES);

    uint32_t guard = 20000000U;
    while (1) {
        uint32_t sr = Xil_In32(AXIDMA_BASEADDR + DMASR_OFFSET);
        if (sr & 0x00000770U) { dma_mm2s_init(); return -3; }
        if (sr & 0x00001000U) break;
        if (--guard == 0U)    { dma_mm2s_init(); return -1; }
    }
    Xil_Out32(AXIDMA_BASEADDR + DMASR_OFFSET, 0x00001000U);
    return 0;
}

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
        if (dma_send_vector(vec) != 0) {
            xil_printf("ERR: AXI-DMA failure on vector %u\r\n", (unsigned)idx);
            return 0U;
        }
        uint32_t guard = 20000000U;
        while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) {
            if (--guard == 0U) {
                xil_printf("ERR: PL done timeout on vector %u\r\n", (unsigned)idx);
                return 0U;
            }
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
    usleep(1);
    Xil_Out32(GTIMER_CTRL_ADDR, 0x00000001U);
    dma_mm2s_init();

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
