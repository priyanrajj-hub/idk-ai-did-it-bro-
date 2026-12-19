/*
 * What is this file?
 * AXI-DMA (Advanced eXtensible Interface Direct Memory Access) driver for the
 * MM2S (Memory-Mapped to Stream) channel at 0x40400000.
 * It resets the DMA engine, copies one 561-byte UCI HAR (University of California
 * Irvine Human Activity Recognition) feature vector into a cache-aligned 564-byte
 * DDR3 (Double Data Rate 3) frame, flushes the ARM Data Cache (D-cache), and
 * launches/polls the 141-beat 32-bit AXI4-Stream burst into Programmable Logic (PL).
 */

#include "xil_io.h"
#include "xil_cache.h"
#include "ps4_sw.h"

#define DMA_POLL_GUARD      20000000U
/* Padded to multiple of 64 bytes so D-cache flush never touches adjacent BSS data */
#define DMA_BUF_ALLOC_BYTES 576U

static uint8_t dma_tx_buf[DMA_BUF_ALLOC_BYTES] __attribute__((aligned(64)));

int dma_mm2s_init(void) {
    uint32_t guard = DMA_POLL_GUARD;
    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_DMACR_OFFSET, DMA_CR_RESET);
    while ((Xil_In32(AXIDMA_BASEADDR + DMA_MM2S_DMACR_OFFSET) & DMA_CR_RESET) != 0U) {
        if (--guard == 0U) {
            return -1;
        }
    }
    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_DMACR_OFFSET, DMA_CR_RUN_STOP);
    return 0;
}

int dma_send_vector(const int8_t *vec561) {
    if (vec561 == NULL) {
        return -1;
    }

    for (uint32_t i = 0U; i < PS4_N_IN1; ++i) {
        dma_tx_buf[i] = (uint8_t)vec561[i];
    }
    /* Pad final 32-bit AXI4-Stream beat (bytes 561..563) to reach 564 bytes (141 beats) */
    dma_tx_buf[561] = 0U;
    dma_tx_buf[562] = 0U;
    dma_tx_buf[563] = 0U;

    /* Recover cleanly if a previous DMA transaction left the engine halted or errored */
    uint32_t sr_pre = Xil_In32(AXIDMA_BASEADDR + DMA_MM2S_DMASR_OFFSET);
    if ((sr_pre & (DMA_SR_HALTED | DMA_SR_ERR_MASK)) != 0U) {
        if (dma_mm2s_init() != 0) {
            return -1;
        }
    }
    /* Clear any sticky Interrupt-on-Complete (IOC) flag before launching burst */
    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_DMASR_OFFSET, DMA_SR_IOC_IRQ);

    /* Push CPU Data Cache lines out to DDR3 before DMA reads over S_AXI_HP0 */
    Xil_DCacheFlushRange((UINTPTR)dma_tx_buf, DMA_FRAME_BYTES);

    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_SA_OFFSET, (uint32_t)(UINTPTR)dma_tx_buf);
    /* Writing LENGTH triggers the 564-byte MM2S burst immediately */
    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_LENGTH_OFFSET, DMA_FRAME_BYTES);

    uint32_t guard = DMA_POLL_GUARD;
    while (1) {
        uint32_t sr = Xil_In32(AXIDMA_BASEADDR + DMA_MM2S_DMASR_OFFSET);
        if ((sr & DMA_SR_ERR_MASK) != 0U) {
            (void)dma_mm2s_init();
            return -2;
        }
        if ((sr & DMA_SR_IDLE) != 0U) {
            break;
        }
        if (--guard == 0U) {
            return -1;
        }
    }

    /* Acknowledge Interrupt-on-Complete (IOC) bit */
    Xil_Out32(AXIDMA_BASEADDR + DMA_MM2S_DMASR_OFFSET, DMA_SR_IOC_IRQ);
    return 0;
}
