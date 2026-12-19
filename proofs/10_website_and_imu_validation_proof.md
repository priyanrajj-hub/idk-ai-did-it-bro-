# Proof 10 — End-to-End Web Workbench, API Parity & IMU Validation

- **Single Source of Truth:** `tools/gen_site_data.py` -> `public/data/metrics.json` (zero hardcoded numbers).
- **Cloud `/api/infer` Parity:** Automated harness (`judge_rag/test_vercel_local.mjs`) verifies all `2,947 x 2 = 5,894` HTTP inferences against golden vectors (`0` mismatches).
- **128x6 -> 561 IMU Validation (`reports/imu_validation.json`):** `N=12` real UCI HAR windows -> `max_abs_error=1.44112`, `mean_abs_error=0.0727`, `RMSE=0.1417`, `r=0.9609`, `W8A8=83.33%` (labeled software-side demo input only).
- **WebSerial & RAG:** Tested mock serial disconnect/reconnect/permission errors, mobile viewport (`390x844`), and grounded repo citation RAG.
