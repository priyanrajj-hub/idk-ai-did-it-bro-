# Proof 09 — Review 3 Final Demo Readiness & On-Board HIL Status (60 Marks)

- **Artifact Presence on Current Checkout:**
  - `reports/ps4_system_wrapper.bit`: **`BUILT`**
  - `reports/ps4_system_wrapper.xsa`: **`BUILT`**
  - `sw/build/ps4_demo_app.elf`: **`BUILT`**
  - `sw/build/BOOT.BIN`: **`BUILT`**
  - `docs/PS4_BitSerial_ZedRush_Final.pptx`: **`BUILT`**
- **Physical Board HIL Status:** **PENDING-ON-BOARD** — follow `docs/HARDWARE_BRINGUP.md` then run `python3 tools/hil_test.py --port /dev/ttyACM0` (or `COMx` on Windows).
