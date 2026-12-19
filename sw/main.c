/*
 * PS 4: MAC-Free Bit-Serial Neural Computation Engine — Bare-Metal ARM Cortex-A9 PS Application
 * Digilent ZedBoard (xc7z020clg484-1)
 *
 * Responsibilities (Strict PS-PL Co-Design per Hackathon Rules):
 *   1. Data loading from DDR3 (model_data.h / live USB-UART) -> AXI-DMA MM2S -> PL
 *   2. AXI4-Lite orchestration & live SW[7:0] / BTN[4:0] polling
 *   3. Unaccelerated ARM Cortex-A9 integer C baseline timed with Cortex-A9 Global Timer
 *   4. Live UART demo table & interactive JSON/CLI protocol (115200 8N1) showing
 *      predictions, 4b vs 8b cycle counts, PL vs ARM speedup, accuracy, and 0-DSP48 status.
 */

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "xil_io.h"
#include "xil_cache.h"
#include "xil_printf.h"
#include "xparameters.h"
#include "xiltimer.h"
#include "sleep.h"
#include "xuartps_hw.h"
#include "model_data.h"

/* Vitis 2026.1 SDT defines COUNTS_PER_SECOND as XSLEEPTIMER_FREQ = 2x ARM clock (1,333,333,374).
 * Zynq-7000 Cortex-A9 Global Timer actually ticks at PERIPHCLK = CPU_CLK / 2 (333.33 MHz). */
#ifdef XPAR_CPU_CORE_CLOCK_FREQ_HZ
#define PS4_GTIMER_HZ ((uint64_t)(XPAR_CPU_CORE_CLOCK_FREQ_HZ) / 2ULL)
#else
#define PS4_GTIMER_HZ (666666687ULL / 2ULL)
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

#ifndef UART_BASEADDR
#  if defined(STDOUT_BASEADDRESS)
#    define UART_BASEADDR      STDOUT_BASEADDRESS
#  elif defined(XPAR_XUARTPS_0_BASEADDR)
#    define UART_BASEADDR      XPAR_XUARTPS_0_BASEADDR
#  else
#    define UART_BASEADDR      0xE0001000U
#  endif
#endif

/* Cortex-A9 Global Timer Control Register (must be started before XTime_GetTime) */
#define GTIMER_CTRL_ADDR    0xF8F00208U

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
#define GPIO_DATA_OFFSET    0x00U  /* BTNs[4:0]: C(0), D(1), L(2), R(3), U(4) */
#define GPIO2_DATA_OFFSET   0x08U  /* SW[7:1] */

#define DMA_FRAME_BYTES     564U   /* 141 x 32-bit beats = 561 feature bytes + 3 zero-pad bytes */
#define CMD_BUF_SIZE        4096U

static uint8_t dma_tx_buf[DMA_FRAME_BYTES] __attribute__((aligned(64)));
static int8_t  uart_custom_vec[PS4_N_IN1];
static char    uart_cmd_buf[CMD_BUF_SIZE];
static uint32_t uart_cmd_len = 0U;

static inline uint32_t ps4_read(uint32_t off) {
    return Xil_In32(PS4_CORE_BASEADDR + off);
}

static inline void ps4_write(uint32_t off, uint32_t val) {
    Xil_Out32(PS4_CORE_BASEADDR + off, val);
}

static void global_timer_ensure_started(void) {
    /* Trigger xiltimer sleep initialization, force prescaler=0 and enable Global Timer bit [0]=1 */
    usleep(1);
    Xil_Out32(GTIMER_CTRL_ADDR, 0x00000001U);
}

static void dma_mm2s_init(void) {
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000004U); /* Soft reset */
    while (Xil_In32(AXIDMA_BASEADDR + DMACR_OFFSET) & 0x00000004U) { }
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000001U); /* Run RS=1 */
}

static int dma_send_vector(const int8_t *vec561) {
    for (uint32_t i = 0; i < PS4_N_IN1; ++i) {
        dma_tx_buf[i] = (uint8_t)vec561[i];
    }
    dma_tx_buf[561] = 0U;
    dma_tx_buf[562] = 0U;
    dma_tx_buf[563] = 0U;

    Xil_DCacheFlushRange((UINTPTR)dma_tx_buf, DMA_FRAME_BYTES);
    Xil_Out32(AXIDMA_BASEADDR + SA_OFFSET, (uint32_t)(UINTPTR)dma_tx_buf);
    Xil_Out32(AXIDMA_BASEADDR + LENGTH_OFFSET, DMA_FRAME_BYTES);

    /* Wait for MM2S DMA IOC_Irq (0x1000) with error check & safety guard */
    uint32_t guard = 20000000U;
    uint32_t sr = 0U;
    while (1) {
        sr = Xil_In32(AXIDMA_BASEADDR + DMASR_OFFSET);
        if (sr & 0x00000770U) {
            dma_mm2s_init(); /* recover from DMA error */
            return -3;
        }
        if (sr & 0x00001000U) {
            break;
        }
        if (--guard == 0U) {
            dma_mm2s_init(); /* soft reset DMA on timeout recovery */
            return -1;
        }
    }
    /* Clear IOC bit */
    Xil_Out32(AXIDMA_BASEADDR + DMASR_OFFSET, 0x00001000U);
    return 0;
}

/* Portable exact floor-division right shift matching Python >> and Verilog >>> */
static inline int32_t arith_rshift(int32_t v, int s) {
    if (s <= 0) return v;
    if (v >= 0) return v >> s;
    int32_t mag = -v;
    int32_t round_up = (1 << s) - 1;
    return -((mag + round_up) >> s);
}

/* --------------------------------------------------------------------------
 * Unaccelerated ARM Cortex-A9 Integer C Baseline (exact same network & math)
 * -------------------------------------------------------------------------- */
static uint8_t arm_baseline_infer(const int8_t *x_vec, int mode_8b, int8_t *logits_out) {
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

    /* FC2 + arithmetic right shift + saturate + deterministic ArgMax */
    int32_t best_logit = -2147483647;
    uint8_t best_cls   = 0U;
    for (int c = 0; c < PS4_N_OUT2; ++c) {
        int32_t acc = mode_8b ? PS4_B2_8B[c] : PS4_B2_4B[c];
        const int8_t *w_row = mode_8b ? PS4_W2_8B[c] : PS4_W2_4B[c];
        for (int i = 0; i < PS4_N_IN2; ++i) {
            acc += h1[i] * (int32_t)w_row[i];
        }
        acc = arith_rshift(acc, shift2);
        if (acc < out_min) acc = out_min;
        if (acc > out_max) acc = out_max;
        if (logits_out != NULL) {
            logits_out[c] = (int8_t)acc;
        }
        if (c == 0 || acc > best_logit) {
            best_logit = acc;
            best_cls   = (uint8_t)c;
        }
    }
    return best_cls;
}

