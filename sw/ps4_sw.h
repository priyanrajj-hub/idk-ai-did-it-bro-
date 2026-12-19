/*
 * What is this file?
 * Shared header file for the Digilent ZedBoard bare-metal ARM Cortex-A9 firmware.
 * It defines exact memory-mapped register offsets for the custom Programmable Logic (PL)
 * accelerator (rtl/axi_demo_if.v @ 0x40000000), the Direct Memory Access (DMA) engine
 * (axi_dma_0 @ 0x40400000), General-Purpose Input/Output (GPIO @ 0x41200000), Universal
 * Asynchronous Receiver-Transmitter (UART @ 0xE0001000), and Cortex-A9 Global Timer,
 * along with shared data structures and function prototypes across all sw/*.c modules.
 */

#ifndef PS4_SW_H
#define PS4_SW_H

#include <stdint.h>
#include "xil_types.h"
#include "xparameters.h"
#include "xiltimer.h"

/* --------------------------------------------------------------------------
 * ARM Cortex-A9 Global Timer Frequency (always CPU_CLK / 2 = 333.333 MHz)
 * -------------------------------------------------------------------------- */
#ifndef COUNTS_PER_SECOND
#  ifdef XPAR_CPU_CORE_CLOCK_FREQ_HZ
#    define COUNTS_PER_SECOND (XPAR_CPU_CORE_CLOCK_FREQ_HZ / 2U)
#  else
#    define COUNTS_PER_SECOND (666666687U / 2U)
#  endif
#endif

/* --------------------------------------------------------------------------
 * Peripheral Base Addresses (resolved from Vitis xparameters.h or BD defaults)
 * -------------------------------------------------------------------------- */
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

/* Cortex-A9 Private Memory Region: Global Timer Registers (Vitis 2026.1) */
#define GTIMER_BASEADDR        0xF8F00200U
#define GTIMER_CNT_LO_ADDR     (GTIMER_BASEADDR + 0x00U)
#define GTIMER_CNT_HI_ADDR     (GTIMER_BASEADDR + 0x04U)
#define GTIMER_CTRL_ADDR       (GTIMER_BASEADDR + 0x08U)

/* --------------------------------------------------------------------------
 * PS4 Custom PL IP AXI4-Lite Register Offsets (rtl/axi_demo_if.v @ 0x40000000)
 * -------------------------------------------------------------------------- */
#define PS4_REG_CTRL           0x00U /* RW: control & expected label bits */
#define PS4_REG_STATUS         0x04U /* RO: busy, done, mode, 0-DSP48 flag, 0x5053 */
#define PS4_REG_PREDICTION     0x08U /* RO: predicted class, match flag, max logit */
#define PS4_REG_CYCLE_CNT      0x0CU /* RO: latest PL inference cycle count */
#define PS4_REG_TOTAL_CNT      0x10U /* RO: total completed PL inferences */
#define PS4_REG_CORRECT_CNT    0x14U /* RO: total correct PL inferences */
#define PS4_REG_CYC_4B_LAST    0x18U /* RO: last 4-bit (W4A4) cycle count (9,312) */
#define PS4_REG_CYC_8B_LAST    0x1CU /* RO: last 8-bit (W8A8) cycle count (18,544) */
#define PS4_REG_CONFIG_META    0x20U /* RO: shift configs + received RX byte count */

/* CTRL (0x00) bit masks */
#define PS4_CTRL_RERUN_PULSE      (1U << 0)
#define PS4_CTRL_SW_OVR_EN        (1U << 1)
#define PS4_CTRL_SW_OVR_MODE_8B   (1U << 2)
#define PS4_CTRL_CLR_STATS_PULSE  (1U << 3)
#define PS4_CTRL_EXP_LABEL_SHIFT  4U
#define PS4_CTRL_EXP_LABEL_MASK   (0x7U << 4)
#define PS4_CTRL_EXP_VALID        (1U << 7)

/* STATUS (0x04) bit helpers */
#define PS4_STATUS_BUSY_MASK      (1U << 0)
#define PS4_STATUS_DONE_MASK      (1U << 1)
#define PS4_STATUS_ACTIVE_MODE(v) (((v) >> 2) & 0x1U)
#define PS4_STATUS_SW0_LIVE(v)    (((v) >> 3) & 0x1U)
#define PS4_STATUS_DSP0_FLAG(v)   (((v) >> 4) & 0x1U)
#define PS4_STATUS_PRED_CLASS(v)  (((v) >> 5) & 0x7U)
#define PS4_STATUS_MATCH_FLAG(v)  (((v) >> 8) & 0x1U)
#define PS4_STATUS_MAGIC(v)       (((v) >> 16) & 0xFFFFU)
#define PS4_MAGIC_EXPECTED        0x5053U

/* CONFIG_META (0x20) bit helpers */
#define PS4_META_RX_BYTES(v)      ((v) & 0x3FFU)
#define PS4_META_SHIFT1_8B(v)     (((v) >> 10) & 0x1FU)
#define PS4_META_SHIFT2_8B(v)     (((v) >> 15) & 0x1FU)
#define PS4_META_SHIFT1_4B(v)     (((v) >> 20) & 0x1FU)
#define PS4_META_SHIFT2_4B(v)     (((v) >> 25) & 0x1FU)

/* --------------------------------------------------------------------------
 * AXI-DMA Direct Register Offsets (MM2S = Memory-Mapped to Stream @ 0x40400000)
 * -------------------------------------------------------------------------- */
#define DMA_MM2S_DMACR_OFFSET  0x00U /* MM2S DMA Control Register */
#define DMA_MM2S_DMASR_OFFSET  0x04U /* MM2S DMA Status Register */
#define DMA_MM2S_SA_OFFSET     0x18U /* MM2S Source Address (DDR3) */
#define DMA_MM2S_LENGTH_OFFSET 0x28U /* MM2S Transfer Length in bytes (writes start burst) */

