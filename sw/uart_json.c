/*
 * What is this file?
 * Universal Asynchronous Receiver-Transmitter (UART) line-delimited @JSON
 * (JavaScript Object Notation) command server running on ZedBoard J14 at
 * 115200 8N1 (115200 baud, 8 data bits, no parity, 1 stop bit).
 * It parses both canonical commands (PING, STATUS, REGS, RUN, BOTH, MODE,
 * BURST, SWEEP, VEC) and human-friendly aliases (infer idx, infer features,
 * set mode, burst N, sweep, status, regs) and prints machine-readable @JSON
 * lines for the Web Studio, WebSerial, and Hardware-in-the-Loop (HIL) tools.
 */

#include <stdlib.h>
#include <string.h>
#include "xil_printf.h"
#include "xuartps_hw.h"
#include "ps4_sw.h"

#define CMD_BUF_SIZE 8192U

static char     uart_cmd_buf[CMD_BUF_SIZE];
static uint32_t uart_cmd_len = 0U;
static int8_t   uart_custom_vec[PS4_N_IN1];
static int32_t  uart_tmp_vals[PS4_N_IN1 + 4U];

/* -1 = follow physical slide switch SW0; 0 = software force 4-bit; 1 = software force 8-bit */
static int      sw_mode_override = -1;

static char ascii_lower(char c) {
    if (c >= 'A' && c <= 'Z') {
        return (char)(c + ('a' - 'A'));
    }
    return c;
}

static int str_eq_nocase(const char *a, const char *b) {
    while (*a != '\0' && *b != '\0') {
        if (ascii_lower(*a) != ascii_lower(*b)) {
            return 0;
        }
        a++;
        b++;
    }
    return (*a == '\0' && *b == '\0');
}

static int str_starts_nocase(const char *s, const char *prefix, const char **rest_out) {
    while (*prefix != '\0') {
        if (ascii_lower(*s) != ascii_lower(*prefix)) {
            return 0;
        }
        s++;
        prefix++;
    }
    if (*s != '\0' && *s != ' ' && *s != '\t') {
        return 0;
    }
    while (*s == ' ' || *s == '\t') {
        s++;
    }
    if (rest_out != NULL) {
        *rest_out = s;
    }
    return 1;
}

static const char *skip_ws(const char *s) {
    while (*s == ' ' || *s == '\t') {
        s++;
    }
    return s;
}

static int parse_mode_token(const char *tok, int *mode_out) {
    if (tok == NULL || *tok == '\0') {
        return 0;
    }
    if (str_eq_nocase(tok, "0") || str_eq_nocase(tok, "4b") || str_eq_nocase(tok, "4")) {
        *mode_out = 0;
        return 1;
    }
    if (str_eq_nocase(tok, "1") || str_eq_nocase(tok, "8b") || str_eq_nocase(tok, "8")) {
        *mode_out = 1;
        return 1;
    }
    if (str_eq_nocase(tok, "-1") || str_eq_nocase(tok, "auto") || str_eq_nocase(tok, "sw0")) {
        *mode_out = -1;
        return 1;
    }
    return 0;
}

static void resolve_mode(int mode_req, int *mode_8b_out, int *use_ovr_out) {
    int sw0_now = (int)PS4_STATUS_SW0_LIVE(ps4_read_status());
    if (mode_req == 0 || mode_req == 1) {
        *mode_8b_out = mode_req;
        *use_ovr_out = 1;
    } else if (sw_mode_override == 0 || sw_mode_override == 1) {
        *mode_8b_out = sw_mode_override;
        *use_ovr_out = 1;
    } else {
        *mode_8b_out = sw0_now;
        *use_ovr_out = 0;
    }
}

static void restore_ctrl_override(void) {
    if (sw_mode_override == 0 || sw_mode_override == 1) {
        ps4_set_mode_override(1, sw_mode_override);
    } else {
        ps4_set_mode_override(0, 0);
    }
}

void uart_json_init(void) {
    uart_cmd_len = 0U;
    sw_mode_override = -1;
}

int uart_get_sw_mode_override(void) {
    return sw_mode_override;
}

void uart_clear_sw_mode_override(void) {
    sw_mode_override = -1;
}