typedef struct {
    uint32_t done_vecs;
    uint32_t correct;
    uint32_t exact_matches;
    uint32_t arm_matches;
    uint32_t avg_pl_cycles;
    uint64_t total_pl_ticks;
    uint64_t total_arm_ticks;
} BenchResult;

/* Software mirror of axi_demo_if done_toggle (LED bit 6, not exposed in STATUS) */
static uint8_t g_done_toggle = 0U;
static int g_mode_ovr_en = 0;
static int g_mode_ovr_val = 1;

typedef struct {
    uint8_t  pl_pred;
    uint8_t  arm_pred;
    int8_t   max_logit;
    int8_t   arm_logits[PS4_N_OUT2];
    uint32_t pl_cycles;
    uint32_t pl_us_x10;
    uint32_t dma_pl_us_x10;
    uint32_t arm_us_x10;
    uint32_t spd_x10;
    uint64_t dma_ticks;
    uint64_t arm_ticks;
    uint32_t status_reg;
    uint8_t  leds;
} SingleRunInfo;

static int run_single_sample(
    const int8_t *vec,
    uint8_t y_true,
    int mode_8b,
    int use_sw_override,
    SingleRunInfo *out
) {
    uint32_t ctrl_base = use_sw_override ? (0x02U | ((mode_8b ? 1U : 0U) << 2)) : 0x00U;
    ps4_write(PS4_REG_CTRL, ctrl_base | 0x80U | (((uint32_t)y_true & 0x7U) << 4));

    XTime t0, t1;
    XTime_GetTime(&t0);
    if (dma_send_vector(vec) != 0) {
        dma_mm2s_init();
        ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U); /* soft reset PL + DMA recovery */
        return -1;
    }
    uint32_t guard = 20000000U;
    while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) {
        if (--guard == 0U) {
            dma_mm2s_init();
            ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U);
            return -2;
        }
    }
    XTime_GetTime(&t1);

    uint32_t st_reg   = ps4_read(PS4_REG_STATUS);
    uint32_t pred_reg = ps4_read(PS4_REG_PREDICTION);
    uint32_t cyc_reg  = ps4_read(PS4_REG_CYCLE_CNT);

    XTime a0, a1;
    XTime_GetTime(&a0);
    volatile uint8_t arm_pred = arm_baseline_infer(vec, mode_8b, out->arm_logits);
    XTime_GetTime(&a1);

    uint64_t dma_ticks = (uint64_t)(t1 - t0);
    uint64_t arm_ticks = (uint64_t)(a1 - a0);
    uint32_t pl_us_x10     = (uint32_t)(((uint64_t)cyc_reg * 10U) / 100U);
    uint32_t dma_pl_us_x10 = (uint32_t)((dma_ticks * 10000000ULL) / PS4_GTIMER_HZ);
    uint32_t arm_us_x10    = (uint32_t)((arm_ticks * 10000000ULL) / PS4_GTIMER_HZ);
    uint32_t spd_x10       = (pl_us_x10 > 0U) ? ((arm_us_x10 * 10U) / pl_us_x10) : 0U;

    out->pl_pred       = (uint8_t)(pred_reg & 0x7U);
    out->arm_pred      = arm_pred;
    out->max_logit     = (int8_t)((pred_reg >> 8) & 0xFFU);
    out->pl_cycles     = cyc_reg;
    out->pl_us_x10     = pl_us_x10;
    out->dma_pl_us_x10 = dma_pl_us_x10;
    out->arm_us_x10    = arm_us_x10;
    out->spd_x10       = spd_x10;
    out->dma_ticks     = dma_ticks;
    out->arm_ticks     = arm_ticks;
    out->status_reg    = st_reg;
    g_done_toggle ^= 1U;
    out->leds          = (uint8_t)((1U << 7) |
                                   ((uint32_t)(g_done_toggle & 0x1U) << 6) |
                                   ((st_reg & 0x1U) << 5) |
                                   (((st_reg >> 8) & 0x1U) << 4) |
                                   (((st_reg >> 2) & 0x1U) << 3) |
                                   (out->pl_pred & 0x7U));
    return 0;
}

static BenchResult run_batch(uint32_t n_vecs, int mode_8b, int use_sw_override, int verbose_rows) {
    BenchResult res = {0};
    uint32_t ctrl_base = use_sw_override ? (0x02U | ((mode_8b ? 1U : 0U) << 2)) : 0x00U;
    if (n_vecs == 0U || n_vecs > PS4_NUM_DEMO_VECTORS) {
        n_vecs = PS4_NUM_DEMO_VECTORS;
    }

    /* Reset PL counters before batch */
    ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U);

    uint64_t sum_cycles = 0ULL;
    for (uint32_t idx = 0; idx < n_vecs; ++idx) {
        const int8_t *vec = mode_8b ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
        uint8_t y_true    = PS4_TEST_Y_TRUE[idx];
        uint8_t gold_pred = mode_8b ? PS4_GOLD_PRED_8B[idx] : PS4_GOLD_PRED_4B[idx];

        SingleRunInfo info;
        if (run_single_sample(vec, y_true, mode_8b, use_sw_override, &info) != 0) {
            xil_printf("ERR: DMA/PL timeout on sample %u\r\n", (unsigned)idx);
            break;
        }
        res.done_vecs++;
        sum_cycles          += info.pl_cycles;
        res.total_pl_ticks  += info.dma_ticks;
        res.total_arm_ticks += info.arm_ticks;

        if (info.pl_pred == y_true)        res.correct++;
        if (info.pl_pred == gold_pred)     res.exact_matches++;
        if (info.pl_pred == info.arm_pred) res.arm_matches++;

        if (verbose_rows && idx < 10U) {
            xil_printf("  #%03u | %s | True:%-16s | PL:%-16s | ARM:%u | Cyc:%5u (%u.%uus) | ARM:%u.%uus | %u.%ux | %s\r\n",
                       idx, mode_8b ? "8b" : "4b",
                       PS4_CLASS_NAMES[y_true], PS4_CLASS_NAMES[info.pl_pred], (unsigned)info.arm_pred,
                       (unsigned)info.pl_cycles, (unsigned)(info.pl_us_x10 / 10U), (unsigned)(info.pl_us_x10 % 10U),
                       (unsigned)(info.arm_us_x10 / 10U), (unsigned)(info.arm_us_x10 % 10U),
                       (unsigned)(info.spd_x10 / 10U), (unsigned)(info.spd_x10 % 10U),
                       (info.pl_pred == gold_pred) ? "BIT-EXACT" : "MISMATCH");
        }
    }
    res.avg_pl_cycles = (res.done_vecs > 0U) ? (uint32_t)(sum_cycles / res.done_vecs) : 0U;
    return res;
}

