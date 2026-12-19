# Full Vivado Batch Flow for PS 4 on Digilent ZedBoard (xc7z020clg484-1)
# Builds:
#   1. Vivado project + Zynq PS7 (100 MHz FCLK_CLK0, M_AXI_GP0, S_AXI_HP0, ZedBoard DDR3/UART1/SD0)
#   2. Block design: PS7 + AXI-DMA + AXI GPIO (SW7..SW1, BTNs) + Custom IP ps4_bitserial_top
#   3. Synthesis + Implementation + Bitstream (or post-route timing/util/power reports)
#   4. Hard gates: FAIL if DSP48E1 != 0, WNS < 0.000 ns, or inferred latches != 0!

set script_dir [file dirname [file normalize [info script]]]
set root_dir   [file normalize "$script_dir/../.."]
if {$::tcl_platform(platform) eq "windows"} {
    catch { set root_dir [string map {\\ /} [file attributes $root_dir -shortname]] }
}
set proj_dir   "$root_dir/vivado/project/ps4_zedboard"
set ip_repo    "$root_dir/vivado/ip_repo"
set rep_dir    "$root_dir/reports"

file mkdir $rep_dir
file delete -force $proj_dir
file mkdir $proj_dir

create_project ps4_zedboard $proj_dir -part xc7z020clg484-1 -force

# Register packaged custom IP repository
set_property ip_repo_paths [list $ip_repo] [current_project]
update_ip_catalog -rebuild

# Add the 5 RTL initialization .mem files to sources_1 so global synthesis finds them reliably
add_files -norecurse [list \
    "$root_dir/golden/vectors/weights_8b_tiled.mem" \
    "$root_dir/golden/vectors/weights_4b_tiled.mem" \
    "$root_dir/golden/vectors/biases_8b.mem" \
    "$root_dir/golden/vectors/biases_4b.mem" \
    "$root_dir/golden/vectors/shifts.mem" \
]
add_files -fileset constrs_1 -norecurse "$root_dir/vivado/xdc/zedboard_ps4.xdc"

# ----------------------------------------------------------------------------
# Block Design: Zynq PS7 + AXI-DMA + AXI GPIO + Custom IP ps4_bitserial_top
# ----------------------------------------------------------------------------
create_bd_design "ps4_system"

# 1. Zynq7 Processing System configured for Digilent ZedBoard (DDR3 MT41K128M16JT-125, UART1, SD0, 100 MHz PL)
create_bd_cell -type ip -vlnv xilinx.com:ip:processing_system7:5.5 ps7_0
set_property -dict [list \
    CONFIG.PCW_PRESET_BANK0_VOLTAGE {LVCMOS 3.3V} \
    CONFIG.PCW_PRESET_BANK1_VOLTAGE {LVCMOS 1.8V} \
    CONFIG.PCW_CRYSTAL_PERIPHERAL_FREQMHZ {33.333333} \
    CONFIG.PCW_APU_PERIPHERAL_FREQMHZ {666.666666} \
    CONFIG.PCW_FPGA0_PERIPHERAL_FREQMHZ {100.000000} \
    CONFIG.PCW_USE_M_AXI_GP0 {1} \
    CONFIG.PCW_USE_S_AXI_HP0 {1} \
    CONFIG.PCW_UART1_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_UART1_UART1_IO {MIO 48 .. 49} \
    CONFIG.PCW_UART1_BAUD_RATE {115200} \
    CONFIG.PCW_SD0_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_SD0_SD0_IO {MIO 40 .. 45} \
    CONFIG.PCW_QSPI_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_QSPI_QSPI_IO {MIO 1 .. 6} \
    CONFIG.PCW_USB0_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_ENET0_PERIPHERAL_ENABLE {1} \
    CONFIG.PCW_UIPARAM_DDR_PARTNO {MT41K128M16JT-125} \
    CONFIG.PCW_UIPARAM_DDR_BUS_WIDTH {32 Bit} \
    CONFIG.PCW_UIPARAM_DDR_MEMORY_TYPE {DDR 3} \
    CONFIG.PCW_UIPARAM_DDR_BOARD_DELAY0 {0.41} \
    CONFIG.PCW_UIPARAM_DDR_BOARD_DELAY1 {0.411} \
    CONFIG.PCW_UIPARAM_DDR_BOARD_DELAY2 {0.341} \
    CONFIG.PCW_UIPARAM_DDR_BOARD_DELAY3 {0.358} \
    CONFIG.PCW_UIPARAM_DDR_DQS_TO_CLK_DELAY_0 {0.025} \
    CONFIG.PCW_UIPARAM_DDR_DQS_TO_CLK_DELAY_1 {0.028} \
    CONFIG.PCW_UIPARAM_DDR_DQS_TO_CLK_DELAY_2 {-0.009} \
    CONFIG.PCW_UIPARAM_DDR_DQS_TO_CLK_DELAY_3 {-0.061} \
    CONFIG.PCW_UIPARAM_DDR_TRAIN_WRITE_LEVEL {1} \
    CONFIG.PCW_UIPARAM_DDR_TRAIN_READ_GATE {1} \
    CONFIG.PCW_UIPARAM_DDR_TRAIN_DATA_EYE {1} \
] [get_bd_cells ps7_0]

