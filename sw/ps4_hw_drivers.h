/*
 * Shared Bare-Metal Zynq-7000 PS <-> PL Hardware Drivers (`sw/ps4_hw_drivers.h`)
 * For Vitis Unified IDE 2026.1 (`standalone_ps7_cortexa9_0`, `-O2`).
 *
 * Centralizes AXI4-Lite MMIO, Cortex-A9 Global Timer (PERIPHCLK = CPU/2 = 333.33 MHz),
 * AXI-DMA MM2S (564-byte = 141 x 32-bit beat streaming), and AXI-GPIO pin reads.
 */
#ifndef PS4_HW_DRIVERS_H
#define PS4_HW_DRIVERS_H

#include <stdint.h>
#include "xil_io.h"
#include "xil_cache.h"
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

#ifndef AXI_GPIO_BASEADDR
#  if defined(XPAR_XGPIO_0_BASEADDR)
#    define AXI_GPIO_BASEADDR XPAR_XGPIO_0_BASEADDR
#  elif defined(XPAR_AXI_GPIO_0_BASEADDR)
#    define AXI_GPIO_BASEADDR XPAR_AXI_GPIO_0_BASEADDR
#  else
#    define AXI_GPIO_BASEADDR 0x41200000U
#  endif
#endif

#ifndef UART_BASEADDR
#  if defined(STDOUT_BASEADDRESS)
#    define UART_BASEADDR STDOUT_BASEADDRESS
#  elif defined(XPAR_XUARTPS_0_BASEADDR)
#    define UART_BASEADDR XPAR_XUARTPS_0_BASEADDR
#  else
#    define UART_BASEADDR 0xE0001000U
#  endif
#endif

#define GTIMER_CTRL_ADDR    0xF8F00208U

#define PS4_REG_CTRL        0x00U
#define PS4_REG_STATUS      0x04U
#define PS4_REG_PREDICTION  0x08U
#define PS4_REG_CYCLE_CNT   0x0CU
#define PS4_REG_TOTAL_CNT   0x10U
#define PS4_REG_CORRECT_CNT 0x14U
#define PS4_REG_CYC_4B_LAST 0x18U
#define PS4_REG_CYC_8B_LAST 0x1CU
#define PS4_REG_CONFIG_META 0x20U

#define DMACR_OFFSET        0x00U
#define DMASR_OFFSET        0x04U
#define SA_OFFSET           0x18U
#define LENGTH_OFFSET       0x28U

#define GPIO_BTN_OFFSET     0x00U
#define GPIO_SW_OFFSET      0x08U

#define DMA_FRAME_BYTES     564U /* 141 x 32-bit beats = 561 features + 3 pad bytes */

static inline void ps4_gtimer_start(void) {
    usleep(1);
    Xil_Out32(GTIMER_CTRL_ADDR, 0x00000001U);
}

static inline uint32_t ps4_read(uint32_t off) {
    return Xil_In32(PS4_CORE_BASEADDR + off);
}

static inline void ps4_write(uint32_t off, uint32_t val) {
    Xil_Out32(PS4_CORE_BASEADDR + off, val);
}

static inline void ps4_dma_init(void) {
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000004U);
    while (Xil_In32(AXIDMA_BASEADDR + DMACR_OFFSET) & 0x00000004U) { }
    Xil_Out32(AXIDMA_BASEADDR + DMACR_OFFSET, 0x00000001U);
}

static inline int ps4_dma_send_vector(uint8_t *dma_buf_64B_aligned, const int8_t *vec561) {
    for (uint32_t i = 0U; i < PS4_N_IN1; ++i) {
        dma_buf_64B_aligned[i] = (uint8_t)vec561[i];
    }
    dma_buf_64B_aligned[561] = 0U;
    dma_buf_64B_aligned[562] = 0U;
    dma_buf_64B_aligned[563] = 0U;

    Xil_DCacheFlushRange((UINTPTR)dma_buf_64B_aligned, DMA_FRAME_BYTES);
    Xil_Out32(AXIDMA_BASEADDR + SA_OFFSET, (uint32_t)(UINTPTR)dma_buf_64B_aligned);
    Xil_Out32(AXIDMA_BASEADDR + LENGTH_OFFSET, DMA_FRAME_BYTES);

    uint32_t guard = 20000000U;
    while (1) {
        uint32_t sr = Xil_In32(AXIDMA_BASEADDR + DMASR_OFFSET);
        if (sr & 0x00000770U) { ps4_dma_init(); return -3; }
        if (sr & 0x00001000U) break;
        if (--guard == 0U)    { ps4_dma_init(); return -1; }
    }
    Xil_Out32(AXIDMA_BASEADDR + DMASR_OFFSET, 0x00001000U);
    return 0;
}

static inline int ps4_wait_done(uint32_t ctrl_base) {
    uint32_t guard = 20000000U;
    while ((ps4_read(PS4_REG_STATUS) & 0x02U) == 0U) {
        if (--guard == 0U) {
            ps4_dma_init();
            ps4_write(PS4_REG_CTRL, ctrl_base | 0x08U);
            return -2;
        }
    }
    return 0;
}

#endif /* PS4_HW_DRIVERS_H */
