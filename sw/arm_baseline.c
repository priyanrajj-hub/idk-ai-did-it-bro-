/*
 * What is this file?
 * Plain unaccelerated ARM Cortex-A9 integer Multi-Layer Perceptron (MLP) baseline
 * and embedded dataset/model store. It computes the exact same 561 -> 64 -> 6
 * integer network (including Rectified Linear Unit (ReLU), arithmetic right shift,
 * saturation, and Argument of the Maximum (ArgMax)) as the FPGA Programmable Logic (PL)
 * accelerator so we can measure honest ARM software latency using the Cortex-A9
 * Global Timer (fixed for Vitis 2026.1 xiltimer lazy initialization).
 */

#include "xil_io.h"
#include "sleep.h"
#include "ps4_sw.h"
#include "model_data.h"

/* Portable exact floor-division arithmetic right shift matching Python >> and Verilog >>> */
static inline int32_t arith_rshift(int32_t v, int s) {
    if (s <= 0) {
        return v;
    }
    if (v >= 0) {
        return v >> s;
    }
    int32_t mag = -v;
    int32_t round_up = (1 << s) - 1;
    return -((mag + round_up) >> s);
}

void global_timer_ensure_started(void) {
    /*
     * Vitis 2026.1 xiltimer (globaltimer_sleep_zynq.c) only initializes the
     * Cortex-A9 Global Timer lazily on the first sleep/usleep call. Calling
     * usleep(1) sets IsSleepTimerStarted = TRUE so later sleeps do not reset
     * the counter, and the direct register check ensures bit 0 (Timer Enable)
     * is active at 0xF8F00208 before XTime_GetTime() is ever called.
     */
    usleep(1);
    if ((Xil_In32(GTIMER_CTRL_ADDR) & 0x1U) == 0U) {
        Xil_Out32(GTIMER_CTRL_ADDR, 0x0U);
        Xil_Out32(GTIMER_CNT_LO_ADDR, 0x0U);
        Xil_Out32(GTIMER_CNT_HI_ADDR, 0x0U);
        Xil_Out32(GTIMER_CTRL_ADDR, 0x1U);
    }

    /* Confirm the 64-bit Global Timer counter is actively advancing */
    XTime t0 = 0ULL;
    XTime t1 = 0ULL;
    XTime_GetTime(&t0);
    for (volatile uint32_t spin = 0U; spin < 64U; ++spin) {
        __asm__ volatile("nop");
    }
    XTime_GetTime(&t1);
    if (t1 == t0) {
        Xil_Out32(GTIMER_CTRL_ADDR, 0x1U);
    }
}

uint8_t arm_baseline_infer(const int8_t *x_vec, int mode_8b, int8_t *logits_out) {
    int32_t h1[PS4_N_OUT1];
    const int32_t h_max   = mode_8b ? 255 : 15;
    const int32_t out_min = mode_8b ? -128 : -8;
    const int32_t out_max = mode_8b ? 127 : 7;
    const int shift1 = mode_8b ? PS4_SHIFT1_8B : PS4_SHIFT1_4B;
    const int shift2 = mode_8b ? PS4_SHIFT2_8B : PS4_SHIFT2_4B;

    /* Layer 1 (FC1): 561 -> 64 + ReLU + power-of-two right shift + saturate */
    for (int j = 0; j < (int)PS4_N_OUT1; ++j) {
        int32_t acc = mode_8b ? PS4_B1_8B[j] : PS4_B1_4B[j];
        const int8_t *w_row = mode_8b ? PS4_W1_8B[j] : PS4_W1_4B[j];
        for (int i = 0; i < (int)PS4_N_IN1; ++i) {
            acc += (int32_t)x_vec[i] * (int32_t)w_row[i];
        }
        if (acc < 0) {
            acc = 0;
        }
        acc >>= shift1;
        if (acc > h_max) {
            acc = h_max;
        }
        h1[j] = acc;
    }

    /* Layer 2 (FC2): 64 -> 6 + floor right shift + saturate + deterministic ArgMax */
    int32_t best_logit = -2147483647;
    uint8_t best_cls   = 0U;
    for (int c = 0; c < (int)PS4_N_OUT2; ++c) {
        int32_t acc = mode_8b ? PS4_B2_8B[c] : PS4_B2_4B[c];
        const int8_t *w_row = mode_8b ? PS4_W2_8B[c] : PS4_W2_4B[c];
        for (int i = 0; i < (int)PS4_N_IN2; ++i) {
            acc += h1[i] * (int32_t)w_row[i];
        }
        acc = arith_rshift(acc, shift2);
        if (acc < out_min) {
            acc = out_min;
        }
        if (acc > out_max) {
            acc = out_max;
        }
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

uint8_t arm_baseline_timed(const int8_t *x_vec, int mode_8b, int8_t *logits_out, uint64_t *ticks_out) {
    XTime a0 = 0ULL;
    XTime a1 = 0ULL;

    XTime_GetTime(&a0);
    __asm__ volatile("" ::: "memory");
    volatile uint8_t pred = arm_baseline_infer(x_vec, mode_8b, logits_out);
    __asm__ volatile("" ::: "memory");
    XTime_GetTime(&a1);

    if (ticks_out != NULL) {
        *ticks_out = (uint64_t)(a1 - a0);
    }
    return pred;
}

const int8_t *ps4_get_test_vec(uint32_t idx, int mode_8b) {
    if (idx >= PS4_NUM_DEMO_VECTORS) {
        idx = PS4_NUM_DEMO_VECTORS - 1U;
    }
    return mode_8b ? PS4_TEST_X_8B[idx] : PS4_TEST_X_4B[idx];
}

uint8_t ps4_get_y_true(uint32_t idx) {
    if (idx >= PS4_NUM_DEMO_VECTORS) {
        idx = PS4_NUM_DEMO_VECTORS - 1U;
    }
    return PS4_TEST_Y_TRUE[idx];
}

uint8_t ps4_get_gold_pred(uint32_t idx, int mode_8b) {
    if (idx >= PS4_NUM_DEMO_VECTORS) {
        idx = PS4_NUM_DEMO_VECTORS - 1U;
    }
    return mode_8b ? PS4_GOLD_PRED_8B[idx] : PS4_GOLD_PRED_4B[idx];
}

const char *ps4_get_class_name(uint32_t cls) {
    if (cls >= PS4_N_CLASSES) {
        return "UNKNOWN";
    }
    return PS4_CLASS_NAMES[cls];
}
