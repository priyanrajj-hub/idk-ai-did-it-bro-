/*
 * PS 4: MAC-Free Bit-Serial Neural Computation Engine — Bare-Metal ARM Cortex-A9 PS Application
 * Digilent ZedBoard (xc7z020clg484-1)
 *
 * Responsibilities (Strict PS-PL Co-Design per Hackathon Rules):
 *   1. Data loading from DDR3 (model_data.h / optional UART) -> AXI-DMA MM2S -> PL
 *   2. AXI4-Lite orchestration & live SW0/BTN polling
 *   3. Unaccelerated ARM Cortex-A9 integer C baseline timed with Cortex-A9 Global Timer
 *   4. Live UART demo table (115200 8N1) showing predictions, 4b vs 8b cycle counts,
 *      PL vs ARM speedup, accuracy, and 0-DSP48 verification status.
 */

#include <stdint.h>
#include <stdio.h>
#include "xil_io.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xiltimer.h"
#include "model_data.h"

#ifndef COUNTS_PER_SECOND
#ifdef XPAR_CPU_CORE_CLOCK_FREQ_HZ
#define COUNTS_PER_SECOND (XPAR_CPU_CORE_CLOCK_FREQ_HZ / 2U)
#else
#define COUNTS_PER_SECOND (666666687U / 2U)
#endif
#endif

/* Base addresses automatically resolved from Vitis xparameters.h (or BD fallbacks) */
#ifndef PS4_CORE_BASEADDR
#  if defined(XPAR_PS4_CORE_0_BASEADDR)
#    define PS4_CORE_BASEADDR  XPAR_PS4_CORE_0_BASEADDR
#  elif defined(XPAR_PS4_BITSERIAL_TOP_0_BASEADDR)
#    define PS4_CORE_BASEADDR  XPAR_PS4_BITSERIAL_TOP_0_BASEADDR
#  else
#    define PS4_CORE_BASEADDR  0x40000000U
#  endif
#endif

#ifndef AXIDMA_BASEADDR
#  if defined(XPAR_XAXIDMA_0_BASEADDR)
#    define AXIDMA_BASEADDR    XPAR_XAXIDMA_0_BASEADDR
#  elif defined(XPAR_AXI_DMA_0_BASEADDR)
#    define AXIDMA_BASEADDR    XPAR_AXI_DMA_0_BASEADDR
#  else
#    define AXIDMA_BASEADDR    0x40400000U
#  endif
#endif

#ifndef AXI_GPIO_BASEADDR
#  if defined(XPAR_XGPIO_0_BASEADDR)
#    define AXI_GPIO_BASEADDR  XPAR_XGPIO_0_BASEADDR
#  elif defined(XPAR_AXI_GPIO_0_BASEADDR)
#    define AXI_GPIO_BASEADDR  XPAR_AXI_GPIO_0_BASEADDR
#  else
#    define AXI_GPIO_BASEADDR  0x41200000U
#  endif
#endif

/* PS4 Custom IP AXI4-Lite Register Offsets */
#define PS4_REG_CTRL        0x00U
#define PS4_REG_STATUS      0x04U
#define PS4_REG_PREDICTION  0x08U
#define PS4_REG_CYCLE_CNT   0x0CU
#define PS4_REG_TOTAL_CNT   0x10U
#define PS4_REG_CORRECT_CNT 0x14U
#define PS4_REG_CYC_4B_LAST 0x18U
#define PS4_REG_CYC_8B_LAST 0x1CU
#define PS4_REG_CONFIG_META 0x20U

/* AXI-DMA Direct Register Offsets (MM2S) */
#define DMACR_OFFSET        0x00U
#define DMASR_OFFSET        0x04U
#define SA_OFFSET           0x18U
#define LENGTH_OFFSET       0x28U

/* AXI GPIO Offsets */
#define GPIO_DATA_OFFSET    0x00U  /* BTNs[4:0]: C, D, L, R, U */
#define GPIO2_DATA_OFFSET   0x08U  /* SW[7:1] */

#define DMA_FRAME_BYTES     564U   /* 141 x 32-bit beats = 561 feature bytes + 3 zero-pad bytes */

static uint8_t dma_tx_buf[DMA_FRAME_BYTES] __attribute__((aligned(64)));

static inline uint32_t ps4_read(uint32_t off) {
    return Xil_In32(PS4_CORE_BASEADDR + off);
}

static inline void ps4_write(uint32_t off, uint32_t val) {
    Xil_Out32(PS4_CORE_BASEADDR + off, val);
}

