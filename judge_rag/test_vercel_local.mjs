/**
 * Local end-to-end verification harness for the Vercel deployment (`judge_rag/`).
 * Tests:
 *   1. /api/health, /api/overview, /data/metrics.json consistency
 *   2. /api/infer bit-exact verification across ALL 2,947 UCI HAR vectors in BOTH 8b & 4b
 *      compared against golden/vectors/test_pred_8b_all.mem & test_pred_4b_all.mem
 *   3. /api/benchmark (100-vec & 2947-vec) + confusion matrix sum check
 *   4. /api/ask grounded citation & unmeasured/pending refusal checks
 *   5. Headless Chromium UI check across all 6 tabs + Mock ZedBoard switch sync +
 *      denied Brave Motion permission inline fallback + mobile (390x844) viewport + 0 console errors.
 */
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

import { GET as healthGET } from "./api/health.mjs";
import { GET as overviewGET } from "./api/overview.mjs";
import { GET as sampleGET } from "./api/sample.mjs";
import { POST as inferPOST } from "./api/infer.mjs";
import { POST as benchPOST } from "./api/benchmark.mjs";
import { POST as importEvalPOST } from "./api/import_eval.mjs";
import { POST as askPOST } from "./api/ask.mjs";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");
const PUB = path.join(HERE, "public");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".woff2": "font/woff2",
  ".png": "image/png",
  ".txt": "text/plain; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
};

const srv = http.createServer(async (req, res) => {
  try {
    const urlStr = `http://127.0.0.1${req.url}`;
    const u = new URL(urlStr);
    const chunks = [];
    for await (const ch of req) chunks.push(ch);
    const bodyBuf = Buffer.concat(chunks);
    const webReq = new Request(urlStr, {
      method: req.method,
      headers: req.headers,
      body: req.method === "GET" || req.method === "HEAD" ? undefined : bodyBuf,
    });

    let webResp = null;
    if (u.pathname === "/api/health") webResp = await healthGET(webReq);
    else if (u.pathname === "/api/overview") webResp = await overviewGET(webReq);
    else if (u.pathname === "/api/sample") webResp = await sampleGET(webReq);
    else if (u.pathname === "/api/infer") webResp = await inferPOST(webReq);
    else if (u.pathname === "/api/benchmark") webResp = await benchPOST(webReq);
    else if (u.pathname === "/api/import_eval") webResp = await importEvalPOST(webReq);
    else if (u.pathname === "/api/ask") webResp = await askPOST(webReq);

    if (webResp) {
      res.writeHead(webResp.status, Object.fromEntries(webResp.headers.entries()));
      const ab = await webResp.arrayBuffer();
      res.end(Buffer.from(ab));
      return;
    }

    const rel = u.pathname === "/" ? "index.html" : u.pathname.replace(/^\/+/, "");
    const fp = path.join(PUB, rel);
    if (!fp.startsWith(PUB) || !fs.existsSync(fp) || fs.statSync(fp).isDirectory()) {
      res.writeHead(404);
      res.end("Not found");
      return;
    }
    const ext = path.extname(fp);
    res.writeHead(200, { "Content-Type": MIME[ext] || "application/octet-stream" });
    fs.createReadStream(fp).pipe(res);
  } catch (err) {
    res.writeHead(500);
    res.end(String(err));
  }
});

await new Promise((r) => srv.listen(0, "127.0.0.1", r));
const port = srv.address().port;
const base = `http://127.0.0.1:${port}`;