void uart_print_json_run(
    const char *cmd,
    uint32_t idx,
    int mode_8b,
    uint8_t y_true,
    const SingleRunInfo *in
) {
    xil_printf(
        "@JSON {\"cmd\":\"%s\",\"idx\":%u,\"mode\":%d,\"y_true\":%u,\"pl_pred\":%u,\"arm_pred\":%u,"
        "\"max_logit\":%d,\"logits\":[%d,%d,%d,%d,%d,%d],"
        "\"pl_cycles\":%u,\"pl_us_x10\":%u,\"dma_pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u,"
        "\"leds\":%u,\"dsp0\":%u,\"magic\":\"0x%04X\"}\r\n",
        cmd, (unsigned)idx, mode_8b, (unsigned)y_true, (unsigned)in->pl_pred, (unsigned)in->arm_pred,
        (int)in->max_logit,
        (int)in->arm_logits[0], (int)in->arm_logits[1], (int)in->arm_logits[2],
        (int)in->arm_logits[3], (int)in->arm_logits[4], (int)in->arm_logits[5],
        (unsigned)in->pl_cycles, (unsigned)in->pl_us_x10, (unsigned)in->dma_pl_us_x10,
        (unsigned)in->arm_us_x10, (unsigned)in->spd_x10,
        (unsigned)in->leds, (unsigned)PS4_STATUS_DSP0_FLAG(in->status_reg),
        (unsigned)PS4_STATUS_MAGIC(in->status_reg));
}

void uart_print_json_status(void) {
    PS4RegSnapshot s;
    ps4_read_all_regs(&s);
    xil_printf(
        "@JSON {\"cmd\":\"STATUS\",\"magic\":\"0x%04X\",\"dsp0\":%u,\"sw0\":%u,\"active_mode\":%u,"
        "\"override\":%d,\"sw_hi\":%u,\"btns\":%u,\"pred\":%u,\"total\":%u,\"correct\":%u,"
        "\"cyc4\":%u,\"cyc8\":%u}\r\n",
        (unsigned)PS4_STATUS_MAGIC(s.status),
        (unsigned)PS4_STATUS_DSP0_FLAG(s.status),
        (unsigned)PS4_STATUS_SW0_LIVE(s.status),
        (unsigned)PS4_STATUS_ACTIVE_MODE(s.status),
        sw_mode_override,
        (unsigned)s.sw_hi,
        (unsigned)s.btns,
        (unsigned)PS4_STATUS_PRED_CLASS(s.status),
        (unsigned)s.total_cnt,
        (unsigned)s.correct_cnt,
        (unsigned)s.cyc_4b_last,
        (unsigned)s.cyc_8b_last);
}

void uart_print_json_regs(void) {
    PS4RegSnapshot s;
    ps4_read_all_regs(&s);
    int8_t max_logit = (int8_t)((s.prediction >> 8) & 0xFFU);
    xil_printf(
        "@JSON {\"cmd\":\"REGS\",\"base\":\"0x%08X\",\"dma_base\":\"0x%08X\","
        "\"ctrl\":\"0x%08X\",\"status\":\"0x%08X\",\"prediction\":\"0x%08X\","
        "\"cycle_cnt\":%u,\"total_cnt\":%u,\"correct_cnt\":%u,"
        "\"cyc_4b_last\":%u,\"cyc_8b_last\":%u,\"config_meta\":\"0x%08X\","
        "\"magic\":\"0x%04X\",\"dsp0\":%u,\"sw0\":%u,\"active_mode\":%u,"
        "\"pred\":%u,\"max_logit\":%d,\"rx_bytes\":%u,"
        "\"shift1_8b\":%u,\"shift2_8b\":%u,\"shift1_4b\":%u,\"shift2_4b\":%u}\r\n",
        (unsigned)PS4_CORE_BASEADDR,
        (unsigned)AXIDMA_BASEADDR,
        (unsigned)s.ctrl,
        (unsigned)s.status,
        (unsigned)s.prediction,
        (unsigned)s.cycle_cnt,
        (unsigned)s.total_cnt,
        (unsigned)s.correct_cnt,
        (unsigned)s.cyc_4b_last,
        (unsigned)s.cyc_8b_last,
        (unsigned)s.config_meta,
        (unsigned)PS4_STATUS_MAGIC(s.status),
        (unsigned)PS4_STATUS_DSP0_FLAG(s.status),
        (unsigned)PS4_STATUS_SW0_LIVE(s.status),
        (unsigned)PS4_STATUS_ACTIVE_MODE(s.status),
        (unsigned)PS4_STATUS_PRED_CLASS(s.status),
        (int)max_logit,
        (unsigned)PS4_META_RX_BYTES(s.config_meta),
        (unsigned)PS4_META_SHIFT1_8B(s.config_meta),
        (unsigned)PS4_META_SHIFT2_8B(s.config_meta),
        (unsigned)PS4_META_SHIFT1_4B(s.config_meta),
        (unsigned)PS4_META_SHIFT2_4B(s.config_meta));
}

