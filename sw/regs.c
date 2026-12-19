/*
 * What is this file?
 * AXI4-Lite (Advanced eXtensible Interface 4 Lite) register read/write and
 * GPIO (General-Purpose Input/Output) helper module for the custom PL
 * (Programmable Logic) neural accelerator (rtl/axi_demo_if.v @ 0x40000000).
 * Every control, telemetry, cycle-counter, and switch/button access flows
 * through these simple functions.
 */

#include "xil_io.h"
#include "ps4_sw.h"

uint32_t ps4_read(uint32_t offset) {
    return Xil_In32(PS4_CORE_BASEADDR + offset);
}

void ps4_write(uint32_t offset, uint32_t value) {
    Xil_Out32(PS4_CORE_BASEADDR + offset, value);
}

uint32_t ps4_read_ctrl(void) {
    return ps4_read(PS4_REG_CTRL);
}

void ps4_write_ctrl(uint32_t value) {
    ps4_write(PS4_REG_CTRL, value);
}

uint32_t ps4_read_status(void) {
    return ps4_read(PS4_REG_STATUS);
}

uint32_t ps4_read_prediction(void) {
    return ps4_read(PS4_REG_PREDICTION);
}

uint32_t ps4_read_cycle_cnt(void) {
    return ps4_read(PS4_REG_CYCLE_CNT);
}

uint32_t ps4_read_total_cnt(void) {
    return ps4_read(PS4_REG_TOTAL_CNT);
}

uint32_t ps4_read_correct_cnt(void) {
    return ps4_read(PS4_REG_CORRECT_CNT);
}

uint32_t ps4_read_cyc_4b_last(void) {
    return ps4_read(PS4_REG_CYC_4B_LAST);
}

uint32_t ps4_read_cyc_8b_last(void) {
    return ps4_read(PS4_REG_CYC_8B_LAST);
}

uint32_t ps4_read_config_meta(void) {
    return ps4_read(PS4_REG_CONFIG_META);
}

uint32_t ps4_build_ctrl(
    int use_sw_override,
    int mode_8b,
    int clear_stats,
    uint8_t expected_label,
    int expected_valid,
    int rerun_pulse
) {
    uint32_t val = 0U;
    if (rerun_pulse) {
        val |= PS4_CTRL_RERUN_PULSE;
    }
    if (use_sw_override) {
        val |= PS4_CTRL_SW_OVR_EN;
        if (mode_8b) {
            val |= PS4_CTRL_SW_OVR_MODE_8B;
        }
    }
    if (clear_stats) {
        val |= PS4_CTRL_CLR_STATS_PULSE;
    }
    if (expected_valid) {
        val |= PS4_CTRL_EXP_VALID;
        val |= (((uint32_t)expected_label & 0x7U) << PS4_CTRL_EXP_LABEL_SHIFT);
    }
    return val;
}

void ps4_clear_stats(int use_sw_override, int mode_8b) {
    ps4_write_ctrl(ps4_build_ctrl(use_sw_override, mode_8b, 1, 0U, 0, 0));
}

void ps4_set_mode_override(int enable, int mode_8b) {
    ps4_write_ctrl(ps4_build_ctrl(enable, mode_8b, 0, 0U, 0, 0));
}

uint32_t ps4_read_gpio_btns(void) {
    return Xil_In32(AXI_GPIO_BASEADDR + GPIO_DATA_OFFSET) & 0x1FU;
}

uint32_t ps4_read_gpio_sw_hi(void) {
    return Xil_In32(AXI_GPIO_BASEADDR + GPIO2_DATA_OFFSET) & 0x7FU;
}

void ps4_read_all_regs(PS4RegSnapshot *snap) {
    if (snap == NULL) {
        return;
    }
    snap->ctrl        = ps4_read_ctrl();
    snap->status      = ps4_read_status();
    snap->prediction  = ps4_read_prediction();
    snap->cycle_cnt   = ps4_read_cycle_cnt();
    snap->total_cnt   = ps4_read_total_cnt();
    snap->correct_cnt = ps4_read_correct_cnt();
    snap->cyc_4b_last = ps4_read_cyc_4b_last();
    snap->cyc_8b_last = ps4_read_cyc_8b_last();
    snap->config_meta = ps4_read_config_meta();
    snap->btns        = ps4_read_gpio_btns();
    snap->sw_hi       = ps4_read_gpio_sw_hi();
}