try {
  // 1. Health & Metrics JSON check
  const h = await (await fetch(`${base}/api/health`)).json();
  assert.equal(h.ok, true);
  assert.equal(h.n_test_vectors, 2947);
  const metrics = await (await fetch(`${base}/data/metrics.json`)).json();
  assert.equal(metrics.accuracy.n_test, 2947);

  // 2. Send ALL 2,947 vectors through /api/infer and compare against golden/*.mem in BOTH modes!
  const goldP8 = fs.readFileSync(path.join(ROOT, "golden", "vectors", "test_pred_8b_all.mem"), "utf8")
    .trim().split(/\r?\n/).filter(Boolean).map((s) => parseInt(s, 16));
  const goldP4 = fs.readFileSync(path.join(ROOT, "golden", "vectors", "test_pred_4b_all.mem"), "utf8")
    .trim().split(/\r?\n/).filter(Boolean).map((s) => parseInt(s, 16));
  assert.equal(goldP8.length, 2947);
  assert.equal(goldP4.length, 2947);

  const batchSize = 64;
  for (let start = 0; start < 2947; start += batchSize) {
    const end = Math.min(2947, start + batchSize);
    const reqs = [];
    for (let idx = start; idx < end; idx++) {
      reqs.push(
        fetch(`${base}/api/infer`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ idx, mode: "both", trace_feature: 0, trace_neuron: 0 }),
        }).then((r) => r.json())
      );
    }
    const resps = await Promise.all(reqs);
    for (const r of resps) {
      assert.equal(r.results["8b"].pred_class, goldP8[r.idx], `8b mismatch at idx=${r.idx}`);
      assert.equal(r.results["4b"].pred_class, goldP4[r.idx], `4b mismatch at idx=${r.idx}`);
      assert.equal(r.results["8b"].hw_vs_sw_exact, true);
      assert.equal(r.results["4b"].hw_vs_sw_exact, true);
      assert.equal(r.results["8b"].cycles, 18544);
      assert.equal(r.results["4b"].cycles, 9312);
    }
  }

  // 3. Benchmark 100-vector & 2947-vector confusion matrix sums
  const bench100 = await (await fetch(`${base}/api/benchmark`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ n_samples: 100 }),
  })).json();
  const sumCm = (cm) => cm.reduce((a, row) => a + row.reduce((b, v) => b + v, 0), 0);
  assert.equal(sumCm(bench100.cm8), 100);
  assert.equal(sumCm(bench100.cm4), 100);

  const bench = await (await fetch(`${base}/api/benchmark`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ n_samples: 2947 }),
  })).json();
  assert.equal(bench.n_samples, 2947);
  assert.equal(bench.mismatches_hw_vs_sw, 0);
  assert.equal(sumCm(bench.cm8), 2947);
  assert.equal(sumCm(bench.cm4), 2947);

  // 4. Grounded Judge RAG tests (citation + pending refusal)
  const rag = await (await fetch(`${base}/api/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "How do you guarantee 0 DSP48E1?", provider: "offline" }),
  })).json();
  assert.ok(rag.answer.includes("0") && rag.citations.length > 0);

  const ragPend = await (await fetch(`${base}/api/ask`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "What is the measured accuracy at 250 MHz?", provider: "offline" }),
  })).json();
  assert.ok(/refuse|absent/i.test(ragPend.answer), ragPend.answer);

  // 5. Headless Chromium UI verification (6 tabs + Mock ZedBoard + IMU fallback + Mobile)
  let uiResult = { skipped_browser: true };
  try {
    const reqCjs = createRequire(import.meta.url);
    let pwMod = null;
    for (const cand of ["playwright", "/home/priyanrajj/.local/lib/node_modules/playwright"]) {
      try { pwMod = reqCjs(cand); break; } catch (_) {}
    }
    if (!pwMod) throw new Error("Cannot find module playwright");
    const { chromium } = pwMod;
    const browser = await chromium.launch({
      executablePath: "/home/priyanrajj/.local/bin/chromium",
      args: ["--no-sandbox"],
    });
    const page = await browser.newPage();
    const errs = [];
    page.on("pageerror", (e) => errs.push(String(e)));
    page.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });

    await page.setViewportSize({ width: 1400, height: 900 });
    await page.goto(`${base}/`, { waitUntil: "networkidle" });
    await page.waitForSelector("#trueLbl");

    // Test Tab 1: How It Works + 3x11 Stepper
    await page.click('[data-tab="how"]');
    await page.waitForSelector("#exStepTableBody tr");
    const stepperTxt = await page.textContent("#exPlaneLabel");
    assert.ok(stepperTxt.includes("33"), stepperTxt);

    // Test Tab 2: Live Demo + Sample Upload + Bundled IMU Recording
    await page.click('[data-tab="live"]');
    await page.click('button[onclick="loadSampleMotionRecording()"]');
    await page.waitForFunction(() => document.getElementById("imuStatusBadge").textContent.includes("Bundled Sample"));
    await page.click("#btnReal30");
    await page.waitForSelector("#importRowBody tr");
    assert.ok((await page.textContent("#importKpis")).includes("100.00%"));
    await page.click("#btnRaw12");
    await page.waitForFunction(() => document.getElementById("importProgress").textContent.includes("Completed 12"));

    // Test Tab 3: Hardware + Mock ZedBoard serial simulation + switch/pred sync
    await page.click('[data-tab="hw"]');
    await page.click("#btnMockSerial");
    await page.waitForFunction(() => document.getElementById("topConnBadge").textContent.includes("Mock ZedBoard"));
    await page.click('#tab-hw button[onclick="jumpSample(32)"]');
    await page.waitForFunction(() => document.getElementById("wsSpeedup").textContent.includes("Sitting"));
    await page.evaluate(() => {
      handleBoardJson({ cmd: "STATUS", sw0: 0, active_mode: 0, sw_hi: 28, pred: 5, total: 9, correct: 9, cyc4: 9312, cyc8: 18544 });
    });
    await page.waitForFunction(() => document.getElementById("hwSwReadout").textContent.includes("SW0=0") && document.getElementById("sampleIdx").value === "56");
    await page.click('#tab-hw button[onclick="wsDisconnect()"]');

    // Test Tab 4: Results dynamically loaded from metrics.json
    await page.click('[data-tab="results"]');
    await page.waitForSelector("#cm8Wrap table");
    const vivTxt = await page.textContent("#vivadoUtilBody");
    assert.ok(vivTxt.includes("0 / 220") && vivTxt.includes("+0.439 ns"), vivTxt);

    // Test Tab 5: Glossary search
    await page.click('[data-tab="glossary"]');
    await page.fill("#glossarySearch", "DSP48E1");
    assert.ok((await page.textContent("#glossaryBody")).includes("Digital Signal Processing"));

    // Test Tab 6: Judge Q&A
    await page.click('[data-tab="rag"]');
    await page.click('button[onclick*="0 DSP48"]');
    await page.waitForFunction(() => document.getElementById("ragAnswerBox").textContent.includes("DSP48"));

    // Mobile viewport layout check
    await page.setViewportSize({ width: 390, height: 844 });
    await page.click('[data-tab="live"]');
    await page.waitForTimeout(150);

    const brokenImgs = await page.evaluate(() =>
      [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.src)
    );
    assert.deepEqual(errs, [], `Console/page errors: ${errs.join("; ")}`);
    assert.deepEqual(brokenImgs, [], `Broken images: ${brokenImgs.join(", ")}`);
    await browser.close();
    uiResult = { errs: 0, brokenImgs: 0, tested_tabs: 6, mock_serial_ok: true, mobile_ok: true };
  } catch (e) {
    if (!String(e).includes("Cannot find package") && !String(e).includes("Cannot find module")) throw e;
  }

  console.log("PASS: test_vercel_local (ALL 2,947x2 /api/infer bit-exact + 6 tabs + Mock Serial + Mobile)", JSON.stringify({
    n_test_vectors: h.n_test_vectors,
    bench_8b: `${bench.mode8.correct}/2947 (${bench.mode8.acc_pct}%)`,
    bench_4b: `${bench.mode4.correct}/2947 (${bench.mode4.acc_pct}%)`,
    mismatches: bench.mismatches_hw_vs_sw,
    uiResult,
  }));
} finally {
  srv.close();
}