# Run FIXED_IO & DDR automation
apply_bd_automation -rule xilinx.com:bd_rule:processing_system7 -config { \
    make_external "FIXED_IO, DDR" \
    Master "Disable" \
    Slave "Disable" \
} [get_bd_cells ps7_0]

# 2. AXI-DMA (MM2S only, 32-bit AXI-Stream, no SG for simple deterministic bare-metal DMA)
create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma:7.1 axi_dma_0
set_property -dict [list \
    CONFIG.c_include_sg {0} \
    CONFIG.c_sg_include_stscntrl_strm {0} \
    CONFIG.c_include_s2mm {0} \
    CONFIG.c_m_axis_mm2s_tdata_width {32} \
    CONFIG.c_mm2s_burst_size {16} \
] [get_bd_cells axi_dma_0]

# 3. AXI GPIO for pushbuttons (5b) & upper slide switches SW7..SW1 (7b)
create_bd_cell -type ip -vlnv xilinx.com:ip:axi_gpio:2.0 axi_gpio_0
set_property -dict [list \
    CONFIG.C_IS_DUAL {1} \
    CONFIG.C_GPIO_WIDTH {5} \
    CONFIG.C_ALL_INPUTS {1} \
    CONFIG.C_GPIO2_WIDTH {7} \
    CONFIG.C_ALL_INPUTS_2 {1} \
] [get_bd_cells axi_gpio_0]

# 4. Custom IP: PS 4 MAC-Free Bit-Serial Accelerator
create_bd_cell -type ip -vlnv user.org:user:ps4_bitserial_top:1.0 ps4_core_0

# 5. External ports for SW0, SW[7:1], BTNs, LEDs
create_bd_port -dir I sw0
create_bd_port -dir O -from 7 -to 0 leds
create_bd_port -dir I -from 4 -to 0 btns_tri_i
create_bd_port -dir I -from 6 -to 0 sw_hi_tri_i

connect_bd_net [get_bd_ports sw0]         [get_bd_pins ps4_core_0/sw0]
connect_bd_net [get_bd_ports leds]        [get_bd_pins ps4_core_0/leds]
connect_bd_net [get_bd_ports btns_tri_i]  [get_bd_pins axi_gpio_0/gpio_io_i]
connect_bd_net [get_bd_ports sw_hi_tri_i] [get_bd_pins axi_gpio_0/gpio2_io_i]

# Connect AXI-Stream MM2S -> ps4_core_0
connect_bd_intf_net [get_bd_intf_pins axi_dma_0/M_AXIS_MM2S] [get_bd_intf_pins ps4_core_0/s_axis]

# Connect AXI4-Lite slaves via automation
apply_bd_automation -rule xilinx.com:bd_rule:axi4 -config { \
    Clk_master {Auto} \
    Clk_slave {Auto} \
    Clk_xbar {Auto} \
    Master {/ps7_0/M_AXI_GP0} \
    Slave {/axi_dma_0/S_AXI_LITE} \
    ddr_seg {Auto} \
    intc_ip {New AXI Interconnect} \
    master_apm {0} \
} [get_bd_intf_pins axi_dma_0/S_AXI_LITE]

