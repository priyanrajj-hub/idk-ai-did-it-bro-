# Generate routed Post-Implementation Timing Simulation netlist & SDF for ps4_bitserial_top
# Uses absolute short paths for .mem files so BRAM INIT attributes are embedded cleanly in timesim.v.

set script_dir [file dirname [file normalize [info script]]]
set root_dir   [file normalize "$script_dir/../.."]
if {$::tcl_platform(platform) eq "windows"} {
    catch { set root_dir [string map {\\ /} [file attributes $root_dir -shortname]] }
}
set sim_stage  "$root_dir/tb/build/timesim"
file mkdir $sim_stage

set xdc_ts "$sim_stage/_timesim_100mhz.xdc"
set fh [open $xdc_ts w]
puts $fh "create_clock -period 10.000 -name clk \[get_ports clk\]"
close $fh

create_project -in_memory -part xc7z020clg484-1

# Copy .mem files into working stage directory so Vivado synthesis embeds real quantized weights/biases
foreach memf {weights_8b_tiled.mem weights_4b_tiled.mem biases_8b.mem biases_4b.mem shifts.mem} {
    file copy -force "$root_dir/golden/vectors/$memf" "$sim_stage/$memf"
}
cd $sim_stage

read_verilog [list \
    "$root_dir/rtl/bit_serial_serializer_bram.v" \
    "$root_dir/rtl/bit_serial_pe_array.v" \
    "$root_dir/rtl/precision_ctrl_fsm.v" \
    "$root_dir/rtl/post_proc_argmax.v" \
    "$root_dir/rtl/axi_demo_if.v" \
    "$root_dir/rtl/ps4_bitserial_top.v" \
]
read_xdc $xdc_ts

# Default INIT_FILE parameters resolve directly inside cwd ($sim_stage)
synth_design -top ps4_bitserial_top -part xc7z020clg484-1 -mode out_of_context

opt_design
place_design
route_design

set ts_dsp   [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ ARITHMETIC.DSP.*}]]
set ts_latch [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ REGISTER.LATCH.*}]]
if {$ts_dsp != 0 || $ts_latch != 0} {
    error "TIMESIM gate failed: DSP=$ts_dsp LATCH=$ts_latch"
}

write_verilog -mode timesim -nolib -sdf_anno true -force "$sim_stage/ps4_bitserial_top_timesim.v"
write_sdf -process_corner slow -force "$sim_stage/ps4_bitserial_top_timesim.sdf"
close_project
puts "TIMESIM_EXPORT_OK: $sim_stage"
exit
