# PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard)
# Portable Makefile compatible with Windows GNU Make (E:/2026.1/Vivado/gnuwin/bin/make.exe) and Linux Make.

ifeq ($(OS),Windows_NT)
PYTHON ?= python
VIVADO ?= E:/2026.1/Vivado/bin/vivado.bat
XSCT ?= E:/2026.1/Vitis/bin/xsct.bat
else
PYTHON ?= python3
VIVADO ?= /mnt/e/2026.1/Vivado/bin/vivado
XSCT ?= /mnt/e/2026.1/Vitis/bin/xsct
endif
IVERILOG ?= iverilog
VVP ?= vvp
YOSYS ?= yosys

.PHONY: all golden sim sim_verilator sim_vivado synth_check vivado sw deploy app test docs clean

all: golden sim sim_verilator synth_check test

golden:
	$(PYTHON) golden/run_golden.py

sim:
	$(PYTHON) tb/run_sims.py --tool iverilog

sim_verilator:
	$(PYTHON) tb/run_sims.py --tool verilator

sim_vivado:
	$(PYTHON) tb/run_sims.py --tool xsim

synth_check:
	$(PYTHON) vivado/tcl/run_yosys_check.py

vivado:
	$(PYTHON) vivado/tcl/run_vivado_batch.py

sw:
	$(PYTHON) sw/build_sw.py

docs:
	$(PYTHON) docs/generate_diagrams.py
	$(PYTHON) docs/plot_waveforms.py
	$(PYTHON) docs/build_benchmarks.py
	$(PYTHON) docs/build_deck.py

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('tb/build'), pathlib.Path('vivado/project'), pathlib.Path('vivado/ip_repo')]]; print('Cleaned build artifacts')"