apply_bd_automation -rule xilinx.com:bd_rule:axi4 -config { \
    Clk_master {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Clk_slave {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Clk_xbar {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Master {/ps7_0/M_AXI_GP0} \
    Slave {/axi_gpio_0/S_AXI} \
    ddr_seg {Auto} \
    intc_ip {Auto} \
    master_apm {0} \
} [get_bd_intf_pins axi_gpio_0/S_AXI]

apply_bd_automation -rule xilinx.com:bd_rule:axi4 -config { \
    Clk_master {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Clk_slave {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Clk_xbar {/ps7_0/FCLK_CLK0 (100 MHz)} \
    Master {/ps7_0/M_AXI_GP0} \
    Slave {/ps4_core_0/s_axi} \
    ddr_seg {Auto} \
    intc_ip {Auto} \
    master_apm {0} \
} [get_bd_intf_pins ps4_core_0/s_axi]

# Connect AXI-DMA HP0 master via automation
apply_bd_automation -rule xilinx.com:bd_rule:axi4 -config { \
    Clk_master {Auto} \
    Clk_slave {Auto} \
    Clk_xbar {Auto} \
    Master {/axi_dma_0/M_AXI_MM2S} \
    Slave {/ps7_0/S_AXI_HP0} \
    ddr_seg {Auto} \
    intc_ip {New AXI SmartConnect} \
    master_apm {0} \
} [get_bd_intf_pins ps7_0/S_AXI_HP0]

# Fix deterministic base addresses for bare-metal C driver (sw/) regardless of auto-segment naming
foreach {seg_pat target_addr} {
    *axi_dma_0*  0x40400000
    *axi_gpio_0* 0x41200000
    *ps4_core_0* 0x40000000
} {
    set segs [get_bd_addr_segs -of_objects [get_bd_addr_spaces ps7_0/Data] -quiet]
    foreach s $segs {
        if {[string match $seg_pat $s]} {
            set_property offset $target_addr $s
            puts "ADDR_MAP: $s -> $target_addr"
            break
        }
    }
}

validate_bd_design
save_bd_design

# Generate wrapper and set Global synthesis mode so .mem files resolve reliably
set_property synth_checkpoint_mode None [get_files "$proj_dir/ps4_zedboard.srcs/sources_1/bd/ps4_system/ps4_system.bd"]
make_wrapper -files [get_files "$proj_dir/ps4_zedboard.srcs/sources_1/bd/ps4_system/ps4_system.bd"] -top
add_files -norecurse "$proj_dir/ps4_zedboard.gen/sources_1/bd/ps4_system/hdl/ps4_system_wrapper.v"
set_property top ps4_system_wrapper [current_fileset]
update_compile_order -fileset sources_1

# ----------------------------------------------------------------------------
# Synthesis
# ----------------------------------------------------------------------------
launch_runs synth_1 -jobs 8
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] != "100%"} {
    error "Synthesis failed! Status: [get_property STATUS [get_runs synth_1]]"
}

open_run synth_1
report_utilization -file "$rep_dir/vivado_synth_utilization.rpt"
report_utilization -hierarchical -file "$rep_dir/vivado_synth_util_hier.rpt"

# Gate 1: Verify 0 DSP48E1 slices, 0 inferred latches, and 0 synthesis critical warnings
set synth_dsp [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ ARITHMETIC.DSP.*}]]
set synth_latches [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ REGISTER.LATCH.*}]]
set synth_log "$proj_dir/ps4_zedboard.runs/synth_1/runme.log"
if {![file exists $synth_log]} {
    error "HARD RULE VIOLATION: Missing synthesis log at $synth_log (cannot verify 0 critical warnings)!"
}
set fp [open $synth_log r]
set synth_txt [read $fp]
close $fp
set synth_crits [regexp -all -line {^CRITICAL WARNING:} $synth_txt]
puts "SYNTH_CHECK: DSP48=$synth_dsp LATCHES=$synth_latches CRIT_WARN=$synth_crits"
if {$synth_dsp != 0} {
    error "HARD RULE VIOLATION: Post-synthesis DSP48 count = $synth_dsp (must be 0)!"
}
if {$synth_latches != 0} {
    error "HARD RULE VIOLATION: Post-synthesis inferred latch count = $synth_latches (must be 0)!"
}
if {$synth_crits != 0} {
    error "HARD RULE VIOLATION: Post-synthesis critical warnings = $synth_crits (must be 0)! Check $synth_log"
}