static void handle_run_args(const char *args) {
    char *endp = NULL;
    args = skip_ws(args);
    int idx = (*args != '\0') ? (int)strtol(args, &endp, 10) : 0;
    int mode_req = -1;
    if (endp != NULL) {
        const char *m_str = skip_ws(endp);
        if (*m_str != '\0') {
            if (!parse_mode_token(m_str, &mode_req)) {
                mode_req = (int)strtol(m_str, NULL, 10);
            }
        }
    }
    if (idx < 0) {
        idx = 0;
    }
    if (idx >= (int)PS4_NUM_DEMO_VECTORS) {
        idx = (int)PS4_NUM_DEMO_VECTORS - 1;
    }

    int m8 = 1;
    int use_ovr = 0;
    resolve_mode(mode_req, &m8, &use_ovr);

    const int8_t *vec = ps4_get_test_vec((uint32_t)idx, m8);
    uint8_t yt = ps4_get_y_true((uint32_t)idx);
    SingleRunInfo info;
    if (ps4_run_single_sample(vec, yt, m8, use_ovr, &info) == 0) {
        uart_print_json_run("RUN", (uint32_t)idx, m8, yt, &info);
    } else {
        xil_printf("@JSON {\"cmd\":\"ERR\",\"msg\":\"DMA/PL timeout on RUN\"}\r\n");
    }
    restore_ctrl_override();
}

static void handle_both_args(const char *args) {
    args = skip_ws(args);
    int idx = (*args != '\0') ? (int)strtol(args, NULL, 10) : 0;
    if (idx < 0) {
        idx = 0;
    }
    if (idx >= (int)PS4_NUM_DEMO_VECTORS) {
        idx = (int)PS4_NUM_DEMO_VECTORS - 1;
    }

    uint8_t yt = ps4_get_y_true((uint32_t)idx);
    SingleRunInfo r8, r4;
    if (ps4_run_single_sample(ps4_get_test_vec((uint32_t)idx, 1), yt, 1, 1, &r8) == 0 &&
        ps4_run_single_sample(ps4_get_test_vec((uint32_t)idx, 0), yt, 0, 1, &r4) == 0) {
        xil_printf(
            "@JSON {\"cmd\":\"BOTH\",\"idx\":%d,\"y_true\":%u,"
            "\"m8\":{\"pred\":%u,\"arm_pred\":%u,\"cyc\":%u,\"pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u},"
            "\"m4\":{\"pred\":%u,\"arm_pred\":%u,\"cyc\":%u,\"pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u},"
            "\"dsp0\":%u}\r\n",
            idx, (unsigned)yt,
            (unsigned)r8.pl_pred, (unsigned)r8.arm_pred, (unsigned)r8.pl_cycles,
            (unsigned)r8.pl_us_x10, (unsigned)r8.arm_us_x10, (unsigned)r8.spd_x10,
            (unsigned)r4.pl_pred, (unsigned)r4.arm_pred, (unsigned)r4.pl_cycles,
            (unsigned)r4.pl_us_x10, (unsigned)r4.arm_us_x10, (unsigned)r4.spd_x10,
            (unsigned)PS4_STATUS_DSP0_FLAG(r8.status_reg));
    } else {
        xil_printf("@JSON {\"cmd\":\"ERR\",\"msg\":\"DMA/PL timeout on BOTH\"}\r\n");
    }
    restore_ctrl_override();
}

