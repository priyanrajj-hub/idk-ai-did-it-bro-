# Vivado 2026.1 GUI Waveform Loader for PS 4 (run inside Vivado Tcl Console)
# Usage: source "C:/Users/PRIYANRAJ J/.gemini/antigravity/scratch/ps4-bitserial/docs/waveforms/open_vivado_wave.tcl"

set script_dir [file dirname [file normalize [info script]]]
set wdb_file   "$script_dir/ps4_vivado_demo.wdb"

if {![file exists $wdb_file]} {
    error "Waveform database not found at $wdb_file. Run: python vivado/tcl/gen_vivado_wave_db.py"
}

catch { close_sim -force }
open_wave_database $wdb_file
create_wave_config "PS4_BitSerial_Waveforms"

set grp_clk [add_wave_group "1_Clock_and_SW0"]
add_wave -into $grp_clk /tb_ps4_system/dut/clk
add_wave -into $grp_clk /tb_ps4_system/dut/rst_n
add_wave -into $grp_clk -color #38BDF8 /tb_ps4_system/dut/sw0
add_wave -into $grp_clk -color #60A5FA /tb_ps4_system/dut/u_ctrl_fsm/active_mode

set grp_axis [add_wave_group "2_AXI_Stream_Serializer"]
add_wave -into $grp_axis -color #34D399 /tb_ps4_system/dut/s_axis_tvalid
add_wave -into $grp_axis -color #FBBF24 /tb_ps4_system/dut/s_axis_tready
add_wave -into $grp_axis /tb_ps4_system/dut/s_axis_tlast
add_wave -into $grp_axis -radix hex /tb_ps4_system/dut/s_axis_tdata
add_wave -into $grp_axis -radix unsigned /tb_ps4_system/dut/u_serializer_bram/rx_byte_cnt
add_wave -into $grp_axis -color #22D3EE /tb_ps4_system/dut/u_serializer_bram/rx_done

set grp_pe [add_wave_group "3_BitSerial_FSM_and_PE"]
add_wave -into $grp_pe -color #4ADE80 /tb_ps4_system/dut/u_ctrl_fsm/busy
add_wave -into $grp_pe -color #C084FC /tb_ps4_system/dut/u_ctrl_fsm/layer_sel
add_wave -into $grp_pe -radix unsigned /tb_ps4_system/dut/u_ctrl_fsm/tile_idx
add_wave -into $grp_pe /tb_ps4_system/dut/u_ctrl_fsm/pe_en
add_wave -into $grp_pe -radix unsigned -color #A78BFA /tb_ps4_system/dut/u_ctrl_fsm/plane_idx
add_wave -into $grp_pe -color #F87171 /tb_ps4_system/dut/u_ctrl_fsm/sign_plane
add_wave -into $grp_pe /tb_ps4_system/dut/u_serializer_bram/x_bit_out
add_wave -into $grp_pe -radix hex /tb_ps4_system/dut/u_serializer_bram/w_vec_out

set grp_out [add_wave_group "4_PostProc_ArgMax_Telemetry"]
add_wave -into $grp_out -color #FB7185 /tb_ps4_system/dut/u_ctrl_fsm/done_pulse
add_wave -into $grp_out -radix unsigned -color #FACC15 /tb_ps4_system/dut/u_post_proc/pred_class
add_wave -into $grp_out -radix unsigned -color #2DD4BF /tb_ps4_system/dut/u_ctrl_fsm/cycle_count
add_wave -into $grp_out -radix bin /tb_ps4_system/dut/leds

set cur_wcfg [current_wave_config]
if {$cur_wcfg ne ""} {
    save_wave_config "$script_dir/ps4_vivado_demo.wcfg"
}
puts "VIVADO_WAVE_OPEN_OK: Use toolbar Zoom Fit (full 8b vs 4b) or Zoom Area (5.4us..6.3us for AXIS stalls & plane_idx)."
