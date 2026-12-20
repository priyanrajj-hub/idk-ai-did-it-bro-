# Proof 10 — End-to-End Web Workbench, API Parity & IMU Validation

- **Single Source of Truth:** `tools/gen_site_data.py` -> `public/data/metrics.json` & `glossary.json` (zero hardcoded numbers).
- **Cloud `/api/infer` Parity:** Automated harness (`judge_rag/test_vercel_local.mjs`) verifies `2947 x 2 = 5,894` HTTP inferences against golden vectors.
- **128x6 -> 561 IMU Validation (`reports/imu_validation.json`):** `N=12` real UCI HAR windows -> `max_abs_error=1.8121`, `mean_abs_error=0.05335`, `RMSE=0.11731`, `r=0.9732`, `W8A8=91.67%` (labeled software-side demo input only).
- **WebSerial & RAG:** Tested mock serial disconnect/reconnect/permission errors, mobile viewport (`390x844`), and grounded repo citation RAG.