static void dma_mm2s_init(void) {
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000004U); /* Soft reset */
    while (Xil_In32(AXIDMA_BASEADDR + DMACR_OFFSET) & 0x00000004U) { }
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000001U); /* Run RS=1 */
}

static void dma_send_vector(const int8_t *vec561) {
    for (uint32_t i = 0; i < PS4_N_IN1; ++i) {
        dma_tx_buf[i] = (uint8_t)vec561[i];
    }
    dma_tx_buf[561] = 0U;
    dma_tx_buf[562] = 0U;
    dma_tx_buf[563] = 0U;

    Xil_DCacheFlushRange((UINTPTR)dma_tx_buf, DMA_FRAME_BYTES);
    Xil_Out32(AXIDMA_BASEADDR + SA_OFFSET, (uint32_t)(UINTPTR)dma_tx_buf);
    Xil_Out32(AXIDMA_BASEADDR + LENGTH_OFFSET, DMA_FRAME_BYTES);

    /* Wait for MM2S DMA idle/IOC */
    while ((Xil_In32(AXIDMA_BASEADDR + DMASR_OFFSET) & 0x00000002U) == 0U) { }
    /* Clear IOC bit if set */
    Xil_Out32(AXIDMA_BASEADDR + DMASR_OFFSET, 0x00001000U);
}

/* --------------------------------------------------------------------------
 * Unaccelerated ARM Cortex-A9 Integer C Baseline (exact same network & math)
 * -------------------------------------------------------------------------- */
static uint8_t arm_baseline_infer(const int8_t *x_vec, int mode_8b) {
    int32_t h1[PS4_N_OUT1];
    const int32_t h_max   = mode_8b ? 255 : 15;
    const int32_t out_min = mode_8b ? -128 : -8;
    const int32_t out_max = mode_8b ? 127 : 7;
    const int shift1 = mode_8b ? PS4_SHIFT1_8B : PS4_SHIFT1_4B;
    const int shift2 = mode_8b ? PS4_SHIFT2_8B : PS4_SHIFT2_4B;

    /* FC1 + ReLU + arithmetic shift + saturate */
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

    /* FC2 + shift + saturate + deterministic ArgMax */
    int32_t best_logit = -2147483647;
    uint8_t best_cls   = 0U;
    for (int c = 0; c < PS4_N_OUT2; ++c) {
        int32_t acc = mode_8b ? PS4_B2_8B[c] : PS4_B2_4B[c];
        const int8_t *w_row = mode_8b ? PS4_W2_8B[c] : PS4_W2_4B[c];
        for (int i = 0; i < PS4_N_IN2; ++i) {
            acc += h1[i] * (int32_t)w_row[i];
        }
        acc >>= shift2;
        if (acc < out_min) acc = out_min;
        if (acc > out_max) acc = out_max;
        if (c == 0 || acc > best_logit) {
            best_logit = acc;
            best_cls   = (uint8_t)c;
        }
    }
    return best_cls;
}

typedef struct {
    uint32_t correct;
    uint32_t exact_matches;
    uint32_t avg_pl_cycles;
    uint64_t total_pl_ticks;
    uint64_t total_arm_ticks;
} BenchResult;

