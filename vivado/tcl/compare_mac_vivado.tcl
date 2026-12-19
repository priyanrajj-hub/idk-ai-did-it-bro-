# Standalone Vivado Out-of-Context (OOC) Synthesis Comparison:
# Compares our MAC-free bit-serial PE array (bit_serial_pe_array) against
# conventional parallel MAC baselines (mac_baseline_ref FORCE_LUT=1 and FORCE_LUT=0)
# on xc7z020clg484-1 @ 100 MHz for LUT, FF, DSP48E1, WNS, and Power!

set script_dir [file dirname [file normalize [info script]]]
set root_dir   [file normalize "$script_dir/../.."]
if {$::tcl_platform(platform) eq "windows"} {
    catch { set root_dir [string map {\\ /} [file attributes $root_dir -shortname]] }
}
set rep_dir    "$root_dir/reports"
set xdc_ooc    "$root_dir/vivado/xdc/_ooc_100mhz.xdc"
file mkdir $rep_dir

set fh [open $xdc_ooc w]
puts $fh "create_clock -period 10.000 -name clk \[get_ports clk\]"
close $fh

set target_tag "all"
if {$argc >= 1} {
    set target_tag [lindex $argv 0]
}

proc run_ooc {tag rtl_file top_name generics} {
    global rep_dir xdc_ooc
    create_project -in_memory -part xc7z020clg484-1
    read_verilog $rtl_file
    read_xdc $xdc_ooc
    if {$generics ne ""} {
        synth_design -top $top_name -part xc7z020clg484-1 -mode out_of_context -generic $generics
    } else {
        synth_design -top $top_name -part xc7z020clg484-1 -mode out_of_context
    }
    opt_design
    place_design
    route_design
    report_utilization -file "$rep_dir/ooc_${tag}_util.rpt"
    report_timing_summary -file "$rep_dir/ooc_${tag}_timing.rpt"
    report_power -file "$rep_dir/ooc_${tag}_power.rpt"
    set dsp [llength [get_cells -hierarchical -filter {PRIMITIVE_TYPE =~ ARITHMETIC.DSP.*}]]
    puts "OOC_${tag}_DSP=$dsp"
    close_project
}

if {$target_tag eq "all" || $target_tag eq "bitserial_pe16"} {
    run_ooc "bitserial_pe16" "$root_dir/rtl/bit_serial_pe_array.v" "bit_serial_pe_array" ""
}
if {$target_tag eq "all" || $target_tag eq "mac_lut16"} {
    run_ooc "mac_lut16"      "$root_dir/rtl/mac_baseline_ref.v"    "mac_baseline_ref"    "FORCE_LUT=1"
}
if {$target_tag eq "all" || $target_tag eq "mac_dsp16"} {
    run_ooc "mac_dsp16"      "$root_dir/rtl/mac_baseline_ref.v"    "mac_baseline_ref"    "FORCE_LUT=0"
}

file delete -force $xdc_ooc
puts "OOC_COMPARISON_DONE"
exit
