# Stage 2: Create Zynq7 Block Design (PS7 100MHz, AXI-DMA, AXI-GPIO, ps4_core_0)
# Implemented cleanly via the validated single-pass flow in build_bd_and_impl.tcl
set script_dir [file dirname [file normalize [info script]]]
puts "NOTE: Stage 2 BD creation is integrated in build_bd_and_impl.tcl (call 01_create_project.tcl + build_bd_and_impl.tcl)"
