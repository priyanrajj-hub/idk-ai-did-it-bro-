/**
 * Local end-to-end verification harness for the Vercel deployment (`judge_rag/`).
 * Spins up an HTTP server dispatching `/api/*.mjs` using Web Fetch Request/Response
 * and serving `public/` static files + assets, then tests all endpoints and clicks
 * through every tab in headless Chromium if Playwright is available.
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
const PUB = path.join(HERE, "public");

const MIME = {
  ".html": "text/html; charset=utf-8",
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
  const h = await (await fetch(`${base}/api/health`)).json();
  assert.equal(h.ok, true);
  assert.equal(h.n_test_vectors, 2947);

  const inf = await (await fetch(`${base}/api/infer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ idx: 55, mode: "both", trace_feature: 5, trace_neuron: 2 }),
  })).json();
  assert.equal(inf.results["8b"].cycles, 18544);
  assert.equal(inf.results["4b"].cycles, 9312);
  assert.equal(inf.results["8b"].hw_vs_sw_exact, true);
  assert.equal(inf.results["4b"].hw_vs_sw_exact, true);
  assert.equal(inf.speedup_8b_to_4b, 1.991);

  const bench = await (await fetch(`${base}/api/benchmark`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ n_samples: 2947 }),
  })).json();
  assert.equal(bench.n_samples, 2947);
  assert.equal(bench.mismatches_hw_vs_sw, 0);
  assert.equal(bench.mode8.correct, 2796);
  assert.equal(bench.mode4.correct, 2806);

  const rag = await (await fetch(`${base}/api/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question: "How do you guarantee 0 DSP48E1?", provider: "offline" }),
  })).json();
  assert.ok(rag.answer.length > 20 && rag.citations.length > 0);

  let uiResult = { skipped_browser: true };
  try {
    const reqCjs = createRequire(import.meta.url);
    const { chromium } = reqCjs("playwright");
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
    await page.waitForSelector("#flowStrip");
    await page.click('[data-tab="live"]');
    await page.waitForSelector("#trueLbl");
    await page.click("#btnReal30");
    await page.waitForSelector("#importRowBody tr");
    const impTxt1 = await page.textContent("#importKpis");
    assert.ok(impTxt1.includes("100.00%"), impTxt1);
    await page.click("#btnRaw12");
    await page.waitForTimeout(350);
    const impTxt2 = await page.textContent("#importKpis");
    assert.ok(impTxt2.includes("83.33%"), impTxt2);
    await page.click('[data-tab="swhw"]');
    await page.waitForTimeout(200);
    await page.click('[data-tab="bench"]');
    await page.selectOption("#benchN", "2947");
    await page.click("#tab-bench button.primary");
    await page.waitForSelector("#cm8Wrap table");
    const benchTxt = await page.textContent("#benchSummary");
    assert.ok(benchTxt.includes("94.88%") && benchTxt.includes("95.22%"), benchTxt);

    await page.click('[data-tab="rag"]');
    await page.fill("#q", "What runs on ARM PS vs PL?");
    await page.selectOption("#prov", "offline");
    await page.click("#tab-rag button.primary");
    await page.waitForTimeout(400);
    const ansTxt = await page.textContent("#ans");
    assert.ok(ansTxt.length > 20);

    const brokenImgs = await page.evaluate(() =>
      [...document.images].filter((i) => !i.complete || i.naturalWidth === 0).map((i) => i.src)
    );
    assert.deepEqual(errs, [], `Console/page errors: ${errs.join("; ")}`);
    assert.deepEqual(brokenImgs, [], `Broken images: ${brokenImgs.join(", ")}`);
    await browser.close();
    uiResult = { errs: 0, brokenImgs: 0, tested_tabs: 5 };
  } catch (e) {
    if (!String(e).includes("Cannot find package")) throw e;
  }

  console.log("PASS: test_vercel_local", JSON.stringify({
    n_test_vectors: h.n_test_vectors,
    bench_8b: `${bench.mode8.correct}/2947 (${bench.mode8.acc_pct}%)`,
    bench_4b: `${bench.mode4.correct}/2947 (${bench.mode4.acc_pct}%)`,
    mismatches: bench.mismatches_hw_vs_sw,
    uiResult,
  }));
} finally {
  srv.close();
}