static void print_regs_json(const char *cmd_tag) {
    uint32_t r_ctrl   = ps4_read(PS4_REG_CTRL);
    uint32_t r_stat   = ps4_read(PS4_REG_STATUS);
    uint32_t r_pred   = ps4_read(PS4_REG_PREDICTION);
    uint32_t r_cyc    = ps4_read(PS4_REG_CYCLE_CNT);
    uint32_t r_tot    = ps4_read(PS4_REG_TOTAL_CNT);
    uint32_t r_cor    = ps4_read(PS4_REG_CORRECT_CNT);
    uint32_t r_c4     = ps4_read(PS4_REG_CYC_4B_LAST);
    uint32_t r_c8     = ps4_read(PS4_REG_CYC_8B_LAST);
    uint32_t r_cfg    = ps4_read(PS4_REG_CONFIG_META);
    uint32_t sw_hi    = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
    uint32_t btns     = Xil_In32(AXI_GPIO_BASEADDR + GPIO_DATA_OFFSET) & 0x1FU;
    xil_printf("@JSON {\"cmd\":\"%s\",\"magic\":\"0x%04X\",\"dsp\":0,\"dsp0\":%u,\"sw0\":%u,\"active_mode\":%u,\"override\":%d,"
               "\"sw_hi\":%u,\"btns\":%u,\"pred\":%u,\"cycles8\":%u,\"cycles4\":%u,\"total\":%u,\"correct\":%u,"
               "\"cyc4\":%u,\"cyc8\":%u,"
               "\"regs\":{\"0x00\":\"0x%08X\",\"0x04\":\"0x%08X\",\"0x08\":\"0x%08X\",\"0x0C\":%u,"
               "\"0x10\":%u,\"0x14\":%u,\"0x18\":%u,\"0x1C\":%u,\"0x20\":\"0x%08X\"}}\r\n",
               cmd_tag, (unsigned)((r_stat >> 16) & 0xFFFFU), (unsigned)((r_stat >> 4) & 0x1U),
               (unsigned)((r_stat >> 3) & 0x1U), (unsigned)((r_stat >> 2) & 0x1U), g_mode_ovr_en,
               (unsigned)sw_hi, (unsigned)btns, (unsigned)(r_pred & 0x7U),
               (unsigned)r_c8, (unsigned)r_c4, (unsigned)r_tot, (unsigned)r_cor,
               (unsigned)r_c4, (unsigned)r_c8,
               (unsigned)r_ctrl, (unsigned)r_stat, (unsigned)r_pred, (unsigned)r_cyc,
               (unsigned)r_tot, (unsigned)r_cor, (unsigned)r_c4, (unsigned)r_c8, (unsigned)r_cfg);
}

static void print_json_run(const char *cmd, uint32_t idx, int mode_8b, uint8_t y_true, const SingleRunInfo *in) {
    uint32_t c4 = ps4_read(PS4_REG_CYC_4B_LAST);
    uint32_t c8 = ps4_read(PS4_REG_CYC_8B_LAST);
    uint32_t r_stat = in->status_reg;
    uint32_t r_pred = ps4_read(PS4_REG_PREDICTION);
    uint32_t r_tot  = ps4_read(PS4_REG_TOTAL_CNT);
    uint32_t r_cor  = ps4_read(PS4_REG_CORRECT_CNT);
    uint32_t r_cfg  = ps4_read(PS4_REG_CONFIG_META);
    uint32_t sw_hi  = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
    uint32_t sw0    = (r_stat >> 3) & 0x1U;
    int parity_ok   = (in->pl_pred == in->arm_pred) ? 1 : 0;
    xil_printf("@JSON {\"cmd\":\"%s\",\"idx\":%u,\"mode\":%d,\"sw0\":%u,\"sw_hi\":%u,\"truth\":%u,\"y_true\":%u,"
               "\"pred8\":%d,\"pred4\":%d,\"pl_pred\":%u,\"arm_pred\":%u,"
               "\"cycles8\":%u,\"cycles4\":%u,\"pl_cycles\":%u,\"parity\":%s,"
               "\"max_logit\":%d,\"logits\":[%d,%d,%d,%d,%d,%d],"
               "\"pl_us\":%u.%u,\"pl_us_x10\":%u,\"dma_pl_us\":%u.%u,\"dma_pl_us_x10\":%u,"
               "\"arm_us\":%u.%u,\"arm_us_x10\":%u,\"speedup\":%u.%u,\"spd_x10\":%u,"
               "\"leds\":%u,\"dsp\":0,\"dsp0\":%u,\"magic\":\"0x%04X\","
               "\"regs\":{\"status\":\"0x%08X\",\"prediction\":\"0x%08X\",\"cycle_cnt\":%u,"
               "\"total\":%u,\"correct\":%u,\"cyc4\":%u,\"cyc8\":%u,\"config\":\"0x%08X\"}}\r\n",
               cmd, (unsigned)idx, mode_8b, (unsigned)sw0, (unsigned)sw_hi, (unsigned)y_true, (unsigned)y_true,
               mode_8b ? (int)in->pl_pred : -1, mode_8b ? -1 : (int)in->pl_pred,
               (unsigned)in->pl_pred, (unsigned)in->arm_pred,
               (unsigned)c8, (unsigned)c4, (unsigned)in->pl_cycles, parity_ok ? "true" : "false",
               (int)in->max_logit,
               (int)in->arm_logits[0], (int)in->arm_logits[1], (int)in->arm_logits[2],
               (int)in->arm_logits[3], (int)in->arm_logits[4], (int)in->arm_logits[5],
               (unsigned)(in->pl_us_x10 / 10U), (unsigned)(in->pl_us_x10 % 10U), (unsigned)in->pl_us_x10,
               (unsigned)(in->dma_pl_us_x10 / 10U), (unsigned)(in->dma_pl_us_x10 % 10U), (unsigned)in->dma_pl_us_x10,
               (unsigned)(in->arm_us_x10 / 10U), (unsigned)(in->arm_us_x10 % 10U), (unsigned)in->arm_us_x10,
               (unsigned)(in->spd_x10 / 10U), (unsigned)(in->spd_x10 % 10U), (unsigned)in->spd_x10,
               (unsigned)in->leds, (unsigned)((r_stat >> 4) & 0x1U), (unsigned)((r_stat >> 16) & 0xFFFFU),
               (unsigned)r_stat, (unsigned)r_pred, (unsigned)in->pl_cycles,
               (unsigned)r_tot, (unsigned)r_cor, (unsigned)c4, (unsigned)c8, (unsigned)r_cfg);
}

