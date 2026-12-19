# PS 4: MAC-Free Bit-Serial Neural Computation Engine — Master Proof Makefile
ifeq ($(OS),Windows_NT)
  PYTHON ?= python
  IS_WIN := 1
else
  PYTHON ?= python3
  IS_WIN := 0
endif
NODE ?= node
# Set OFFLINE_NO_VIVADO=1 only when explicitly skipping Vivado/Vitis targets (impl, fw)
OFFLINE_NO_VIVADO ?= 0

.PHONY: all check-local golden sim synth impl fw hil hil-mock docs site-data test-site report clean

# Full strict verification gate pipeline (fails loudly if Vivado/Vitis or any gate fails)
all: golden sim synth impl fw hil-mock docs site-data test-site report
	@echo "=== PS4 MAKE ALL PASSED (golden + sim + synth + impl + fw + hil-mock + docs + site-data + test-site + report) ==="

# All gates runnable without Vivado/Vitis or a plugged-in ZedBoard
check-local: golden sim synth hil-mock docs site-data test-site report
	@echo "=== PS4 MAKE CHECK-LOCAL PASSED ==="

golden:
	$(PYTHON) golden/run_golden.py
	$(PYTHON) golden/export_review1_vectors.py
	$(PYTHON) -m pytest -v golden/test_golden.py

# Runs Icarus + Verilator 2,947x2, plus xsim when Vivado is present
sim:
ifeq ($(IS_WIN),1)
	$(PYTHON) -c "import shutil, subprocess, sys; t='all' if (shutil.which('vivado') or shutil.which('xvlog') or __import__('pathlib').Path(r'E:\2026.1\Vivado\bin\xsim.bat').exists()) else 'iverilog'; sys.exit(subprocess.call([sys.executable,'-u','tb/run_sims.py','--tool',t,'--samples','20']) or (0 if t=='all' else subprocess.call([sys.executable,'-u','tb/run_sims.py','--tool','verilator','--samples','20'])))"
else
	@if command -v vivado >/dev/null 2>&1 || command -v xvlog >/dev/null 2>&1; then \
		$(PYTHON) -u tb/run_sims.py --tool all --samples 20; \
	else \
		echo "[sim] Vivado/xvlog not found; running iverilog + verilator (2,947x2) and skipping xsim."; \
		$(PYTHON) -u tb/run_sims.py --tool iverilog --samples 20; \
		$(PYTHON) -u tb/run_sims.py --tool verilator --samples 20; \
	fi
endif

synth:
	$(PYTHON) vivado/tcl/run_yosys_check.py

impl:
ifeq ($(OFFLINE_NO_VIVADO),1)
	@echo "[impl] SKIPPED (OFFLINE_NO_VIVADO=1): Vivado host required to rebuild bitstream/XSA."
else
	$(PYTHON) -u vivado/tcl/run_vivado_batch.py
endif

fw:
ifeq ($(OFFLINE_NO_VIVADO),1)
	@echo "[fw] SKIPPED (OFFLINE_NO_VIVADO=1): Vitis/XSCT host required to rebuild ELF/BOOT.BIN."
else
	$(PYTHON) -u sw/build_sw.py
	$(PYTHON) -c "from pathlib import Path; b=Path('sw/build'); assert (b/'ps4_demo_app.elf').is_file() and (b/'BOOT.BIN').is_file(), 'Missing ELF or BOOT.BIN!'; print('FW GATE OK: ELF + BOOT.BIN verified')"
endif

hil:
	$(PYTHON) tools/hil_test.py $(if $(PORT),--port $(PORT)) $(if $(SAMPLES),--samples $(SAMPLES))

hil-mock:
	$(PYTHON) -m pytest -v tools/test_hil_protocol.py

docs:
	$(PYTHON) tools/gen_docs.py

site-data:
	$(PYTHON) tools/validate_imu_extractor.py
	$(PYTHON) tools/gen_site_data.py
	$(PYTHON) judge_rag/build_index.py
	$(PYTHON) judge_rag/build_vercel_bundle.py

test-site:
	$(PYTHON) -m pytest -v app/test_end_to_end.py
	$(NODE) judge_rag/test_vercel_local.mjs

report:
	$(PYTHON) tools/gen_final_report.py

clean:
	$(PYTHON) -c "import pathlib, shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('tb/build', 'app/bin')]; ah=pathlib.Path('golden/vectors/abc.history'); ah.unlink() if ah.exists() else None"