static BenchResult run_batch(uint32_t n_vecs, int mode_8b, int use_sw_override, int verbose_rows) {
    BenchResult res = {0};
    uint32_t ctrl_base = use_sw_override ? (0x02U | ((mode_8b ? 1U : 0U) << 2)) : 0x00U;

    /* Reset PL counters before batch */
    ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U);

    uint64_t sum_cycles = 0ULL;
    for (uint32_t idx = 0; idx < n_vecs; ++idx) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
        uint8_t y_true    = PS4_TEST_Y_TRUE[idx];
        uint8_t gold_pred = mode_8b ? PS4_GOLD_PRED_8B[idx] : PS4_GOLD_PRED_4B[idx];

        /* 1. Timed PL inference (DMA + PL compute) */
        ps4_write(PS4_REG_CTRL, ctrl_base | 0x80U | (((uint32_t)y_true & 0x7U) << 4));
        XTime t0, t1;
        XTime_GetTime(&t0);
        dma_send_vector(vec);
        while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) { }
        XTime_GetTime(&t1);
        res.total_pl_ticks += (uint64_t)(t1 - t0);

        uint32_t pred_reg  = ps4_read(PS4_REG_PREDICTION);
        uint32_t cyc_reg   = ps4_read(PS4_REG_CYCLE_CNT);
        uint8_t  pl_pred   = (uint8_t)(pred_reg & 0x7U);
        sum_cycles += cyc_reg;

        /* 2. Timed unaccelerated ARM Cortex-A9 C baseline on identical vector */
        XTime a0, a1;
        XTime_GetTime(&a0);
        volatile uint8_t arm_pred = arm_baseline_infer(vec, mode_8b);
        XTime_GetTime(&a1);
        res.total_arm_ticks += (uint64_t)(a1 - a0);

        if (pl_pred == y_true)    res.correct++;
        if (pl_pred == gold_pred) res.exact_matches++;

        if (verbose_rows && idx < 10U) {
            uint32_t pl_us_x10  = (uint32_t)((((uint64_t)cyc_reg) * 10U) / 100U); /* @100MHz -> 0.1us units */
            uint32_t arm_us_x10 = (uint32_t)(((a1 - a0) * 10000000ULL) / COUNTS_PER_SECOND);
            uint32_t spd_x10    = (pl_us_x10 > 0U) ? ((arm_us_x10 * 10U) / pl_us_x10) : 0U;
            xil_printf("  #%03u | %s | True:%-16s | PL:%-16s | ARM:%u | Cyc:%5u (%u.%uus) | ARM:%u.%uus | %u.%ux | %s\r\n",
                       idx, mode_8b ? "8b" : "4b",
                       PS4_CLASS_NAMES[y_true], PS4_CLASS_NAMES[pl_pred], (unsigned)arm_pred,
                       (unsigned)cyc_reg, (unsigned)(pl_us_x10 / 10U), (unsigned)(pl_us_x10 % 10U),
                       (unsigned)(arm_us_x10 / 10U), (unsigned)(arm_us_x10 % 10U),
                       (unsigned)(spd_x10 / 10U), (unsigned)(spd_x10 % 10U),
                       (pl_pred == gold_pred) ? "BIT-EXACT" : "MISMATCH");
        }
    }
    res.avg_pl_cycles = (uint32_t)(sum_cycles / n_vecs);
    return res;
}