#define DMA_CR_RUN_STOP        (1U << 0)
#define DMA_CR_RESET           (1U << 2)
#define DMA_SR_HALTED          (1U << 0)
#define DMA_SR_IDLE            (1U << 1)
#define DMA_SR_ERR_MASK        0x00000070U /* DMAIntErr | DMASlvErr | DMADecErr */
#define DMA_SR_IOC_IRQ         (1U << 12)

/* --------------------------------------------------------------------------
 * AXI GPIO Offsets (Dual-channel @ 0x41200000)
 * -------------------------------------------------------------------------- */
#define GPIO_DATA_OFFSET       0x00U /* Channel 1: BTNs[4:0]: C(0), D(1), L(2), R(3), U(4) */
#define GPIO2_DATA_OFFSET      0x08U /* Channel 2: SW[7:1] */

/* --------------------------------------------------------------------------
 * Neural Network Geometry & Transfer Constants (UCI HAR 561 -> 64 -> 6)
 * -------------------------------------------------------------------------- */
#define PS4_N_IN1              561U
#define PS4_N_OUT1             64U
#define PS4_N_IN2              64U
#define PS4_N_OUT2             6U
#define PS4_N_CLASSES          6U
#define PS4_NUM_DEMO_VECTORS   300U
#define DMA_FRAME_BYTES        564U  /* 141 x 32-bit beats = 561 feature bytes + 3 zero-pad bytes */

/* --------------------------------------------------------------------------
 * Shared Telemetry & Benchmark Data Structures
 * -------------------------------------------------------------------------- */
typedef struct {
    uint32_t ctrl;
    uint32_t status;
    uint32_t prediction;
    uint32_t cycle_cnt;
    uint32_t total_cnt;
    uint32_t correct_cnt;
    uint32_t cyc_4b_last;
    uint32_t cyc_8b_last;
    uint32_t config_meta;
    uint32_t btns;
    uint32_t sw_hi;
} PS4RegSnapshot;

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

typedef struct {
    uint32_t correct;
    uint32_t exact_matches;
    uint32_t arm_matches;
    uint32_t avg_pl_cycles;
    uint64_t total_pl_ticks;
    uint64_t total_arm_ticks;
} BenchResult;

/* --------------------------------------------------------------------------
 * Module 1: sw/regs.c — AXI4-Lite Register & GPIO Helpers
 * -------------------------------------------------------------------------- */
uint32_t ps4_read(uint32_t offset);
void     ps4_write(uint32_t offset, uint32_t value);

uint32_t ps4_read_ctrl(void);
void     ps4_write_ctrl(uint32_t value);
uint32_t ps4_read_status(void);
uint32_t ps4_read_prediction(void);
uint32_t ps4_read_cycle_cnt(void);
uint32_t ps4_read_total_cnt(void);
uint32_t ps4_read_correct_cnt(void);
uint32_t ps4_read_cyc_4b_last(void);
uint32_t ps4_read_cyc_8b_last(void);
uint32_t ps4_read_config_meta(void);

uint32_t ps4_build_ctrl(int use_sw_override, int mode_8b, int clear_stats,
                        uint8_t expected_label, int expected_valid, int rerun_pulse);
void     ps4_clear_stats(int use_sw_override, int mode_8b);
void     ps4_set_mode_override(int enable, int mode_8b);
uint32_t ps4_read_gpio_btns(void);
uint32_t ps4_read_gpio_sw_hi(void);
void     ps4_read_all_regs(PS4RegSnapshot *snap);

/* --------------------------------------------------------------------------
 * Module 2: sw/dma.c — AXI-DMA MM2S Engine & D-Cache Management
 * -------------------------------------------------------------------------- */
int dma_mm2s_init(void);
int dma_send_vector(const int8_t *vec561);

/* --------------------------------------------------------------------------
 * Module 3: sw/arm_baseline.c — ARM Integer MLP Baseline + Cortex-A9 Timer
 * -------------------------------------------------------------------------- */
void        global_timer_ensure_started(void);
uint8_t     arm_baseline_infer(const int8_t *x_vec, int mode_8b, int8_t *logits_out);
uint8_t     arm_baseline_timed(const int8_t *x_vec, int mode_8b, int8_t *logits_out, uint64_t *ticks_out);

const int8_t *ps4_get_test_vec(uint32_t idx, int mode_8b);
uint8_t       ps4_get_y_true(uint32_t idx);
uint8_t       ps4_get_gold_pred(uint32_t idx, int mode_8b);
const char   *ps4_get_class_name(uint32_t cls);

/* --------------------------------------------------------------------------
 * Module 4: sw/main.c — Orchestration Helpers Shared with UART Handler
 * -------------------------------------------------------------------------- */
int         ps4_run_single_sample(const int8_t *vec, uint8_t y_true, int mode_8b,
                                  int use_sw_override, SingleRunInfo *out);
BenchResult ps4_run_batch(uint32_t n_vecs, int mode_8b, int use_sw_override, int verbose_rows);

/* --------------------------------------------------------------------------
 * Module 5: sw/uart_json.c — 115200 8N1 Line-Delimited @JSON Protocol
 * -------------------------------------------------------------------------- */
void uart_json_init(void);
void uart_poll_and_dispatch(void);
void uart_handle_command(char *line);
void uart_print_json_run(const char *cmd, uint32_t idx, int mode_8b,
                         uint8_t y_true, const SingleRunInfo *in);
void uart_print_json_status(void);
void uart_print_json_regs(void);
int  uart_get_sw_mode_override(void);
void uart_clear_sw_mode_override(void);

#endif /* PS4_SW_H */
