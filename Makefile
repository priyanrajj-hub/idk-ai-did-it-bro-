# PS 4: MAC-Free Bit-Serial Neural Computation Engine — Master Proof Makefile
PYTHON ?= python
NODE   ?= node

.PHONY: all golden sim synth impl fw hil site-data test-site report clean

# Full fail-loud verification gate pipeline (Physical HIL remains optional if board is not plugged)
all: golden sim synth impl fw site-data test-site report
	@echo "=== PS4 MAKE ALL PASSED (golden + sim + yosys/vivado synth/impl/timesim + fw + site-data + test-site + report) ==="

golden:
	$(PYTHON) golden/run_golden.py
	$(PYTHON) golden/export_review1_vectors.py
	$(PYTHON) -m pytest -v golden/test_golden.py

sim:
	$(PYTHON) -u tb/run_sims.py --tool all --samples 20

synth:
	$(PYTHON) vivado/tcl/run_yosys_check.py

impl:
	$(PYTHON) -u vivado/tcl/run_vivado_batch.py

fw:
	$(PYTHON) -u sw/build_sw.py
	$(PYTHON) -c "from pathlib import Path; b=Path('sw/build'); assert (b/'ps4_demo_app.elf').is_file() and (b/'BOOT.BIN').is_file(), 'Missing ELF or BOOT.BIN!'; print('FW GATE OK: ELF + BOOT.BIN verified')"

hil:
	$(PYTHON) tools/hil_test.py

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
	$(PYTHON) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('tb/build', 'app/bin')]"
