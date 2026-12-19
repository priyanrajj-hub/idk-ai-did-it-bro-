# Stage 1: Create Digilent ZedBoard Vivado project (xc7z020clg484-1) and package custom IP
set script_dir [file dirname [file normalize [info script]]]
source "$script_dir/package_ip.tcl"
