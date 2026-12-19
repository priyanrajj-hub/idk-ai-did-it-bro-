# Package ps4_bitserial_top as a reusable Vivado IP in vivado/ip_repo/ps4_bitserial
set script_dir [file dirname [file normalize [info script]]]
set root_dir   [file normalize "$script_dir/../.."]
if {$::tcl_platform(platform) eq "windows"} {
    catch { set root_dir [string map {\\ /} [file attributes $root_dir -shortname]] }
}
set ip_dir     "$root_dir/vivado/ip_repo/ps4_bitserial"
set tmp_proj   "$root_dir/vivado/project/_ip_pkg_tmp"

file delete -force $ip_dir
file delete -force $tmp_proj
file mkdir $ip_dir

create_project -force ip_pkg_tmp $tmp_proj -part xc7z020clg484-1

# Copy RTL and .mem initialization files into IP src/ so IP is self-contained
set ip_src "$ip_dir/src"
file mkdir $ip_src

foreach f [list \
    "$root_dir/rtl/bit_serial_serializer_bram.v" \
    "$root_dir/rtl/bit_serial_pe_array.v" \
    "$root_dir/rtl/precision_ctrl_fsm.v" \
    "$root_dir/rtl/post_proc_argmax.v" \
    "$root_dir/rtl/axi_demo_if.v" \
    "$root_dir/rtl/ps4_bitserial_top.v" \
    "$root_dir/golden/vectors/weights_8b_tiled.mem" \
    "$root_dir/golden/vectors/weights_4b_tiled.mem" \
    "$root_dir/golden/vectors/biases_8b.mem" \
    "$root_dir/golden/vectors/biases_4b.mem" \
    "$root_dir/golden/vectors/shifts.mem" \
] {
    file copy -force $f $ip_src/
}

add_files -norecurse [glob "$ip_src/*.v" "$ip_src/*.mem"]
set_property top ps4_bitserial_top [current_fileset]
update_compile_order -fileset sources_1

# Package project into IP repo (stay in current core without edit_ip_in_project)
ipx::package_project -root_dir $ip_dir -vendor user.org -library user -taxonomy /UserIP -import_files -force

set core [ipx::current_core]
set_property name ps4_bitserial_top $core
set_property display_name "PS4 MAC-Free Bit-Serial Accelerator (0 DSP48)" $core
set_property description "ZedBoard 561->64->6 bit-serial MLP inference accelerator with SW0 4b/8b scaling and 0 DSP48E1" $core
set_property version 1.0 $core

# Ensure AXI4-Lite & AXI4-Stream interfaces are properly associated with clk / rst_n
foreach bi [ipx::get_bus_interfaces -of_objects $core] {
    set bname [get_property name $bi]
    puts "IPX_BUSIF: $bname"
    if {[string match -nocase "*axi*" $bname] || [string match -nocase "*axis*" $bname]} {
        catch { ipx::associate_bus_interfaces -busif $bname -clock clk $core }
    }
}
# Guarantee ASSOCIATED_BUSIF and ASSOCIATED_RESET on clk interface explicitly
set clk_intf [ipx::get_bus_interfaces clk -of_objects $core]
if {$clk_intf ne ""} {
    set p_busif [ipx::get_bus_parameters ASSOCIATED_BUSIF -of_objects $clk_intf]
    if {$p_busif eq ""} {
        set p_busif [ipx::add_bus_parameter ASSOCIATED_BUSIF $clk_intf]
    }
    set_property value "s_axis:s_axi" $p_busif
    set p_rst [ipx::get_bus_parameters ASSOCIATED_RESET -of_objects $clk_intf]
    if {$p_rst eq ""} {
        set p_rst [ipx::add_bus_parameter ASSOCIATED_RESET $clk_intf]
    }
    set_property value "rst_n" $p_rst
}

set rst_intf [ipx::get_bus_interfaces rst_n -of_objects $core]
if {$rst_intf ne ""} {
    set_property value ACTIVE_LOW [ipx::get_bus_parameters POLARITY -of_objects $rst_intf]
}

# Ensure .mem files are included in synthesis & simulation file groups
foreach fg_name {xilinx_anylanguagesynthesis xilinx_anylanguagebehavioralsimulation} {
    set fg [ipx::get_file_groups $fg_name -of_objects $core]
    if {$fg ne ""} {
        foreach mem_f [glob -tails -directory $ip_src *.mem] {
            if {[ipx::get_files "src/$mem_f" -of_objects $fg] eq ""} {
                set f_obj [ipx::add_file "src/$mem_f" $fg]
                set_property type mem $f_obj
            }
        }
    }
}

ipx::create_xgui_files $core
ipx::update_checksums $core
ipx::check_integrity $core
ipx::save_core $core
close_project

file delete -force $tmp_proj
puts "IP_PACKAGED_OK: $ip_dir"
exit