# ----------------------------------------------------------------------------
# Implementation & Bitstream
# ----------------------------------------------------------------------------
launch_runs impl_1 -to_step write_bitstream -jobs 8
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] != "100%"} {
    error "Implementation failed! Status: [get_property STATUS [get_runs impl_1]]"
}

open_run impl_1
report_utilization -file "$rep_dir/vivado_impl_utilization.rpt"
report_utilization -file "$rep_dir/utilization.rpt"
report_utilization -hierarchical -file "$rep_dir/vivado_impl_util_hier.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -input_pins -file "$rep_dir/vivado_timing_summary.rpt"
report_timing_summary -delay_type min_max -report_unconstrained -check_timing_verbose -max_paths 10 -input_pins -file "$rep_dir/timing_summary.rpt"
report_power -file "$rep_dir/vivado_power.rpt"
report_power -file "$rep_dir/power.rpt"
report_drc -file "$rep_dir/drc.rpt"
report_methodology -file "$rep_dir/methodology.rpt"

# Gate 2: Hard verify 0 DSP, 0 latches, 0 impl critical warnings, WNS >= 0 ns, TNS == 0 ns, WHS >= 0 ns
set impl_dsp [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ ARITHMETIC.DSP.*}]]
set impl_latches [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ REGISTER.LATCH.*}]]
set wns [get_property STATS.WNS [get_runs impl_1]]
set whs [get_property STATS.WHS [get_runs impl_1]]
set tns [get_property STATS.TNS [get_runs impl_1]]
set impl_log "$proj_dir/ps4_zedboard.runs/impl_1/runme.log"
if {![file exists $impl_log]} {
    error "HARD RULE VIOLATION: Missing implementation log at $impl_log (cannot verify 0 critical warnings)!"
}
set fp [open $impl_log r]
set impl_txt [read $fp]
close $fp
set impl_crits [regexp -all -line {^CRITICAL WARNING:} $impl_txt]
puts "IMPL_CHECK: DSP48=$impl_dsp LATCHES=$impl_latches CRIT_WARN=$impl_crits WNS=${wns}ns TNS=${tns}ns WHS=${whs}ns"

if {$impl_dsp != 0} {
    error "HARD RULE VIOLATION: Post-implementation DSP48 count = $impl_dsp (must be 0)!"
}
if {$impl_latches != 0} {
    error "HARD RULE VIOLATION: Post-implementation inferred latch count = $impl_latches (must be 0)!"
}
if {$impl_crits != 0} {
    error "HARD RULE VIOLATION: Post-implementation critical warnings = $impl_crits (must be 0)! Check $impl_log"
}
if {$wns eq "" || $tns eq "" || $whs eq ""} {
    error "TIMING FAILURE: Missing WNS/TNS/WHS property (WNS=$wns TNS=$tns WHS=$whs)!"
}
if {$wns < 0.0} {
    error "TIMING FAILURE: WNS = $wns ns (< 0.0 ns at 100 MHz)! Fix in RTL pipeline, do NOT lower clock."
}
if {$tns != 0.0} {
    error "TIMING FAILURE: TNS = $tns ns (!= 0.0 ns at 100 MHz)!"
}
if {$whs < 0.0} {
    error "TIMING FAILURE: WHS = $whs ns (< 0.0 ns at 100 MHz)! Fix hold violation."
}

# Export bitstream & XSA hardware handoff for Vitis / XSCT bare-metal SW
set bit_src "$proj_dir/ps4_zedboard.runs/impl_1/ps4_system_wrapper.bit"
file copy -force $bit_src "$rep_dir/ps4_system_wrapper.bit"
write_hw_platform -fixed -include_bit -force -file "$rep_dir/ps4_system_wrapper.xsa"
puts "VIVADO_BUILD_SUCCESS: Bitstream & XSA exported to $rep_dir"
exit
