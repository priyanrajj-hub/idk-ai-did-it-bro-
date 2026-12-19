# PS 4: MAC-Free Bit-Serial Neural Computation Engine (Digilent ZedBoard)
# One-command reproducible verification, firmware build, docs, and site pipeline.

ifeq ($(OS),Windows_NT)
PYTHON ?= python
VIVADO ?= E:/2026.1/Vivado/bin/vivado.bat
XSCT ?= E:/2026.1/Vitis/bin/xsct.bat
else
PYTHON ?= python3
VIVADO ?= /mnt/e/2026.1/Vivado/bin/vivado
XSCT ?= /mnt/e/2026.1/Vitis/bin/xsct
endif

.PHONY: all golden sim sim_verilator sim_vivado synth synth_check impl vivado fw sw hil-mock site-data test-site test docs report clean

all: golden sim sim_verilator synth_check hil-mock site-data test-site test docs report
	@echo "=== ALL AUTOMATED GATES PASSED ==="

golden:
	$(PYTHON) golden/08_run_all_checks.py
	$(PYTHON) -m pytest golden/test_golden.py

sim:
	$(PYTHON) tb/run_sims.py --tool iverilog --samples 20

sim_verilator:
	$(PYTHON) tb/run_sims.py --tool verilator

sim_vivado:
	$(PYTHON) tb/run_sims.py --tool xsim

synth: synth_check

synth_check:
	$(PYTHON) vivado/tcl/run_yosys_check.py
	$(PYTHON) tools/gen_reports_summary.py

impl: vivado

vivado:
	$(PYTHON) vivado/tcl/run_vivado_batch.py
	$(PYTHON) tools/gen_reports_summary.py

fw: sw

sw:
	$(PYTHON) sw/build_sw.py

hil-mock:
	$(PYTHON) tools/hil_test.py --mock --samples 50

site-data:
	$(PYTHON) tools/gen_site_data.py

test-site:
	node judge_rag/test_vercel_local.mjs

test:
	gcc -O2 -Wall tb/test_c_baseline.c -o /tmp/test_c_baseline && /tmp/test_c_baseline
	PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 $(PYTHON) -m pytest golden/test_golden.py app/test_end_to_end.py

docs:
	$(PYTHON) tools/gen_docs.py
	$(PYTHON) docs/generate_diagrams.py
	$(PYTHON) docs/plot_waveforms.py
	$(PYTHON) docs/build_benchmarks.py
	$(PYTHON) docs/build_deck.py

report:
	$(PYTHON) tools/gen_final_report.py
	$(PYTHON) judge_rag/build_index.py

clean:
	$(PYTHON) -c "import shutil, pathlib; [shutil.rmtree(p, ignore_errors=True) for p in [pathlib.Path('tb/build'), pathlib.Path('vivado/project'), pathlib.Path('vivado/ip_repo')]]; print('Cleaned build artifacts')"