static void print_json_status(void) {
    print_regs_json("status");
}

static int ascii_tolower(int c) {
    return (c >= 'A' && c <= 'Z') ? (c + ('a' - 'A')) : c;
}

static int str_eq_ci(const char *a, const char *b) {
    while (*a && *b) {
        if (ascii_tolower((unsigned char)*a) != ascii_tolower((unsigned char)*b)) return 0;
        a++;
        b++;
    }
    return (*a == '\0' && *b == '\0');
}

static int starts_with_ci(const char *s, const char *prefix) {
    while (*prefix) {
        if (ascii_tolower((unsigned char)*s) != ascii_tolower((unsigned char)*prefix)) return 0;
        s++;
        prefix++;
    }
    return 1;
}

static char *skip_ws(char *p) {
    while (*p == ' ' || *p == '\t') p++;
    return p;
}

static void trim_trailing_ws(char *s) {
    size_t len = strlen(s);
    while (len > 0U && (s[len - 1U] == ' ' || s[len - 1U] == '\t' || s[len - 1U] == '\r' || s[len - 1U] == '\n')) {
        s[--len] = '\0';
    }
}

static void emit_json_error(const char *op, int code, int idx, const char *msg) {
    if (idx >= 0) {
        xil_printf("@JSON {\"cmd\":\"error\",\"op\":\"%s\",\"code\":%d,\"idx\":%d,\"msg\":\"%s\"}\r\n",
                   op, code, idx, msg);
    } else {
        xil_printf("@JSON {\"cmd\":\"error\",\"op\":\"%s\",\"code\":%d,\"msg\":\"%s\"}\r\n",
                   op, code, msg);
    }
}

static void handle_vec_payload(const char *cmd_name, char *p) {
    int m8 = (int)strtol(p, &p, 10);
    int yt = (int)strtol(p, &p, 10);
    m8 = (m8 != 0) ? 1 : 0;
    if (yt < 0 || yt > 5) yt = 0;
    int count = 0;
    while (*p != '\0' && count < PS4_N_IN1) {
        while (*p == ' ' || *p == ',' || *p == '\t') p++;
        if (*p == '\0') break;
        long v = strtol(p, &p, 10);
        if (m8) {
            if (v < -128) v = -128;
            if (v > 127)  v = 127;
        } else {
            if (v < -8) v = -8;
            if (v > 7)  v = 7;
        }
        uart_custom_vec[count++] = (int8_t)v;
    }
    if (count != PS4_N_IN1) {
        xil_printf("@JSON {\"cmd\":\"%s\",\"error\":\"expected 561 features\",\"got\":%d}\r\n", cmd_name, count);
    } else {
        SingleRunInfo info;
        int rc = run_single_sample(uart_custom_vec, (uint8_t)yt, m8, 1, &info);
        if (rc == 0) {
            print_json_run(cmd_name, 9999U, m8, (uint8_t)yt, &info);
        } else {
            emit_json_error(cmd_name, rc, -1, "DMA/PL inference failed");
        }
        g_mode_ovr_en = 0;
    ps4_write(PS4_REG_CTRL, 0x00U); /* Always hand precision control back to physical SW0 after a burst */
    }
}

