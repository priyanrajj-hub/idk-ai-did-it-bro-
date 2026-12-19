# Digilent ZedBoard Constraints for PS 4: MAC-Free Bit-Serial Neural Computation Engine
# All pin locations and IOSTANDARDs copied verbatim from official Digilent Zedboard-Master.xdc

# ----------------------------------------------------------------------------
# User LEDs - Bank 33 (3.3V)
# ----------------------------------------------------------------------------
set_property PACKAGE_PIN T22 [get_ports {leds[0]}];  # "LD0" - pred_class[0]
set_property PACKAGE_PIN T21 [get_ports {leds[1]}];  # "LD1" - pred_class[1]
set_property PACKAGE_PIN U22 [get_ports {leds[2]}];  # "LD2" - pred_class[2]
set_property PACKAGE_PIN U21 [get_ports {leds[3]}];  # "LD3" - active_mode (1=8b, 0=4b)
set_property PACKAGE_PIN V22 [get_ports {leds[4]}];  # "LD4" - prediction match_flag
set_property PACKAGE_PIN W22 [get_ports {leds[5]}];  # "LD5" - busy
set_property PACKAGE_PIN U19 [get_ports {leds[6]}];  # "LD6" - done toggle
set_property PACKAGE_PIN U14 [get_ports {leds[7]}];  # "LD7" - 0-DSP48 verified build (1)
set_property IOSTANDARD LVCMOS33 [get_ports {leds[*]}]

# ----------------------------------------------------------------------------
# User DIP Slide Switches - Bank 35 (default Vadj = 1.8V on ZedBoard)
# ----------------------------------------------------------------------------
set_property PACKAGE_PIN F22 [get_ports {sw0}];        # "SW0" - 0=4b fast, 1=8b high-accuracy
set_property PACKAGE_PIN G22 [get_ports {sw_hi_tri_i[0]}];  # "SW1"
set_property PACKAGE_PIN H22 [get_ports {sw_hi_tri_i[1]}];  # "SW2"
set_property PACKAGE_PIN F21 [get_ports {sw_hi_tri_i[2]}];  # "SW3"
set_property PACKAGE_PIN H19 [get_ports {sw_hi_tri_i[3]}];  # "SW4"
set_property PACKAGE_PIN H18 [get_ports {sw_hi_tri_i[4]}];  # "SW5"
set_property PACKAGE_PIN H17 [get_ports {sw_hi_tri_i[5]}];  # "SW6"
set_property PACKAGE_PIN M15 [get_ports {sw_hi_tri_i[6]}];  # "SW7"
set_property IOSTANDARD LVCMOS18 [get_ports {sw0}]
set_property IOSTANDARD LVCMOS18 [get_ports {sw_hi_tri_i[*]}]

# ----------------------------------------------------------------------------
# User Push Buttons - Bank 34 (default Vadj = 1.8V on ZedBoard)
# ----------------------------------------------------------------------------
set_property PACKAGE_PIN P16 [get_ports {btns_tri_i[0]}];  # "BTNC"
set_property PACKAGE_PIN R16 [get_ports {btns_tri_i[1]}];  # "BTND"
set_property PACKAGE_PIN N15 [get_ports {btns_tri_i[2]}];  # "BTNL"
set_property PACKAGE_PIN R18 [get_ports {btns_tri_i[3]}];  # "BTNR"
set_property PACKAGE_PIN T18 [get_ports {btns_tri_i[4]}];  # "BTNU"
set_property IOSTANDARD LVCMOS18 [get_ports {btns_tri_i[*]}]

# ----------------------------------------------------------------------------
# False-path constraints for human-rate asynchronous peripherals
# (sw0 is synchronized inside precision_ctrl_fsm via a 2-FF synchronizer)
# ----------------------------------------------------------------------------
set_false_path -from [get_ports {sw0 sw_hi_tri_i[*] btns_tri_i[*]}]
set_false_path -to   [get_ports {leds[*]}]
