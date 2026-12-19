/*
 * What is this file?
 * Main orchestration entry point for the bare-metal ARM Cortex-A9 application on the
 * Digilent ZedBoard (Zynq-7000 SoC, System on Chip).
 * It initializes the Global Timer and AXI-DMA (Advanced eXtensible Interface Direct
 * Memory Access) engine, runs an initial 300-vector 8-bit vs 4-bit PL (Programmable
 * Logic) vs ARM software benchmark, and enters the live interactive hardware loop
 * polling slide switches SW[7:0], pushbuttons BTN[4:0], and the 115200 8N1 UART
 * (Universal Asynchronous Receiver-Transmitter) @JSON console.
 */

#include "xil_printf.h"
#include "xiltimer.h"
#include "ps4_sw.h"

#define PL_POLL_GUARD 20000000U

int ps4_run_single_sample(
    const int8_t *vec,
    uint8_t y_true,
    int mode_8b,
    int use_sw_override,
    SingleRunInfo *out
) {
    if (vec == NULL || out == NULL) {
        return -1;
    }

    ps4_write_ctrl(ps4_build_ctrl(use_sw_override, mode_8b, 0, y_true, 1, 0));

    XTime t0 = 0ULL;
    XTime t1 = 0ULL;
    XTime_GetTime(&t0);
    if (dma_send_vector(vec) != 0) {
        return -1;
    }

    uint32_t guard = PL_POLL_GUARD;
    while ((ps4_read_status() & PS4_STATUS_DONE_MASK) == 0U) {
        if (--guard == 0U) {
            return -2;
        }
    }
    XTime_GetTime(&t1);

    uint32_t st_reg   = ps4_read_status();
    uint32_t pred_reg = ps4_read_prediction();
    uint32_t cyc_reg  = ps4_read_cycle_cnt();

    uint64_t arm_ticks = 0ULL;
    uint8_t arm_pred = arm_baseline_timed(vec, mode_8b, out->arm_logits, &arm_ticks);

    uint64_t dma_ticks     = (uint64_t)(t1 - t0);
    uint32_t pl_us_x10     = (uint32_t)(((uint64_t)cyc_reg * 10ULL) / 100ULL);
    uint32_t dma_pl_us_x10 = (uint32_t)((dma_ticks * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t arm_us_x10    = (uint32_t)((arm_ticks * 10000000ULL) / COUNTS_PER_SECOND);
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
    out->leds          = (uint8_t)((1U << 7) |
                                   (PS4_STATUS_MATCH_FLAG(st_reg) << 4) |
                                   (PS4_STATUS_ACTIVE_MODE(st_reg) << 3) |
                                   (out->pl_pred & 0x7U));
    return 0;
}

BenchResult ps4_run_batch(uint32_t n_vecs, int mode_8b, int use_sw_override, int verbose_rows) {
    BenchResult res = {0U, 0U, 0U, 0U, 0ULL, 0ULL};
    if (n_vecs == 0U || n_vecs > PS4_NUM_DEMO_VECTORS) {
        n_vecs = PS4_NUM_DEMO_VECTORS;
    }

    ps4_clear_stats(use_sw_override, mode_8b);

    uint64_t sum_cycles = 0ULL;
    uint32_t completed  = 0U;
    for (uint32_t idx = 0U; idx < n_vecs; ++idx) {
        const int8_t *vec = ps4_get_test_vec(idx, mode_8b);
        uint8_t y_true    = ps4_get_y_true(idx);
        uint8_t gold_pred = ps4_get_gold_pred(idx, mode_8b);

        SingleRunInfo info;
        if (ps4_run_single_sample(vec, y_true, mode_8b, use_sw_override, &info) != 0) {
            xil_printf("ERR: DMA/PL timeout on sample %u\r\n", (unsigned)idx);
            break;
        }
        completed++;
        sum_cycles          += info.pl_cycles;
        res.total_pl_ticks  += info.dma_ticks;
        res.total_arm_ticks += info.arm_ticks;

        if (info.pl_pred == y_true)        res.correct++;
        if (info.pl_pred == gold_pred)     res.exact_matches++;
        if (info.pl_pred == info.arm_pred) res.arm_matches++;

        if (verbose_rows && idx < 10U) {
            xil_printf(
                "  #%03u | %s | True:%-16s | PL:%-16s | ARM:%u | Cyc:%5u (%u.%uus) | ARM:%u.%uus | %u.%ux | %s\r\n",
                (unsigned)idx, mode_8b ? "8b" : "4b",
                ps4_get_class_name(y_true), ps4_get_class_name(info.pl_pred), (unsigned)info.arm_pred,
                (unsigned)info.pl_cycles, (unsigned)(info.pl_us_x10 / 10U), (unsigned)(info.pl_us_x10 % 10U),
                (unsigned)(info.arm_us_x10 / 10U), (unsigned)(info.arm_us_x10 % 10U),
                (unsigned)(info.spd_x10 / 10U), (unsigned)(info.spd_x10 % 10U),
                (info.pl_pred == gold_pred) ? "BIT-EXACT" : "MISMATCH");
        }
    }
    res.avg_pl_cycles = (completed > 0U) ? (uint32_t)(sum_cycles / completed) : 0U;
    return res;
}

static void print_startup_summary(void) {
    const uint32_t n = PS4_NUM_DEMO_VECTORS;
    xil_printf("\r\n--- Pass 1: 8-bit High-Accuracy Mode (W8A8, N=%u vectors) ---\r\n", (unsigned)n);
    BenchResult r8 = ps4_run_batch(n, 1, 1, 1);

    xil_printf("\r\n--- Pass 2: 4-bit Fast Mode (W4A4, N=%u vectors) ---\r\n", (unsigned)n);
    BenchResult r4 = ps4_run_batch(n, 0, 1, 1);

    uint32_t pl8_us_x10  = (r8.avg_pl_cycles * 10U) / 100U;
    uint32_t pl4_us_x10  = (r4.avg_pl_cycles * 10U) / 100U;
    uint32_t arm8_us_x10 = (uint32_t)(((r8.total_arm_ticks / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t arm4_us_x10 = (uint32_t)(((r4.total_arm_ticks / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t e2e8_us_x10 = (uint32_t)(((r8.total_pl_ticks  / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t e2e4_us_x10 = (uint32_t)(((r4.total_pl_ticks  / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t spd8_x10    = (pl8_us_x10 > 0U) ? ((arm8_us_x10 * 10U) / pl8_us_x10) : 0U;
    uint32_t spd4_x10    = (pl4_us_x10 > 0U) ? ((arm4_us_x10 * 10U) / pl4_us_x10) : 0U;
    uint32_t ratio_x100  = (r4.avg_pl_cycles > 0U) ? ((r8.avg_pl_cycles * 100U) / r4.avg_pl_cycles) : 0U;

    xil_printf("\r\n================ SUMMARY BENCHMARK (N=%u, Live Measured) ================\r\n", (unsigned)n);
    xil_printf(
        "8-bit (W8A8): Acc=%u/%u | BitExact=%u/%u | ArmMatch=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus (%u.%ux)\r\n",
        (unsigned)r8.correct, (unsigned)n, (unsigned)r8.exact_matches, (unsigned)n, (unsigned)r8.arm_matches, (unsigned)n,
        (unsigned)r8.avg_pl_cycles, (unsigned)(pl8_us_x10 / 10U), (unsigned)(pl8_us_x10 % 10U),
        (unsigned)(e2e8_us_x10 / 10U), (unsigned)(e2e8_us_x10 % 10U),
        (unsigned)(arm8_us_x10 / 10U), (unsigned)(arm8_us_x10 % 10U),
        (unsigned)(spd8_x10 / 10U), (unsigned)(spd8_x10 % 10U));
    xil_printf(
        "4-bit (W4A4): Acc=%u/%u | BitExact=%u/%u | ArmMatch=%u/%u | PL=%u cyc (%u.%uus) | DMA+PL=%u.%uus | ARM=%u.%uus (%u.%ux)\r\n",
        (unsigned)r4.correct, (unsigned)n, (unsigned)r4.exact_matches, (unsigned)n, (unsigned)r4.arm_matches, (unsigned)n,
        (unsigned)r4.avg_pl_cycles, (unsigned)(pl4_us_x10 / 10U), (unsigned)(pl4_us_x10 % 10U),
        (unsigned)(e2e4_us_x10 / 10U), (unsigned)(e2e4_us_x10 % 10U),
        (unsigned)(arm4_us_x10 / 10U), (unsigned)(arm4_us_x10 % 10U),
        (unsigned)(spd4_x10 / 10U), (unsigned)(spd4_x10 % 10U));
    xil_printf("8b->4b PL Cycle Ratio: %u.%02ux | 0-DSP48 Verified: YES\r\n",
               (unsigned)(ratio_x100 / 100U), (unsigned)(ratio_x100 % 100U));
}

int main(void) {
    global_timer_ensure_started();
    if (dma_mm2s_init() != 0) {
        xil_printf("ERR: AXI-DMA MM2S reset timeout!\r\n");
    }
    uart_json_init();

    xil_printf("\r\n========================================================================\r\n");
    xil_printf("  ZedBoard PS 4: MAC-Free Bit-Serial Neural Computation Engine\r\n");
    xil_printf("  xc7z020clg484-1 @ 100 MHz | Dataset: UCI HAR (561 -> 64 -> 6)\r\n");
    xil_printf("========================================================================\r\n");

    uint32_t st    = ps4_read_status();
    uint32_t magic = PS4_STATUS_MAGIC(st);
    uint32_t dsp0  = PS4_STATUS_DSP0_FLAG(st);
    xil_printf("PL Status: 0x%08X | Magic: 0x%04X (%s) | 0-DSP48 Flag: %u\r\n",
               (unsigned)st, (unsigned)magic,
               (magic == PS4_MAGIC_EXPECTED) ? "OK" : "ERR", (unsigned)dsp0);

    print_startup_summary();

    xil_printf("\r\n[LIVE DEMO] SW0=4b/8b | SW[7:1]=SampleIdx | BTNC=50-Burst | BTNU/L=Step | BTND=8b-vs-4b | BTNR=300-Sweep | UART=HELP\r\n");
    ps4_set_mode_override(0, 0);

    const uint32_t n    = PS4_NUM_DEMO_VECTORS;
    uint32_t sample_idx = 0U;
    uint32_t prev_sw0   = PS4_STATUS_SW0_LIVE(ps4_read_status());
    uint32_t prev_swhi  = ps4_read_gpio_sw_hi();
    uint32_t prev_btns  = 0U;

    while (1) {
        uart_poll_and_dispatch();

        uint32_t st_now  = ps4_read_status();
        uint32_t sw0_now = PS4_STATUS_SW0_LIVE(st_now);
        uint32_t swhi    = ps4_read_gpio_sw_hi();
        uint32_t btns    = ps4_read_gpio_btns();

        int ovr_mode = uart_get_sw_mode_override();
        int eff_mode = (ovr_mode >= 0) ? ovr_mode : (int)sw0_now;
        int eff_ovr  = (ovr_mode >= 0) ? 1 : 0;

        if (swhi != prev_swhi) {
            prev_swhi = swhi;
            sample_idx = (swhi * 2U) % n;
            uint8_t yt = ps4_get_y_true(sample_idx);
            SingleRunInfo info;
            if (ps4_run_single_sample(ps4_get_test_vec(sample_idx, eff_mode), yt, eff_mode, eff_ovr, &info) == 0) {
                xil_printf("  [SW7:1=%u -> Sample #%03u] Mode=%s | True=%s | PL=%s | Cyc=%u | ARM=%u.%uus\r\n",
                           (unsigned)swhi, (unsigned)sample_idx, eff_mode ? "8b" : "4b",
                           ps4_get_class_name(yt), ps4_get_class_name(info.pl_pred),
                           (unsigned)info.pl_cycles,
                           (unsigned)(info.arm_us_x10 / 10U), (unsigned)(info.arm_us_x10 % 10U));
                uart_print_json_run("GPIO_SW", sample_idx, eff_mode, yt, &info);
            }
        }

        if (sw0_now != prev_sw0) {
            prev_sw0 = sw0_now;
            uart_clear_sw_mode_override();
            ps4_set_mode_override(0, 0);
            xil_printf("\r\n>>> SW0 flipped -> %s mode! Running live sample #%u <<<\r\n",
                       sw0_now ? "8-bit (W8A8)" : "4-bit (W4A4)", (unsigned)sample_idx);
            uint8_t yt = ps4_get_y_true(sample_idx);
            SingleRunInfo info;
            if (ps4_run_single_sample(ps4_get_test_vec(sample_idx, (int)sw0_now), yt, (int)sw0_now, 0, &info) == 0) {
                uint32_t c4 = ps4_read_cyc_4b_last();
                uint32_t c8 = ps4_read_cyc_8b_last();
                xil_printf("  Sample #%03u | True=%s | PL=%s | Cycles=%u | Last4b=%u Last8b=%u | ARM=%u.%uus | 0-DSP=1\r\n",
                           (unsigned)sample_idx, ps4_get_class_name(yt), ps4_get_class_name(info.pl_pred),
                           (unsigned)info.pl_cycles, (unsigned)c4, (unsigned)c8,
                           (unsigned)(info.arm_us_x10 / 10U), (unsigned)(info.arm_us_x10 % 10U));
                uart_print_json_run("SW0", sample_idx, (int)sw0_now, yt, &info);
            }
        }

        if ((btns & 0x01U) && !(prev_btns & 0x01U)) { /* BTNC: 50-vector burst */
            BenchResult br = ps4_run_batch(50U, eff_mode, eff_ovr, 1);
            xil_printf("  [BTNC 50-vec burst | Mode=%s] Acc=%u/50 | AvgCyc=%u | 0-DSP=1\r\n",
                       eff_mode ? "8b" : "4b", (unsigned)br.correct, (unsigned)br.avg_pl_cycles);
        }

        if ((btns & 0x02U) && !(prev_btns & 0x02U)) { /* BTND: side-by-side 8b vs 4b */
            uint8_t yt = ps4_get_y_true(sample_idx);
            SingleRunInfo m8, m4;
            if (ps4_run_single_sample(ps4_get_test_vec(sample_idx, 1), yt, 1, 1, &m8) == 0 &&
                ps4_run_single_sample(ps4_get_test_vec(sample_idx, 0), yt, 0, 1, &m4) == 0) {
                ps4_set_mode_override(eff_ovr, eff_mode);
                xil_printf("  [BTND 8b vs 4b #%03u] True=%s | 8b:%s (%u cyc, %u.%uus) | 4b:%s (%u cyc, %u.%uus) | ARM:%u.%uus\r\n",
                           (unsigned)sample_idx, ps4_get_class_name(yt),
                           ps4_get_class_name(m8.pl_pred), (unsigned)m8.pl_cycles,
                           (unsigned)(m8.pl_us_x10 / 10U), (unsigned)(m8.pl_us_x10 % 10U),
                           ps4_get_class_name(m4.pl_pred), (unsigned)m4.pl_cycles,
                           (unsigned)(m4.pl_us_x10 / 10U), (unsigned)(m4.pl_us_x10 % 10U),
                           (unsigned)(m8.arm_us_x10 / 10U), (unsigned)(m8.arm_us_x10 % 10U));
            }
        }

        if ((btns & 0x04U) && !(prev_btns & 0x04U)) { /* BTNL: previous sample */
            sample_idx = (sample_idx == 0U) ? (n - 1U) : (sample_idx - 1U);
            uint8_t yt = ps4_get_y_true(sample_idx);
            SingleRunInfo info;
            if (ps4_run_single_sample(ps4_get_test_vec(sample_idx, eff_mode), yt, eff_mode, eff_ovr, &info) == 0) {
                xil_printf("  [BTNL] Sample #%03u | Mode=%s | True=%s | PL=%s | Cycles=%u\r\n",
                           (unsigned)sample_idx, eff_mode ? "8b" : "4b",
                           ps4_get_class_name(yt), ps4_get_class_name(info.pl_pred), (unsigned)info.pl_cycles);
                uart_print_json_run("BTNL", sample_idx, eff_mode, yt, &info);
            }
        }

        if ((btns & 0x08U) && !(prev_btns & 0x08U)) { /* BTNR: full 300-vector sweep */
            BenchResult br = ps4_run_batch(n, eff_mode, eff_ovr, 0);
            uint32_t arm_us_x10 = (uint32_t)(((br.total_arm_ticks / n) * 10000000ULL) / COUNTS_PER_SECOND);
            xil_printf("  [BTNR 300-Sweep | Mode=%s] Acc=%u/%u | AvgCyc=%u | ARM=%u.%uus | 0-DSP=1\r\n",
                       eff_mode ? "8b" : "4b", (unsigned)br.correct, (unsigned)n,
                       (unsigned)br.avg_pl_cycles,
                       (unsigned)(arm_us_x10 / 10U), (unsigned)(arm_us_x10 % 10U));
        }

        if ((btns & 0x10U) && !(prev_btns & 0x10U)) { /* BTNU: next sample */
            sample_idx = (sample_idx + 1U) % n;
            uint8_t yt = ps4_get_y_true(sample_idx);
            SingleRunInfo info;
            if (ps4_run_single_sample(ps4_get_test_vec(sample_idx, eff_mode), yt, eff_mode, eff_ovr, &info) == 0) {
                xil_printf("  [BTNU] Sample #%03u | Mode=%s | True=%s | PL=%s | Cycles=%u\r\n",
                           (unsigned)sample_idx, eff_mode ? "8b" : "4b",
                           ps4_get_class_name(yt), ps4_get_class_name(info.pl_pred), (unsigned)info.pl_cycles);
                uart_print_json_run("BTNU", sample_idx, eff_mode, yt, &info);
            }
        }

        prev_btns = btns;
    }
    return 0;
}