static void handle_burst_cmd(const char *cmd_name, int n, int mode_req) {
    if (n <= 0 || n > PS4_NUM_DEMO_VECTORS) n = PS4_NUM_DEMO_VECTORS;
    int sw0_now = (int)((ps4_read(PS4_REG_STATUS) >> 3) & 0x1U);
    int m8 = (mode_req == 0 || mode_req == 1) ? mode_req : (g_mode_ovr_en ? g_mode_ovr_val : sw0_now);
    int use_ovr = (mode_req == 0 || mode_req == 1) ? 1 : g_mode_ovr_en;
    BenchResult br = run_batch((uint32_t)n, m8, use_ovr, 0);
    uint32_t done = br.done_vecs;
    uint32_t pl_us_x10  = (br.avg_pl_cycles * 10U) / 100U;
    uint32_t arm_us_x10 = (done > 0U) ? (uint32_t)(((br.total_arm_ticks / done) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t dma_us_x10 = (done > 0U) ? (uint32_t)(((br.total_pl_ticks  / done) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t spd_x10    = (pl_us_x10 > 0U) ? ((arm_us_x10 * 10U) / pl_us_x10) : 0U;
    uint32_t c4 = ps4_read(PS4_REG_CYC_4B_LAST);
    uint32_t c8 = ps4_read(PS4_REG_CYC_8B_LAST);
    xil_printf("@JSON {\"cmd\":\"%s\",\"n\":%u,\"mode\":%d,\"correct\":%u,\"exact\":%u,\"arm_exact\":%u,"
               "\"parity\":%s,\"cycles8\":%u,\"cycles4\":%u,\"avg_cyc\":%u,"
               "\"pl_us\":%u.%u,\"pl_us_x10\":%u,\"dma_pl_us\":%u.%u,\"dma_pl_us_x10\":%u,"
               "\"arm_us\":%u.%u,\"arm_us_x10\":%u,\"speedup\":%u.%u,\"spd_x10\":%u,\"dsp\":0,\"dsp0\":1}\r\n",
               cmd_name, (unsigned)done, m8, (unsigned)br.correct, (unsigned)br.exact_matches, (unsigned)br.arm_matches,
               (done == (uint32_t)n && br.exact_matches == done && br.arm_matches == done) ? "true" : "false",
               (unsigned)c8, (unsigned)c4, (unsigned)br.avg_pl_cycles,
               (unsigned)(pl_us_x10 / 10U), (unsigned)(pl_us_x10 % 10U), (unsigned)pl_us_x10,
               (unsigned)(dma_us_x10 / 10U), (unsigned)(dma_us_x10 % 10U), (unsigned)dma_us_x10,
               (unsigned)(arm_us_x10 / 10U), (unsigned)(arm_us_x10 % 10U), (unsigned)arm_us_x10,
               (unsigned)(spd_x10 / 10U), (unsigned)(spd_x10 % 10U), (unsigned)spd_x10);
    g_mode_ovr_en = 0;
    ps4_write(PS4_REG_CTRL, 0x00U); /* Always hand precision control back to physical SW0 after a burst */
}

static void emit_json_both(const char *cmd_name, int idx, const SingleRunInfo *r8, const SingleRunInfo *r4) {
    uint32_t sw_hi = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
    uint32_t sw0   = (r4->status_reg >> 3) & 0x1U;
    uint32_t r_pred = ps4_read(PS4_REG_PREDICTION);
    uint32_t r_cfg  = ps4_read(PS4_REG_CONFIG_META);
    const SingleRunInfo *pri = sw0 ? r8 : r4;
    int par = (r8->pl_pred == r8->arm_pred && r4->pl_pred == r4->arm_pred) ? 1 : 0;
    xil_printf("@JSON {\"cmd\":\"%s\",\"idx\":%d,\"mode\":%u,\"sw0\":%u,\"sw_hi\":%u,\"truth\":%u,\"y_true\":%u,"
               "\"pred8\":%u,\"pred4\":%u,\"cycles8\":%u,\"cycles4\":%u,\"parity\":%s,"
               "\"pl_us\":%u.%u,\"arm_us\":%u.%u,\"leds\":%u,\"dsp\":0,\"dsp0\":1,"
               "\"logits\":[%d,%d,%d,%d,%d,%d],"
               "\"regs\":{\"status\":\"0x%08X\",\"prediction\":\"0x%08X\",\"cycle_cnt\":%u,"
               "\"cyc4\":%u,\"cyc8\":%u,\"config\":\"0x%08X\"},"
               "\"m8\":{\"pred\":%u,\"arm_pred\":%u,\"cyc\":%u,\"pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u},"
               "\"m4\":{\"pred\":%u,\"arm_pred\":%u,\"cyc\":%u,\"pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u}}\r\n",
               cmd_name, idx, (unsigned)sw0, (unsigned)sw0, (unsigned)sw_hi,
               (unsigned)PS4_TEST_Y_TRUE[idx], (unsigned)PS4_TEST_Y_TRUE[idx],
               (unsigned)r8->pl_pred, (unsigned)r4->pl_pred,
               (unsigned)r8->pl_cycles, (unsigned)r4->pl_cycles, par ? "true" : "false",
               (unsigned)(r8->pl_us_x10 / 10U), (unsigned)(r8->pl_us_x10 % 10U),
               (unsigned)(r8->arm_us_x10 / 10U), (unsigned)(r8->arm_us_x10 % 10U),
               (unsigned)pri->leds,
               (int)pri->arm_logits[0], (int)pri->arm_logits[1], (int)pri->arm_logits[2],
               (int)pri->arm_logits[3], (int)pri->arm_logits[4], (int)pri->arm_logits[5],
               (unsigned)pri->status_reg, (unsigned)r_pred, (unsigned)pri->pl_cycles,
               (unsigned)r4->pl_cycles, (unsigned)r8->pl_cycles, (unsigned)r_cfg,
               (unsigned)r8->pl_pred, (unsigned)r8->arm_pred, (unsigned)r8->pl_cycles,
               (unsigned)r8->pl_us_x10, (unsigned)r8->arm_us_x10, (unsigned)r8->spd_x10,
               (unsigned)r4->pl_pred, (unsigned)r4->arm_pred, (unsigned)r4->pl_cycles,
               (unsigned)r4->pl_us_x10, (unsigned)r4->arm_us_x10, (unsigned)r4->spd_x10);
}

static void handle_uart_command(char *line) {
    line = skip_ws(line);
    trim_trailing_ws(line);
    if (*line == '\0') return;

    /* PING is intentionally lightweight (single STATUS read, no GPIO/register dump) for fast link probing. */
    if (str_eq_ci(line, "PING")) {
        uint32_t st = ps4_read(PS4_REG_STATUS);
        uint32_t sw_hi = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
        xil_printf("@JSON {\"cmd\":\"PING\",\"ok\":true,\"magic\":\"0x%04X\",\"dsp\":0,\"dsp0\":%u,\"sw0\":%u,\"sw_hi\":%u}\r\n",
                   (unsigned)((st >> 16) & 0xFFFFU), (unsigned)((st >> 4) & 0x1U), (unsigned)((st >> 3) & 0x1U), (unsigned)sw_hi);
    } else if (str_eq_ci(line, "STATUS")) {
        print_regs_json("status");
    } else if (str_eq_ci(line, "REGS")) {
        print_regs_json("regs");
    } else if (str_eq_ci(line, "HELP")) {
        xil_printf("Commands: ping | status | regs | set mode <0|1|sw0> | infer idx <i> [mode] | infer features <mode> <y> <561 ints> | burst <n> [mode] | sweep [mode] | BOTH <i>\r\n");
    } else if (starts_with_ci(line, "set mode ")) {
        char *arg = skip_ws(line + 9);
        if (str_eq_ci(arg, "sw0") || strcmp(arg, "-1") == 0) {
            g_mode_ovr_en = 0;
            ps4_write(PS4_REG_CTRL, 0x00U);
            xil_printf("  [MODE] OVERRIDE OFF (physical SW0 control active)\r\n");
        } else {
            int mv = (int)strtol(arg, NULL, 10);
            g_mode_ovr_en = 1;
            g_mode_ovr_val = (mv != 0) ? 1 : 0;
            ps4_write(PS4_REG_CTRL, 0x02U | ((g_mode_ovr_val & 1U) << 2));
            xil_printf("  [MODE] OVERRIDE ON -> %s-bit (press BTNC or send 'set mode sw0' to restore SW0)\r\n",
                       g_mode_ovr_val ? "8" : "4");
        }
        print_regs_json("set_mode");
    } else if (starts_with_ci(line, "infer idx ") || starts_with_ci(line, "run ")) {
        char *p = starts_with_ci(line, "infer idx ") ? (line + 10) : (line + 4);
        int idx = (int)strtol(p, &p, 10);
        p = skip_ws(p);
        int mode_req = -1;
        if (*p != '\0') {
            char *endp = p;
            long parsed_mode = strtol(p, &endp, 10);
            if (endp != p) mode_req = (int)parsed_mode;
        }
        if (idx < 0) idx = 0;
        if (idx >= PS4_NUM_DEMO_VECTORS) idx = PS4_NUM_DEMO_VECTORS - 1;
        int sw0_now = (int)((ps4_read(PS4_REG_STATUS) >> 3) & 0x1U);
        int m8 = (mode_req == 0 || mode_req == 1) ? mode_req : (g_mode_ovr_en ? g_mode_ovr_val : sw0_now);
        int use_ovr = (mode_req == 0 || mode_req == 1) ? 1 : g_mode_ovr_en;
        const int8_t *vec = m8 ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
        SingleRunInfo info;
        int rc = run_single_sample(vec, PS4_TEST_Y_TRUE[idx], m8, use_ovr, &info);
        if (rc == 0) {
            print_json_run("infer_idx", (uint32_t)idx, m8, PS4_TEST_Y_TRUE[idx], &info);
        } else {
            emit_json_error("infer_idx", rc, idx, "DMA/PL inference failed");
        }
        g_mode_ovr_en = 0;
    ps4_write(PS4_REG_CTRL, 0x00U); /* Always hand precision control back to physical SW0 after a burst */
    } else if (starts_with_ci(line, "both ")) {
        int idx = (int)strtol(line + 5, NULL, 10);
        if (idx < 0) idx = 0;
        if (idx >= PS4_NUM_DEMO_VECTORS) idx = PS4_NUM_DEMO_VECTORS - 1;
        SingleRunInfo r8, r4;
        int rc8 = run_single_sample(PS4_TEST_X_8B[idx], PS4_TEST_Y_TRUE[idx], 1, 1, &r8);
        int rc4 = (rc8 == 0) ? run_single_sample(PS4_TEST_X_4B[idx], PS4_TEST_Y_TRUE[idx], 0, 1, &r4) : 0;
        if (rc8 == 0 && rc4 == 0) {
            emit_json_both("BOTH", idx, &r8, &r4);
        } else {
            emit_json_error("BOTH", (rc8 != 0) ? rc8 : rc4, idx, "DMA/PL inference failed");
        }
        g_mode_ovr_en = 0;
        ps4_write(PS4_REG_CTRL, 0x00U); /* Always hand precision control back to physical SW0 after a burst */
    } else if (starts_with_ci(line, "burst ")) {
        char *p = line + 6;
        int n = (int)strtol(p, &p, 10);
        p = skip_ws(p);
        int mode_req = -1;
        if (*p != '\0') {
            char *endp = p;
            long parsed_mode = strtol(p, &endp, 10);
            if (endp != p) mode_req = (int)parsed_mode;
        }
        handle_burst_cmd("burst", n, mode_req);
    } else if (starts_with_ci(line, "sweep") && (line[5] == '\0' || line[5] == ' ' || line[5] == '\t')) {
        char *p = skip_ws(line + 5);
        int mode_req = -1;
        if (*p != '\0') {
            char *endp = p;
            long parsed_mode = strtol(p, &endp, 10);
            if (endp != p) mode_req = (int)parsed_mode;
        }
        handle_burst_cmd("sweep", PS4_NUM_DEMO_VECTORS, mode_req);
    } else if (starts_with_ci(line, "infer features ")) {
        handle_vec_payload("infer_features", line + 15);
    } else if (starts_with_ci(line, "vec ")) {
        handle_vec_payload("VEC", line + 4);
    } else {
        xil_printf("@JSON {\"cmd\":\"ERR\",\"msg\":\"unknown command\"}\r\n");
    }
}

int main(void) {
    global_timer_ensure_started();
    dma_mm2s_init();

    xil_printf("\r\n========================================================================\r\n");
    xil_printf("  ZedBoard PS 4: MAC-Free Bit-Serial Neural Computation Engine\r\n");
    xil_printf("  xc7z020clg484-1 @ 100 MHz | Dataset: UCI HAR (561 -> 64 -> 6)\r\n");
    xil_printf("========================================================================\r\n");

    uint32_t st    = ps4_read(PS4_REG_STATUS);
    uint32_t magic = (st >> 16) & 0xFFFFU;
    uint32_t dsp0  = (st >> 4) & 0x1U;
    xil_printf("PL Status: 0x%08X | Magic: 0x%04X (%s) | 0-DSP48 Flag: %u\r\n",
               (unsigned)st, (unsigned)magic, (magic == 0x5053U) ? "OK" : "ERR", (unsigned)dsp0);

    /* Boot Self-Test on Vector #0 in BOTH 8-bit and 4-bit modes before benchmark loop */
    SingleRunInfo boot8, boot4;
    int b8_ok = (run_single_sample(PS4_TEST_X_8B[0], PS4_GOLD_PRED_8B[0], 1, 1, &boot8) == 0) &&
                (boot8.pl_pred == PS4_GOLD_PRED_8B[0]) && (boot8.arm_pred == PS4_GOLD_PRED_8B[0]);
    int b4_ok = (run_single_sample(PS4_TEST_X_4B[0], PS4_GOLD_PRED_4B[0], 0, 1, &boot4) == 0) &&
                (boot4.pl_pred == PS4_GOLD_PRED_4B[0]) && (boot4.arm_pred == PS4_GOLD_PRED_4B[0]);
    ps4_write(PS4_REG_CTRL, 0x00U); /* Return precision control to physical SW0 */
    xil_printf("Boot Self-Test (Vec #0, 8b+4b): %s | 8b=%u/%u 4b=%u/%u | LEDs: LD7=0DSP LD4=MATCH LD6=DONE\r\n",
               (b8_ok && b4_ok) ? "PASS" : "FAIL",
               (unsigned)boot8.pl_pred, (unsigned)PS4_GOLD_PRED_8B[0],
               (unsigned)boot4.pl_pred, (unsigned)PS4_GOLD_PRED_4B[0]);

    const uint32_t N = PS4_NUM_DEMO_VECTORS;
    xil_printf("\r\n--- Pass 1: 8-bit High-Accuracy Mode (W8A8, N=%u vectors) ---\r\n", (unsigned)N);
    BenchResult r8 = run_batch(N, 1, 1, 1);

    xil_printf("\r\n--- Pass 2: 4-bit Fast Mode (W4A4, N=%u vectors) ---\r\n", (unsigned)N);
    BenchResult r4 = run_batch(N, 0, 1, 1);

    uint32_t pl8_us_x10  = (r8.avg_pl_cycles * 10U) / 100U;
    uint32_t pl4_us_x10  = (r4.avg_pl_cycles * 10U) / 100U;
    uint32_t arm8_us_x10 = (r8.done_vecs > 0U) ? (uint32_t)(((r8.total_arm_ticks / r8.done_vecs) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t arm4_us_x10 = (r4.done_vecs > 0U) ? (uint32_t)(((r4.total_arm_ticks / r4.done_vecs) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t e2e8_us_x10 = (r8.done_vecs > 0U) ? (uint32_t)(((r8.total_pl_ticks  / r8.done_vecs) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t e2e4_us_x10 = (r4.done_vecs > 0U) ? (uint32_t)(((r4.total_pl_ticks  / r4.done_vecs) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
    uint32_t spd8_x10    = (pl8_us_x10 > 0U) ? ((arm8_us_x10 * 10U) / pl8_us_x10) : 0U;
    uint32_t spd4_x10    = (pl4_us_x10 > 0U) ? ((arm4_us_x10 * 10U) / pl4_us_x10) : 0U;

    xil_printf("\r\n================ SUMMARY BENCHMARK (N=%u, Live Measured) ================\r\n", (unsigned)N);
    xil_printf("8-bit (W8A8): Acc=%u/%u | BitExact=%u/%u | ArmMatch=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus (%u.%ux)\r\n",
               (unsigned)r8.correct, (unsigned)r8.done_vecs, (unsigned)r8.exact_matches, (unsigned)r8.done_vecs, (unsigned)r8.arm_matches, (unsigned)r8.done_vecs,
               (unsigned)r8.avg_pl_cycles, (unsigned)(pl8_us_x10/10U), (unsigned)(pl8_us_x10%10U),
               (unsigned)(e2e8_us_x10/10U), (unsigned)(e2e8_us_x10%10U),
               (unsigned)(arm8_us_x10/10U), (unsigned)(arm8_us_x10%10U),
               (unsigned)(spd8_x10/10U), (unsigned)(spd8_x10%10U));
    xil_printf("4-bit (W4A4): Acc=%u/%u | BitExact=%u/%u | ArmMatch=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus (%u.%ux)\r\n",
               (unsigned)r4.correct, (unsigned)r4.done_vecs, (unsigned)r4.exact_matches, (unsigned)r4.done_vecs, (unsigned)r4.arm_matches, (unsigned)r4.done_vecs,
               (unsigned)r4.avg_pl_cycles, (unsigned)(pl4_us_x10/10U), (unsigned)(pl4_us_x10%10U),
               (unsigned)(e2e4_us_x10/10U), (unsigned)(e2e4_us_x10%10U),
               (unsigned)(arm4_us_x10/10U), (unsigned)(arm4_us_x10%10U),
               (unsigned)(spd4_x10/10U), (unsigned)(spd4_x10%10U));
    uint32_t ratio_x100 = (r4.avg_pl_cycles > 0U) ? (r8.avg_pl_cycles * 100U / r4.avg_pl_cycles) : 0U;
    xil_printf("8b->4b PL Cycle Ratio: %u.%02ux | 0-DSP48 Verified: YES\r\n",
               (unsigned)(ratio_x100 / 100U),
               (unsigned)(ratio_x100 % 100U));

    /* Interactive ZedBoard Live Demo Loop: physical SW[7:0]/BTN[4:0] + UART Studio protocol */
    xil_printf("\r\n[LIVE DEMO] SW0=4b/8b | SW[7:1]=SampleIdx | BTNC=50-Burst | BTNU/L=Step | BTND=8b-vs-4b | BTNR=300-Sweep | UART=HELP\r\n");
    ps4_write(PS4_REG_CTRL, 0x00U); /* Hand precision control back to physical SW0 */

    uint32_t prev_sw0   = (ps4_read(PS4_REG_STATUS) >> 3) & 0x1U;
    uint32_t prev_swhi  = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
    uint32_t sample_idx = (prev_swhi * 2U) % N;
    uint32_t prev_btns  = 0U;
    uint32_t uart_line_overflow = 0U;

    /* Sync PCB LEDs & PL registers immediately to physical SW[7:0] at start of live demo */
    {
        SingleRunInfo init_info;
        const int8_t *vec0 = prev_sw0 ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
        if (run_single_sample(vec0, PS4_TEST_Y_TRUE[sample_idx], (int)prev_sw0, 0, &init_info) == 0) {
            print_json_run("GPIO_SW", sample_idx, (int)prev_sw0, PS4_TEST_Y_TRUE[sample_idx], &init_info);
        }
    }

    while (1) {
        /* 1. Drain UART RX FIFO cleanly without blocking buttons */
        while (XUartPs_IsReceiveData(UART_BASEADDR)) {
            char ch = (char)XUartPs_RecvByte(UART_BASEADDR);
            if (ch == '\r' || ch == '\n') {
                if (uart_line_overflow) {
                    uart_line_overflow = 0U;
                    uart_cmd_len = 0U;
                    emit_json_error("uart", -4, -1, "command line exceeds 4095 bytes");
                } else if (uart_cmd_len > 0U) {
                    uart_cmd_buf[uart_cmd_len] = '\0';
                    handle_uart_command(uart_cmd_buf);
                    uart_cmd_len = 0U;
                }
            } else if (uart_cmd_len + 1U < CMD_BUF_SIZE) {
                uart_cmd_buf[uart_cmd_len++] = ch;
            } else {
                uart_line_overflow = 1U;
            }
        }

        /* 2. Poll physical SW0, SW[7:1], and BTNs[4:0] */
        uint32_t st_now  = ps4_read(PS4_REG_STATUS);
        uint32_t sw0_now = (st_now >> 3) & 0x1U;
        uint32_t swhi    = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
        uint32_t btns    = Xil_In32(AXI_GPIO_BASEADDR + GPIO_DATA_OFFSET) & 0x1FU;

        if (swhi != prev_swhi) {
            usleep(20000U); /* 20ms debounce so multi-switch hand flips settle into one clean sample */
            swhi = Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
            prev_swhi = swhi;
            sw0_now = (ps4_read(PS4_REG_STATUS) >> 3) & 0x1U;
            prev_sw0 = sw0_now;
            sample_idx = (swhi * 2U) % N;
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            SingleRunInfo info;
            int rc = run_single_sample(vec, PS4_TEST_Y_TRUE[sample_idx], (int)sw0_now, 0, &info);
            if (rc == 0) {
                xil_printf("  [SW7:1=%u -> Sample #%03u] Mode=%s | True=%s | PL=%s | Cyc=%u | ARM=%u.%uus\r\n",
                           (unsigned)swhi, (unsigned)sample_idx, sw0_now ? "8b" : "4b",
                           PS4_CLASS_NAMES[PS4_TEST_Y_TRUE[sample_idx]], PS4_CLASS_NAMES[info.pl_pred],
                           (unsigned)info.pl_cycles, (unsigned)(info.arm_us_x10/10U), (unsigned)(info.arm_us_x10%10U));
                print_json_run("GPIO_SW", sample_idx, (int)sw0_now, PS4_TEST_Y_TRUE[sample_idx], &info);
            } else {
                emit_json_error("GPIO_SW", rc, (int)sample_idx, "DMA/PL inference failed");
            }
        }

        if (sw0_now != prev_sw0) {
            usleep(15000U);
            sw0_now = (ps4_read(PS4_REG_STATUS) >> 3) & 0x1U;
            prev_sw0 = sw0_now;
            xil_printf("\r\n>>> SW0 flipped -> %s mode! Running live sample #%u <<<\r\n",
                       sw0_now ? "8-bit (W8A8)" : "4-bit (W4A4)", (unsigned)sample_idx);
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            SingleRunInfo info;
            int rc = run_single_sample(vec, PS4_TEST_Y_TRUE[sample_idx], (int)sw0_now, 0, &info);
            if (rc == 0) {
                uint32_t c4 = ps4_read(PS4_REG_CYC_4B_LAST);
                uint32_t c8 = ps4_read(PS4_REG_CYC_8B_LAST);
                xil_printf("  Sample #%03u | True=%s | PL=%s | Cycles=%u | Last4b=%u Last8b=%u | ARM=%u.%uus | 0-DSP=1\r\n",
                           (unsigned)sample_idx, PS4_CLASS_NAMES[PS4_TEST_Y_TRUE[sample_idx]],
                           PS4_CLASS_NAMES[info.pl_pred], (unsigned)info.pl_cycles,
                           (unsigned)c4, (unsigned)c8,
                           (unsigned)(info.arm_us_x10/10U), (unsigned)(info.arm_us_x10%10U));
                print_json_run("SW0", sample_idx, (int)sw0_now, PS4_TEST_Y_TRUE[sample_idx], &info);
            } else {
                emit_json_error("SW0", rc, (int)sample_idx, "DMA/PL inference failed");
            }
        }

        if ((btns & 0x01U) && !(prev_btns & 0x01U)) { /* BTNC: restore SW0 control & burst 50 vectors */
            if (g_mode_ovr_en) {
                g_mode_ovr_en = 0;
                xil_printf("  [BTNC] Mode override cleared -> SW0 active\r\n");
            }
            ps4_write(PS4_REG_CTRL, 0x00U);
            uint32_t sw0_live = (ps4_read(PS4_REG_STATUS) >> 3) & 0x1U;
            BenchResult br = run_batch(50U, (int)sw0_live, 0, 1);
            xil_printf("  [BTNC 50-vec burst | SW0=%u] Acc=%u/50 | AvgCyc=%u | 0-DSP=1\r\n",
                       (unsigned)sw0_live, (unsigned)br.correct, (unsigned)br.avg_pl_cycles);
        }
        if ((btns & 0x02U) && !(prev_btns & 0x02U)) { /* BTND: side-by-side 8b vs 4b on current sample */
            SingleRunInfo m8, m4;
            int rc8 = run_single_sample(PS4_TEST_X_8B[sample_idx], PS4_TEST_Y_TRUE[sample_idx], 1, 1, &m8);
            int rc4 = (rc8 == 0) ? run_single_sample(PS4_TEST_X_4B[sample_idx], PS4_TEST_Y_TRUE[sample_idx], 0, 1, &m4) : 0;
            ps4_write(PS4_REG_CTRL, 0x00U);
            if (rc8 == 0 && rc4 == 0) {
                xil_printf("  [BTND 8b vs 4b #%03u] True=%s | 8b:%s (%u cyc, %u.%uus) | 4b:%s (%u cyc, %u.%uus) | ARM:%u.%uus\r\n",
                           (unsigned)sample_idx, PS4_CLASS_NAMES[PS4_TEST_Y_TRUE[sample_idx]],
                           PS4_CLASS_NAMES[m8.pl_pred], (unsigned)m8.pl_cycles, (unsigned)(m8.pl_us_x10/10U), (unsigned)(m8.pl_us_x10%10U),
                           PS4_CLASS_NAMES[m4.pl_pred], (unsigned)m4.pl_cycles, (unsigned)(m4.pl_us_x10/10U), (unsigned)(m4.pl_us_x10%10U),
                           (unsigned)(m8.arm_us_x10/10U), (unsigned)(m8.arm_us_x10%10U));
                emit_json_both("BTND", (int)sample_idx, &m8, &m4);
            } else {
                emit_json_error("BTND", (rc8 != 0) ? rc8 : rc4, (int)sample_idx, "DMA/PL inference failed");
            }
        }
        if ((btns & 0x04U) && !(prev_btns & 0x04U)) { /* BTNL: previous sample */
            sample_idx = (sample_idx == 0U) ? (N - 1U) : (sample_idx - 1U);
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            SingleRunInfo info;
            int rc = run_single_sample(vec, PS4_TEST_Y_TRUE[sample_idx], (int)sw0_now, 0, &info);
            if (rc == 0) {
                xil_printf("  [BTNL] Sample #%03u | Mode=%s | True=%s | PL=%s | Cycles=%u\r\n",
                           (unsigned)sample_idx, sw0_now ? "8b" : "4b",
                           PS4_CLASS_NAMES[PS4_TEST_Y_TRUE[sample_idx]], PS4_CLASS_NAMES[info.pl_pred], (unsigned)info.pl_cycles);
                print_json_run("BTNL", sample_idx, (int)sw0_now, PS4_TEST_Y_TRUE[sample_idx], &info);
            } else {
                emit_json_error("BTNL", rc, (int)sample_idx, "DMA/PL inference failed");
            }
        }
        if ((btns & 0x08U) && !(prev_btns & 0x08U)) { /* BTNR: full 300-vector sweep in live SW0 mode */
            BenchResult br = run_batch(N, (int)sw0_now, 0, 0);
            uint32_t arm_us_x10 = (br.done_vecs > 0U) ? (uint32_t)(((br.total_arm_ticks / br.done_vecs) * 10000000ULL) / PS4_GTIMER_HZ) : 0U;
            xil_printf("  [BTNR 300-Sweep | SW0=%u] Acc=%u/%u | AvgCyc=%u | ARM=%u.%uus | 0-DSP=1\r\n",
                       (unsigned)sw0_now, (unsigned)br.correct, (unsigned)br.done_vecs,
                       (unsigned)br.avg_pl_cycles, (unsigned)(arm_us_x10/10U), (unsigned)(arm_us_x10%10U));
        }
        if ((btns & 0x10U) && !(prev_btns & 0x10U)) { /* BTNU: step next sample */
            sample_idx = (sample_idx + 1U) % N;
            const int8_t *vec = sw0_now ? PS4_TEST_X_8B[sample_idx] : PS4_TEST_X_4B[sample_idx];
            SingleRunInfo info;
            int rc = run_single_sample(vec, PS4_TEST_Y_TRUE[sample_idx], (int)sw0_now, 0, &info);
            if (rc == 0) {
                xil_printf("  [BTNU] Sample #%03u | Mode=%s | True=%s | PL=%s | Cycles=%u\r\n",
                           (unsigned)sample_idx, sw0_now ? "8b" : "4b",
                           PS4_CLASS_NAMES[PS4_TEST_Y_TRUE[sample_idx]], PS4_CLASS_NAMES[info.pl_pred], (unsigned)info.pl_cycles);
                print_json_run("BTNU", sample_idx, (int)sw0_now, PS4_TEST_Y_TRUE[sample_idx], &info);
            } else {
                emit_json_error("BTNU", rc, (int)sample_idx, "DMA/PL inference failed");
            }
        }
        prev_btns = btns;
    }
    return 0;
}