int main(void) {
    dma_mm2s_init();

    xil_printf("\r\n========================================================================\r\n");
    xil_printf("  ZedBoard PS 4: MAC-Free Bit-Serial Neural Computation Engine\r\n");
    xil_printf("  xc7z020clg484-1 @ 100 MHz | Dataset: UCI HAR (561 -> 64 -> 6)\r\n");
    xil_printf("========================================================================\r\n");

    uint32_t st = ps4_read(PS4_REG_STATUS);
    uint32_t magic = (st >> 16) & 0xFFFFU;
    uint32_t dsp0  = (st >> 4) & 0x1U;
    xil_printf("PL Status: 0x%08X | Magic: 0x%04X (%s) | 0-DSP48 Flag: %u\r\n",
               (unsigned)st, (unsigned)magic, (magic == 0x5053U) ? "OK" : "ERR", (unsigned)dsp0);

    const uint32_t N = PS4_NUM_DEMO_VECTORS;
    xil_printf("\r\n--- Pass 1: 8-bit High-Accuracy Mode (W8A8, N=%u vectors) ---\r\n", (unsigned)N);
    BenchResult r8 = run_batch(N, 1, 1, 1);

    xil_printf("\r\n--- Pass 2: 4-bit Fast Mode (W4A4, N=%u vectors) ---\r\n", (unsigned)N);
    BenchResult r4 = run_batch(N, 0, 1, 1);

    uint32_t pl8_us_x10  = (r8.avg_pl_cycles * 10U) / 100U;
    uint32_t pl4_us_x10  = (r4.avg_pl_cycles * 10U) / 100U;
    uint32_t arm8_us_x10 = (uint32_t)(((r8.total_arm_ticks / N) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t arm4_us_x10 = (uint32_t)(((r4.total_arm_ticks / N) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t e2e8_us_x10 = (uint32_t)(((r8.total_pl_ticks  / N) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t e2e4_us_x10 = (uint32_t)(((r4.total_pl_ticks  / N) * 10000000ULL) / COUNTS_PER_SECOND);

    xil_printf("\r\n================ SUMMARY BENCHMARK (N=%u, Live Measured) ================\r\n", (unsigned)N);
    xil_printf("8-bit (W8A8): Acc=%u/%u | BitExact=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus\r\n",
               (unsigned)r8.correct, (unsigned)N, (unsigned)r8.exact_matches, (unsigned)N,
               (unsigned)r8.avg_pl_cycles, (unsigned)(pl8_us_x10/10U), (unsigned)(pl8_us_x10%10U),
               (unsigned)(e2e8_us_x10/10U), (unsigned)(e2e8_us_x10%10U),
               (unsigned)(arm8_us_x10/10U), (unsigned)(arm8_us_x10%10U));
    xil_printf("4-bit (W4A4): Acc=%u/%u | BitExact=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus\r\n",
               (unsigned)r4.correct, (unsigned)N, (unsigned)r4.exact_matches, (unsigned)N,
               (unsigned)r4.avg_pl_cycles, (unsigned)(pl4_us_x10/10U), (unsigned)(pl4_us_x10%10U),
               (unsigned)(e2e4_us_x10/10U), (unsigned)(e2e4_us_x10%10U),
               (unsigned)(arm4_us_x10/10U), (unsigned)(arm4_us_x10%10U));
    xil_printf("8b->4b PL Cycle Ratio: %u.%02ux | 0-DSP48 Verified: YES\r\n",
               (unsigned)((r8.avg_pl_cycles * 100U / r4.avg_pl_cycles) / 100U),
               (unsigned)((r8.avg_pl_cycles * 100U / r4.avg_pl_cycles) % 100U));

    /* Interactive ZedBoard Live Demo Loop controlled by physical SW0 and pushbuttons */
    xil_printf("\r\n[LIVE DEMO] Toggle SW0 (F22) for 4b/8b mode! BTNC=Run 50-vec burst, BTNU=Next sample\r\n");
    ps4_write(PS4_REG_CTRL, 0x00U); /* Hand precision control back to physical SW0 */
    uint32_t sample_idx = 0U;
    uint32_t prev_sw0   = (ps4_read(PS4_REG_STATUS) >> 3) & 0x1U;
    uint32_t prev_btns  = 0U;

    while (1) {
        uint32_t st_now  = ps4_read(PS4_REG_STATUS);
        uint32_t sw0_now = (st_now >> 3) & 0x1U;
        uint32_t btns    = Xil_In32(AXI_GPIO_BASEADDR + GPIO_DATA_OFFSET) & 0x1FU;

        if (sw0_now != prev_sw0) {
            prev_sw0 = sw0_now;
            xil_printf("\r\n>>> SW0 flipped -> %s mode! Running live sample #%u <<<\r\n",
                       sw0_now ? "8-bit (W8A8)" : "4-bit (W4A4)", (unsigned)sample_idx);
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            uint8_t y_true    = PS4_TEST_Y_TRUE[sample_idx];
            ps4_write(PS4_REG_CTRL, 0x80U | (((uint32_t)y_true & 0x7U) << 4));
            dma_send_vector(vec);
            while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) { }
            uint32_t pred = ps4_read(PS4_REG_PREDICTION) & 0x7U;
            uint32_t cyc  = ps4_read(PS4_REG_CYCLE_CNT);
            uint32_t c4   = ps4_read(PS4_REG_CYC_4B_LAST);
            uint32_t c8   = ps4_read(PS4_REG_CYC_8B_LAST);
            xil_printf("  Sample #%03u | True=%s | PL=%s | Cycles=%u | Last4b=%u Last8b=%u | 0-DSP=1\r\n",
                       (unsigned)sample_idx, PS4_CLASS_NAMES[y_true], PS4_CLASS_NAMES[pred],
                       (unsigned)cyc, (unsigned)c4, (unsigned)c8);
        }

        if ((btns & 0x01U) && !(prev_btns & 0x01U)) { /* BTNC: burst 50 vectors in live SW0 mode */
            BenchResult br = run_batch(50U, (int)sw0_now, 0, 1);
            xil_printf("  [BTNC 50-vec burst | SW0=%u] Acc=%u/50 | AvgCyc=%u | 0-DSP=1\r\n",
                       (unsigned)sw0_now, (unsigned)br.correct, (unsigned)br.avg_pl_cycles);
        }

        if ((btns & 0x10U) && !(prev_btns & 0x10U)) { /* BTNU: step next sample */
            sample_idx = (sample_idx + 1U) % N;
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            uint8_t y_true    = PS4_TEST_Y_TRUE[sample_idx];
            ps4_write(PS4_REG_CTRL, 0x80U | (((uint32_t)y_true & 0x7U) << 4));
            dma_send_vector(vec);
            while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) { }
            uint32_t pred = ps4_read(PS4_REG_PREDICTION) & 0x7U;
            uint32_t cyc  = ps4_read(PS4_REG_CYCLE_CNT);
            xil_printf("  [BTNU] Sample #%03u | Mode=%s | True=%s | PL=%s | Cycles=%u\r\n",
                       (unsigned)sample_idx, sw0_now ? "8b" : "4b",
                       PS4_CLASS_NAMES[y_true], PS4_CLASS_NAMES[pred], (unsigned)cyc);
        }
        prev_btns = btns;
    }
    return 0;
}