static void handle_mode_args(const char *args) {
    args = skip_ws(args);
    int req = -1;
    if (!parse_mode_token(args, &req)) {
        xil_printf("@JSON {\"cmd\":\"MODE\",\"error\":\"expected 0, 1, 4b, 8b, or auto\"}\r\n");
        return;
    }
    sw_mode_override = req;
    restore_ctrl_override();

    uint32_t st = ps4_read_status();
    int sw0_now = (int)PS4_STATUS_SW0_LIVE(st);
    int eff_mode = (sw_mode_override >= 0) ? sw_mode_override : sw0_now;
    xil_printf(
        "@JSON {\"cmd\":\"MODE\",\"mode\":%d,\"override\":%s,\"sw0\":%d,"
        "\"hw_active_mode\":%u,\"dsp0\":%u}\r\n",
        eff_mode,
        (sw_mode_override >= 0) ? "true" : "false",
        sw0_now,
        (unsigned)PS4_STATUS_ACTIVE_MODE(st),
        (unsigned)PS4_STATUS_DSP0_FLAG(st));
}

static void print_batch_json(const char *cmd, int n, int m8, const BenchResult *br) {
    uint32_t denom = (n > 0) ? (uint32_t)n : 1U;
    uint32_t pl_us_x10  = (br->avg_pl_cycles * 10U) / 100U;
    uint32_t arm_us_x10 = (uint32_t)(((br->total_arm_ticks / denom) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t dma_us_x10 = (uint32_t)(((br->total_pl_ticks  / denom) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t spd_x10    = (pl_us_x10 > 0U) ? ((arm_us_x10 * 10U) / pl_us_x10) : 0U;
    xil_printf(
        "@JSON {\"cmd\":\"%s\",\"n\":%d,\"mode\":%d,\"correct\":%u,\"exact\":%u,\"arm_exact\":%u,"
        "\"avg_cyc\":%u,\"pl_us_x10\":%u,\"dma_pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u,\"dsp0\":1}\r\n",
        cmd, n, m8, (unsigned)br->correct, (unsigned)br->exact_matches, (unsigned)br->arm_matches,
        (unsigned)br->avg_pl_cycles, (unsigned)pl_us_x10, (unsigned)dma_us_x10,
        (unsigned)arm_us_x10, (unsigned)spd_x10);
}

static void handle_burst_args(const char *args) {
    char *endp = NULL;
    args = skip_ws(args);
    int n = (*args != '\0') ? (int)strtol(args, &endp, 10) : 50;
    int mode_req = -1;
    if (endp != NULL) {
        const char *m_str = skip_ws(endp);
        if (*m_str != '\0') {
            if (!parse_mode_token(m_str, &mode_req)) {
                mode_req = (int)strtol(m_str, NULL, 10);
            }
        }
    }
    if (n <= 0 || n > (int)PS4_NUM_DEMO_VECTORS) {
        n = 50;
    }

    int m8 = 1;
    int use_ovr = 0;
    resolve_mode(mode_req, &m8, &use_ovr);

    BenchResult br = ps4_run_batch((uint32_t)n, m8, use_ovr, 0);
    print_batch_json("BURST", n, m8, &br);
    restore_ctrl_override();
}

static void handle_sweep_args(const char *args) {
    args = skip_ws(args);
    const uint32_t n = PS4_NUM_DEMO_VECTORS;
    if (*args != '\0') {
        int mode_req = -1;
        if (!parse_mode_token(args, &mode_req)) {
            mode_req = (int)strtol(args, NULL, 10);
        }
        int m8 = 1;
        int use_ovr = 0;
        resolve_mode(mode_req, &m8, &use_ovr);
        BenchResult br = ps4_run_batch(n, m8, use_ovr, 0);
        print_batch_json("SWEEP", (int)n, m8, &br);
        restore_ctrl_override();
        return;
    }

    /* Full dual-mode 300-vector sweep (8-bit high-accuracy + 4-bit fast mode) */
    BenchResult r8 = ps4_run_batch(n, 1, 1, 0);
    BenchResult r4 = ps4_run_batch(n, 0, 1, 0);

    uint32_t pl8_us_x10  = (r8.avg_pl_cycles * 10U) / 100U;
    uint32_t pl4_us_x10  = (r4.avg_pl_cycles * 10U) / 100U;
    uint32_t arm8_us_x10 = (uint32_t)(((r8.total_arm_ticks / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t arm4_us_x10 = (uint32_t)(((r4.total_arm_ticks / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t dma8_us_x10 = (uint32_t)(((r8.total_pl_ticks  / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t dma4_us_x10 = (uint32_t)(((r4.total_pl_ticks  / n) * 10000000ULL) / COUNTS_PER_SECOND);
    uint32_t spd8_x10    = (pl8_us_x10 > 0U) ? ((arm8_us_x10 * 10U) / pl8_us_x10) : 0U;
    uint32_t spd4_x10    = (pl4_us_x10 > 0U) ? ((arm4_us_x10 * 10U) / pl4_us_x10) : 0U;
    uint32_t ratio_x100  = (r4.avg_pl_cycles > 0U) ? ((r8.avg_pl_cycles * 100U) / r4.avg_pl_cycles) : 0U;

    xil_printf(
        "@JSON {\"cmd\":\"SWEEP\",\"n\":%u,"
        "\"m8\":{\"correct\":%u,\"exact\":%u,\"arm_exact\":%u,\"avg_cyc\":%u,"
        "\"pl_us_x10\":%u,\"dma_pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u},"
        "\"m4\":{\"correct\":%u,\"exact\":%u,\"arm_exact\":%u,\"avg_cyc\":%u,"
        "\"pl_us_x10\":%u,\"dma_pl_us_x10\":%u,\"arm_us_x10\":%u,\"spd_x10\":%u},"
        "\"ratio_x100\":%u,\"dsp0\":1}\r\n",
        (unsigned)n,
        (unsigned)r8.correct, (unsigned)r8.exact_matches, (unsigned)r8.arm_matches, (unsigned)r8.avg_pl_cycles,
        (unsigned)pl8_us_x10, (unsigned)dma8_us_x10, (unsigned)arm8_us_x10, (unsigned)spd8_x10,
        (unsigned)r4.correct, (unsigned)r4.exact_matches, (unsigned)r4.arm_matches, (unsigned)r4.avg_pl_cycles,
        (unsigned)pl4_us_x10, (unsigned)dma4_us_x10, (unsigned)arm4_us_x10, (unsigned)spd4_x10,
        (unsigned)ratio_x100);
    restore_ctrl_override();
}

static void handle_vec_numbers(const char *p, int allow_implicit_header) {
    uint32_t count = 0U;
    while (*p != '\0' && count < (PS4_N_IN1 + 4U)) {
        while (*p == ' ' || *p == ',' || *p == '\t') {
            p++;
        }
        if (*p == '\0') {
            break;
        }
        char *nextp = NULL;
        long v = strtol(p, &nextp, 10);
        if (nextp == p) {
            break;
        }
        uart_tmp_vals[count++] = (int32_t)v;
        p = nextp;
    }

    int m8 = 1;
    int use_ovr = 1;
    uint8_t yt = 0U;
    uint32_t feat_offset = 0U;

    if (count == PS4_N_IN1 + 2U) {
        m8 = (uart_tmp_vals[0] != 0) ? 1 : 0;
        long lbl = uart_tmp_vals[1];
        yt = (lbl >= 0 && lbl <= 5) ? (uint8_t)lbl : 0U;
        feat_offset = 2U;
    } else if (allow_implicit_header && count == PS4_N_IN1 + 1U) {
        m8 = (uart_tmp_vals[0] != 0) ? 1 : 0;
        yt = 0U;
        feat_offset = 1U;
    } else if (allow_implicit_header && count == PS4_N_IN1) {
        resolve_mode(-1, &m8, &use_ovr);
        yt = 0U;
        feat_offset = 0U;
    } else {
        xil_printf(
            "@JSON {\"cmd\":\"VEC\",\"error\":\"expected 561 features (or mode, lbl, 561 features)\",\"got\":%u}\r\n",
            (unsigned)count);
        return;
    }

    for (uint32_t i = 0U; i < PS4_N_IN1; ++i) {
        int32_t v = uart_tmp_vals[feat_offset + i];
        if (m8) {
            if (v < -128) v = -128;
            if (v > 127)  v = 127;
        } else {
            if (v < -8) v = -8;
            if (v > 7)  v = 7;
        }
        uart_custom_vec[i] = (int8_t)v;
    }

    SingleRunInfo info;
    if (ps4_run_single_sample(uart_custom_vec, yt, m8, use_ovr, &info) == 0) {
        uart_print_json_run("VEC", 9999U, m8, yt, &info);
    } else {
        xil_printf("@JSON {\"cmd\":\"ERR\",\"msg\":\"DMA/PL timeout on VEC\"}\r\n");
    }
    restore_ctrl_override();
}

void uart_handle_command(char *line) {
    while (*line == ' ' || *line == '\t') {
        line++;
    }
    size_t len = strlen(line);
    while (len > 0U && (line[len - 1U] == ' ' || line[len - 1U] == '\t')) {
        line[--len] = '\0';
    }
    if (*line == '\0') {
        return;
    }

    const char *rest = NULL;

    if (str_eq_nocase(line, "PING")) {
        uint32_t st = ps4_read_status();
        xil_printf(
            "@JSON {\"cmd\":\"PING\",\"ok\":true,\"magic\":\"0x%04X\",\"dsp0\":%u,\"sw0\":%u,\"active_mode\":%u}\r\n",
            (unsigned)PS4_STATUS_MAGIC(st),
            (unsigned)PS4_STATUS_DSP0_FLAG(st),
            (unsigned)PS4_STATUS_SW0_LIVE(st),
            (unsigned)PS4_STATUS_ACTIVE_MODE(st));
    } else if (str_eq_nocase(line, "STATUS")) {
        uart_print_json_status();
    } else if (str_eq_nocase(line, "REGS")) {
        uart_print_json_regs();
    } else if (str_eq_nocase(line, "HELP") || strcmp(line, "?") == 0) {
        xil_printf(
            "UART Commands (115200 8N1): PING | STATUS | REGS | RUN <idx> [mode] | BOTH <idx> | "
            "MODE <0|1|auto> | BURST <n> [mode] | SWEEP [mode] | VEC <mode> <lbl> <561_csv>\r\n"
            "Aliases: infer idx <idx> [mode] | infer features [<mode> <lbl>] <561_csv> | "
            "set mode <0|1|4b|8b|auto> | burst <N> | sweep | status | regs\r\n");
    } else if (str_starts_nocase(line, "RUN", &rest)) {
        handle_run_args(rest);
    } else if (str_starts_nocase(line, "BOTH", &rest)) {
        handle_both_args(rest);
    } else if (str_starts_nocase(line, "MODE", &rest)) {
        handle_mode_args(rest);
    } else if (str_starts_nocase(line, "set mode", &rest) || str_starts_nocase(line, "set_mode", &rest)) {
        handle_mode_args(rest);
    } else if (str_starts_nocase(line, "BURST", &rest)) {
        handle_burst_args(rest);
    } else if (str_starts_nocase(line, "SWEEP", &rest)) {
        handle_sweep_args(rest);
    } else if (str_starts_nocase(line, "VEC", &rest)) {
        handle_vec_numbers(rest, 0);
    } else if (str_starts_nocase(line, "infer", &rest)) {
        const char *sub = NULL;
        if (str_starts_nocase(rest, "idx", &sub)) {
            handle_run_args(sub);
        } else if (str_starts_nocase(rest, "features", &sub)) {
            handle_vec_numbers(sub, 1);
        } else {
            handle_run_args(rest);
        }
    } else {
        xil_printf("@JSON {\"cmd\":\"ERR\",\"msg\":\"unknown command\"}\r\n");
    }
}

void uart_poll_and_dispatch(void) {
    while (XUartPs_IsReceiveData(UART_BASEADDR)) {
        char ch = (char)XUartPs_RecvByte(UART_BASEADDR);
        if (ch == '\r' || ch == '\n') {
            if (uart_cmd_len > 0U) {
                uart_cmd_buf[uart_cmd_len] = '\0';
                uart_handle_command(uart_cmd_buf);
                uart_cmd_len = 0U;
            }
        } else if (ch == '\b' || (unsigned char)ch == 0x7FU) {
            if (uart_cmd_len > 0U) {
                uart_cmd_len--;
            }
        } else if (uart_cmd_len + 1U < CMD_BUF_SIZE) {
            uart_cmd_buf[uart_cmd_len++] = ch;
        }
    }
}
