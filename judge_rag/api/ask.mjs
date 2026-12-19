import { existsSync, readFileSync } from "node:fs";

const KB = JSON.parse(readFileSync(new URL("../kb_index.json", import.meta.url), "utf8"));

function loadMetrics() {
  const candidates = [
    new URL("../public/data/metrics.json", import.meta.url),
    new URL("../data/metrics.json", import.meta.url),
  ];
  for (const url of candidates) {
    if (existsSync(url)) {
      return JSON.parse(readFileSync(url, "utf8"));
    }
  }
  throw new Error("metrics.json not found under public/data/metrics.json or data/metrics.json");
}

const STOPWORDS = new Set([
  "the", "and", "for", "with", "that", "this", "from", "into", "are", "was",
  "were", "will", "not", "all", "can", "use", "only", "when", "then", "also",
  "have", "has", "each", "both", "one", "per", "via", "using", "our", "your",
  "how", "why", "what", "does", "you", "tell", "about", "explain", "is", "in",
  "on", "of", "to", "a", "an", "be", "or", "as", "by", "at",
]);

const EXPANSIONS = {
  dsp: ["dsp48", "dsp48e1", "use_dsp", "multiplier"],
  "4b": ["w4a4", "9312", "speedup", "sw0", "planes"],
  "8b": ["w8a8", "18544", "planes"],
  "2x": ["1.991x", "18544", "9312", "ratio"],
  dma: ["axi_dma", "tvalid", "tready", "564", "hp0", "cache"],
  arm: ["ps", "cortex", "xtime_gettimer", "baseline", "uart", "pending"],
  team: ["priyanraj", "mahadevan", "cce25020", "cce25004", "workstream"],
  member: ["priyanraj", "mahadevan", "cce25020", "cce25004"],
  vivado: ["wns", "lut", "bram", "timing", "fmax"],
  timing: ["wns", "fmax", "pipeline", "slack"],
  argmax: ["post_proc_argmax", "tie", "logit", "class"],
  acc: ["26", "overflow", "signed"],
  accumulator: ["26", "overflow", "signed"],
  bram: ["ramb36", "ramb18", "140", "17.14"],
  imu: ["128x6", "mae", "calibrator", "accelerometer", "gyroscope"],
  phone: ["128x6", "imu", "devicemotion", "software"],
  mac: ["ooc", "lut-mac", "dsp-mac", "bit-serial"],
  glossary: ["full", "form", "definition"],
};

function tokenize(text) {
  const toks = text.toLowerCase().match(/[a-z0-9_]+/g) || [];
  return toks.filter((t) => t.length > 1 && !STOPWORDS.has(t));
}

function retrieve(query, topK = 5) {
  const qToks = tokenize(query);
  const expanded = [...qToks];
  for (const t of qToks) {
    if (EXPANSIONS[t]) expanded.push(...EXPANSIONS[t]);
  }
  const k1 = 1.4;
  const b = 0.65;
  const scored = [];
  for (const doc of KB.docs) {
    let score = 0;
    const dl = Math.max(1, doc.len);
    for (const t of expanded) {
      const f = doc.tf[t];
      if (f) {
        const idf = KB.idf[t] ?? 0.5;
        score += (idf * (f * (k1 + 1.0))) / (f + k1 * (1.0 - b + (b * dl) / KB.avg_dl));
      }
    }
    if (
      doc.path.startsWith("REVIEW 1 PPT/") ||
      ["docs/QA_CHEATSHEET.md", "docs/ARCHITECTURE.md", "docs/08_RESULTS_AND_BENCHMARKS.md", "docs/09_JUDGE_QA.md", "reports/BENCHMARKS.md"].includes(doc.path)
    ) {
      score *= 1.25;
    }
    if (score > 0) scored.push([score, doc]);
  }
  scored.sort((x, y) => y[0] - x[0]);
  const picked = [];
  const perFile = {};
  for (const [sc, d] of scored) {
    if ((perFile[d.path] || 0) >= 2) continue;
    perFile[d.path] = (perFile[d.path] || 0) + 1;
    picked.push({ ...d, score: Math.round(sc * 100) / 100 });
    if (picked.length >= topK) break;
  }
  return picked;
}

function buildMetricsSnapshot(m) {
  const fi = m.implementation?.full_impl || {};
  const ut = fi.util || {};
  const tm = fi.timing || {};
  const pw = fi.power || {};
  const yo = m.implementation?.yosys?.ps4_bitserial_top || {};
  const mac = m.mac_vs_bitserial || {};
  const acc = m.accuracy || {};
  const cyc = m.cycles || {};
  const ap = m.accumulator_proof || {};
  const imu = m.imu_128x6_validation || {};
  const arm = m.arm_vs_pl || {};
  const hil = m.hil || {};

  return [
    `VERIFIED METRICS SNAPSHOT FROM public/data/metrics.json (generated_at: ${m.generated_at}):`,
    `- Project: ${m.project?.title} (${m.project?.subtitle}) | Board: ${m.project?.board} (${m.project?.part}) @ ${m.project?.clock_mhz} MHz | Team: ${(m.project?.team || []).join(", ")}`,
    `- Workload: ${m.project?.dataset} (${m.project?.topology}), ${m.project?.n_train} train / ${m.project?.n_test} test vectors, P=${m.project?.pe_count} parallel PEs, ${m.project?.rx_beats} AXI-Stream RX beats (${m.project?.rx_bytes} bytes).`,
    `- Accuracy (source: ${acc.source_file}, measured_on: ${acc.measured_on}): Float32=${acc.float32_pct}%, W8A8=${acc.w8a8_pct}% (${acc.w8a8_correct}/${acc.n_test}), W4A4=${acc.w4a4_pct}% (${acc.w4a4_correct}/${acc.n_test}), mismatches=${acc.mismatches}.`,
    `- Latency & Cycles (source: ${cyc.source_file}, measured_on: ${cyc.measured_on}): 8-bit=${cyc.cycles_8b} cycles (${cyc.us_8b} us @ ${m.project?.clock_mhz} MHz), 4-bit=${cyc.cycles_4b} cycles (${cyc.us_4b} us @ ${m.project?.clock_mhz} MHz), 8b->4b speedup=${cyc.speedup_8b_to_4b}x (exact ratio ${cyc.ratio_8b_over_4b}x). Formula: ${cyc.exact_rtl_formula}.`,
    `- Accumulator Proof: ${ap.acc_width_bits}-bit signed [${ap.signed_range?.[0]}, ${ap.signed_range?.[1]}], worst-case MAC=${ap.worst_case_mac_561x8bx8b}, observed max abs acc1_8b=${ap.observed_max_abs_acc1_8b}, acc2_8b=${ap.observed_max_abs_acc2_8b}.`,
    `- Vivado Post-Impl (source: ${m.implementation?.source_file}, measured_on: ${m.implementation?.measured_on}): LUT=${ut.LUT?.used}/${ut.LUT?.available} (${ut.LUT?.pct}%), FF=${ut.FF?.used}/${ut.FF?.available} (${ut.FF?.pct}%), BRAM36=${ut.BRAM36?.used}/${ut.BRAM36?.available} (${ut.BRAM36?.pct}%), DSP48=${ut.DSP48?.used}/${ut.DSP48?.available} (${ut.DSP48?.pct}%), Latches=${fi.latches ?? 0}, WNS=+${tm.wns_ns} ns, TNS=${tm.tns_ns} ns, WHS=+${tm.whs_ns} ns, Fmax=${tm.fmax_mhz} MHz, Total Power=${pw.total_w} W (Dynamic=${pw.dynamic_w} W, Static=${pw.static_w} W, PS7=${pw.ps7_w} W).`,
    `- Yosys Standalone Top: LUT=${yo.LUT}, FF=${yo.FF}, BRAM36=${yo.BRAM36}, BRAM18=${yo.BRAM18}, DSP48E1=${yo.DSP48E1}, LATCH=${yo.LATCH}.`,
    `- Vivado OOC P=16 Comparison (source: ${mac.source_file}, measured_on: ${mac.measured_on}): Bit-Serial PE16=${mac.pe16_bitserial?.util?.LUT?.used} LUTs / ${mac.pe16_bitserial?.util?.FF?.used} FFs / ${mac.pe16_bitserial?.util?.DSP48?.used} DSP / ${mac.pe16_bitserial?.power?.dynamic_w} W dyn / ${mac.pe16_bitserial?.timing?.fmax_mhz} MHz vs LUT-MAC=${mac.pe16_mac_lut?.util?.LUT?.used} LUTs (${mac.ratios?.lut_mac_over_bitserial}x) / ${mac.pe16_mac_lut?.power?.dynamic_w} W (${mac.ratios?.dyn_power_mac_lut_over_bitserial}x) vs DSP-MAC=${mac.pe16_mac_dsp?.util?.LUT?.used} LUTs / ${mac.pe16_mac_dsp?.util?.DSP48?.used} DSP / ${mac.pe16_mac_dsp?.power?.dynamic_w} W.`,
    `- Software-side Phone Motion 128x6 -> 561 Validation (source: ${imu.source_file}, measured_on: ${imu.measured_on}): n_windows=${imu.n_windows}, MAE=${imu.mae}, RMSE=${imu.rmse}, p95_abs_err=${imu.p95_abs_err}, max_abs_err=${imu.max_abs_err}. (${imu.software_only_note})`,
    `- Physical ZedBoard On-Board ARM vs PL & HIL: arm_vs_pl.status=${arm.status}, arm_8b_us=${arm.arm_8b_us}, arm_4b_us=${arm.arm_4b_us}, speedup_8b=${arm.speedup_8b}, speedup_4b=${arm.speedup_4b}, hil.status=${hil.status}, hil.mode=${hil.mode}. NOTE: Any field marked "pending" has NOT been measured on physical hardware yet.`,
  ].join("\n");
}

function detectAbsentOrPendingProbe(question, metrics) {
  const q = question.toLowerCase();

  // Probe 1: Physical ZedBoard ARM vs PL live board measurements while still pending
  const asksBoardArm =
    /\b(arm|cortex|zedboard|on-?board|physical|uart|hil)\b/.test(q) &&
    /\b(speedup|latency|time|timing|us|ms|microsecond|millisecond|measured|benchmark|power|fps)\b/.test(q);
  if (asksBoardArm && metrics.arm_vs_pl?.status === "pending") {
    return {
      kind: "pending_board",
      reason:
        `Physical ZedBoard on-board ARM Cortex-A9 vs. PL latency and speedup are currently "${metrics.arm_vs_pl.status}" in public/data/metrics.json (${metrics.arm_vs_pl.note}). I refuse to invent or estimate unmeasured on-board ARM numbers.`,
    };
  }

  // Probe 2: Datasets, devices, clock rates, or metrics absent from metrics.json
  const absentTopics = [
    /\b(imagenet|cifar|mnist|fashion-mnist|coco|squad|glue|resnet|vgg|mobilenet|yolo|transformer|bert|gpt|llm)\b/i,
    /\b(gpu|cuda|tensorrt|tpu|jetson|raspberry\s*pi|stm32|esp32|asic|7nm|5nm|28nm)\b/i,
    /\b(battery|mah|watt-?hour|joule|temperature|celsius|thermal\s*camera|mhz)\b/i,
  ];
  // Check explicit unmeasured clock rate like 150 MHz / 200 MHz / 250 MHz / 500 MHz
  const mhzMatch = q.match(/\b(\d+(?:\.\d+)?)\s*mhz\b/i);
  const knownMhz = new Set([
    String(metrics.project?.clock_mhz),
    String(Math.trunc(Number(metrics.project?.clock_mhz || 100))),
    String(metrics.implementation?.full_impl?.timing?.fmax_mhz),
    String(metrics.mac_vs_bitserial?.pe16_bitserial?.timing?.fmax_mhz),
    String(metrics.mac_vs_bitserial?.pe16_mac_lut?.timing?.fmax_mhz),
  ]);
  if (mhzMatch && !knownMhz.has(mhzMatch[1])) {
    return {
      kind: "absent_freq",
      reason:
        `No measurements exist at ${mhzMatch[1]} MHz in public/data/metrics.json (only target ${metrics.project?.clock_mhz} MHz and post-impl Fmax ${metrics.implementation?.full_impl?.timing?.fmax_mhz} MHz are recorded). I refuse to invent or extrapolate metrics for ${mhzMatch[1]} MHz.`,
    };
  }

  for (const pat of absentTopics) {
    if (pat.test(q) && !q.includes("uci har") && !q.includes("100 mhz") && !q.includes("fmax")) {
      const m = q.match(pat)?.[0] || "that configuration";
      if (m.toLowerCase() !== "mhz") {
        return {
          kind: "absent_topic",
          reason:
            `Metrics for "${m}" are absent from public/data/metrics.json and kb_index.json, so I refuse to invent or estimate numbers for it. Verified scope in public/data/metrics.json covers only ${metrics.project?.dataset} (${metrics.project?.topology}, N=${metrics.project?.n_test}) on ${metrics.project?.board} (${metrics.project?.part}) @ ${metrics.project?.clock_mhz} MHz.`,
        };
      }
    }
  }

  return null;
}

function buildPrompts(question, chunks, mode, metrics, snapshot) {
  const style =
    mode === "fast"
      ? "Answer in 3-5 crisp plain-English bullets (max ~120 words)."
      : "Give a thorough plain-English engineering answer (max ~240 words) with exact module names, equations, and trade-offs.";

  const system =
    "You are the grounded technical spokesperson for Team PS 4 (PRIYANRAJ J - CCE25020, MAHADEVAN MS - CCE25004) at the Zed Rush FPGA Hackathon.\n" +
    "STRICT GROUNDING RULES:\n" +
    "1. Use ONLY exact numbers present in VERIFIED METRICS SNAPSHOT (public/data/metrics.json) or RETRIEVED CONTEXT (kb_index.json). NEVER invent, estimate, extrapolate, or state any number absent from metrics.json.\n" +
    "2. If asked for any metric that is marked 'pending' (such as physical ZedBoard on-board ARM vs PL timing/speedup) or absent from metrics.json (e.g., different clock frequencies, different datasets, battery hours, etc.), you MUST explicitly REFUSE to invent a number, state that it is 'pending' or absent from public/data/metrics.json, and share only relevant verified values from metrics.json.\n" +
    "3. Write clean plain text/Markdown (no LaTeX $...$ math delimiters) and expand acronyms on first use.\n" +
    `4. ${style} Always cite exact file paths including public/data/metrics.json at the end.`;

  const ctxParts = chunks.map((c) => `[${c.path} | ${c.title}]\n${c.text.slice(0, 1000)}`);
  const user = `${snapshot}\n\nRETRIEVED CONTEXT (kb_index.json):\n${ctxParts.join("\n---\n")}\n\nJUDGE QUESTION: ${question}`;
  return { system, user };
}

function validateGroundedNumbers(answerText, snapshot, chunks) {
  // Check numeric tokens with measurement units or percentages so an LLM cannot sneak ungrounded metrics
  const corpus = `${snapshot}\n${chunks.map((c) => c.text).join("\n")}`;
  const matches = answerText.match(/\b\d[\d,]*(?:\.\d+)?(?=\s*(?:%|ns\b|us\b|ms\b|mhz\b|w\b|lut|ff|dsp|bram|cycles?\b|cyc\b))/gi) || [];
  const missing = [];
  for (const raw of matches) {
    const clean = raw.replace(/,/g, "");
    if (!corpus.includes(raw) && !corpus.includes(clean)) {
      missing.push(raw);
    }
  }
  return missing;
}

function offlineAnswer(question, chunks, metrics) {
  const q = question.toLowerCase();
  const fi = metrics.implementation?.full_impl || {};
  const ut = fi.util || {};
  const tm = fi.timing || {};
  const pw = fi.power || {};
  const cyc = metrics.cycles || {};
  const acc = metrics.accuracy || {};
  const mac = metrics.mac_vs_bitserial || {};
  const ap = metrics.accumulator_proof || {};
  const imu = metrics.imu_128x6_validation || {};
  const arm = metrics.arm_vs_pl || {};

  const probe = detectAbsentOrPendingProbe(question, metrics);
  const lines = [];

  if (probe) {
    lines.push(probe.reason);
    if (probe.kind === "pending_board") {
      lines.push(
        `- **Verified PL Simulation (` + `${cyc.source_file}` + `):** 8-bit W8A8 = ${cyc.cycles_8b} cycles (${cyc.us_8b} us @ ${metrics.project?.clock_mhz} MHz); 4-bit W4A4 = ${cyc.cycles_4b} cycles (${cyc.us_4b} us); speedup = ${cyc.speedup_8b_to_4b}x.`
      );
      lines.push(
        `- **Verified Post-Implementation (` + `${metrics.implementation?.source_file}` + `):** DSP48E1 = ${ut.DSP48?.used}/${ut.DSP48?.available}, WNS = +${tm.wns_ns} ns (Fmax = ${tm.fmax_mhz} MHz), Total Power = ${pw.total_w} W.`
      );
    }
    lines.push(`- **Citation:** \`public/data/metrics.json\` (generated \`${metrics.generated_at}\`)`);
    return lines.join("\n");
  }

  // Topic-matched facts strictly read from metrics.json
  if (/\b(dsp|dsp48|dsp48e1|multiplier|zero|\*|mac-free)\b/.test(q)) {
    lines.push(
      `- **Zero DSP48E1 & Zero Multipliers (\`public/data/metrics.json\` -> \`${metrics.implementation?.source_file}\`):** Full SoC uses **${ut.DSP48?.used}/${ut.DSP48?.available} DSP48E1** (${ut.DSP48?.pct}%) and **${fi.latches ?? 0} latches**; Yosys standalone reports **${metrics.implementation?.yosys?.ps4_bitserial_top?.DSP48E1} DSP48E1**.`
    );
  }
  if (/\b(lut|ff|bram|resource|util|area|power|timing|wns|tns|whs|fmax|vivado|yosys)\b/.test(q)) {
    lines.push(
      `- **Implementation & Timing (\`public/data/metrics.json\` -> \`${metrics.implementation?.source_file}\`):** ${ut.LUT?.used}/${ut.LUT?.available} LUTs (${ut.LUT?.pct}%), ${ut.FF?.used}/${ut.FF?.available} FFs (${ut.FF?.pct}%), ${ut.BRAM36?.used}/${ut.BRAM36?.available} BRAM36 (${ut.BRAM36?.pct}%), WNS = **+${tm.wns_ns} ns** (TNS = ${tm.tns_ns} ns, Fmax = **${tm.fmax_mhz} MHz**), Total Power = **${pw.total_w} W** (Dynamic ${pw.dynamic_w} W).`
    );
  }
  if (/\b(mac|ooc|compare|comparison|parallel)\b/.test(q)) {
    lines.push(
      `- **16-PE Bit-Serial vs. Parallel MAC (\`public/data/metrics.json\` -> \`${mac.source_file}\`):** Bit-Serial PE16 = ${mac.pe16_bitserial?.util?.LUT?.used} LUTs / 0 DSP / ${mac.pe16_bitserial?.power?.dynamic_w} W dyn vs LUT-MAC = ${mac.pe16_mac_lut?.util?.LUT?.used} LUTs (${mac.ratios?.lut_mac_over_bitserial}x larger) / ${mac.pe16_mac_lut?.power?.dynamic_w} W (${mac.ratios?.dyn_power_mac_lut_over_bitserial}x higher) vs DSP-MAC = ${mac.pe16_mac_dsp?.util?.DSP48?.used} DSP48E1.`
    );
  }
  if (/\b(4b|8b|w4a4|w8a8|accuracy|speedup|cycle|latency|sw0|precision|2x)\b/.test(q)) {
    lines.push(
      `- **Accuracy & Cycles (\`public/data/metrics.json\` -> \`${acc.source_file}\`, \`${cyc.source_file}\`):** N=${acc.n_test} test vectors: Float32 = **${acc.float32_pct}%**, W8A8 = **${acc.w8a8_pct}%** (${acc.w8a8_correct}/${acc.n_test} @ ${cyc.cycles_8b} cyc / ${cyc.us_8b} us), W4A4 = **${acc.w4a4_pct}%** (${acc.w4a4_correct}/${acc.n_test} @ ${cyc.cycles_4b} cyc / ${cyc.us_4b} us), speedup = **${cyc.speedup_8b_to_4b}x**, mismatches = **${acc.mismatches}**.`
    );
  }
  if (/\b(acc|accumulator|overflow|26|headroom)\b/.test(q)) {
    lines.push(
      `- **Overflow-Free 26-bit Signed Accumulator (\`public/data/metrics.json\`):** Range [${ap.signed_range?.[0]}, ${ap.signed_range?.[1]}]; worst-case 561x128x128 = ${ap.worst_case_mac_561x8bx8b}; observed max abs acc1 (8b) = ${ap.observed_max_abs_acc1_8b}.`
    );
  }
  if (/\b(imu|phone|128|561|sensor|motion|mae|error)\b/.test(q)) {
    lines.push(
      `- **Phone Motion 128x6 -> 561 Validation (\`public/data/metrics.json\` -> \`${imu.source_file}\`):** ${imu.software_only_note}. Across N=${imu.n_windows} test windows: MAE = **${imu.mae}**, RMSE = **${imu.rmse}**, p95 = ${imu.p95_abs_err}, max abs error = **${imu.max_abs_err}**.`
    );
  }
  if (/\b(arm|zedboard|board|hil|uart)\b/.test(q)) {
    lines.push(
      `- **On-Board ARM vs. PL Status (\`public/data/metrics.json\`):** \`arm_vs_pl.status = "${arm.status}"\` (${arm.note}).`
    );
  }

  // If neither metrics topics nor KB chunks match meaningfully, refuse rather than guessing
  if (!lines.length && !chunks.length) {
    return (
      `I cannot answer that with unverified figures because no matching metric exists in \`public/data/metrics.json\` or \`kb_index.json\`. ` +
      `Verified metrics in \`public/data/metrics.json\` (generated \`${metrics.generated_at}\`) cover ${metrics.project?.dataset} on ${metrics.project?.board}.`
    );
  }

  for (const c of chunks.slice(0, 3)) {
    const snippet = c.text
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter((l) => l && !l.startsWith("#"))
      .slice(0, 3)
      .join(" ")
      .slice(0, 260);
    if (snippet) lines.push(`- **${c.title}** (\`${c.path}\`): ${snippet}`);
  }

  lines.push(`- **Grounded Sources:** \`public/data/metrics.json\` (generated \`${metrics.generated_at}\`) + \`kb_index.json\``);
  return lines.join("\n");
}

async function callGemini(system, user, key) {
  const body = JSON.stringify({
    systemInstruction: { parts: [{ text: system }] },
    contents: [{ role: "user", parts: [{ text: user }] }],
    generationConfig: { temperature: 0.05, maxOutputTokens: 420 },
  });
  const models = ["gemini-2.5-flash-lite", "gemini-flash-lite-latest", "gemini-2.5-flash", "gemini-flash-latest"];
  let lastErr = null;
  for (const mdl of models) {
    try {
      const resp = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/${mdl}:generateContent`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-goog-api-key": key },
          body,
          signal: AbortSignal.timeout(8000),
        }
      );
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      return data.candidates[0].content.parts[0].text.trim();
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error("Gemini failed");
}

async function callOpenAI(system, user, key) {
  const resp = await fetch("https://api.openai.com/v1/chat/completions", {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${key}` },
    body: JSON.stringify({
      model: "gpt-4o-mini",
      messages: [
        { role: "system", content: system },
        { role: "user", content: user },
      ],
      temperature: 0.05,
      max_tokens: 360,
    }),
    signal: AbortSignal.timeout(8000),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return data.choices[0].message.content.trim();
}

export async function POST(request) {
  try {
    const reqBody = await request.json();
    const question = String(reqBody?.question || "").trim();
    const mode = String(reqBody?.mode || "fast");
    const provider = String(reqBody?.provider || "auto");
    if (!question) {
      return Response.json({ error: "Missing question" }, { status: 400 });
    }

    const metrics = loadMetrics();
    const snapshot = buildMetricsSnapshot(metrics);
    const t0 = performance.now();
    const chunks = retrieve(question, 5);
    const tRet = performance.now() - t0;

    let answer = "";
    let usedProvider = "Local Offline Verified KB";
    const errors = [];

    // Enforce deterministic refusal on unmeasured/absent probes before calling external LLMs
    const probe = detectAbsentOrPendingProbe(question, metrics);
    if (probe) {
      answer = offlineAnswer(question, chunks, metrics);
      usedProvider = "Strict Metrics Guard (metrics.json)";
    } else if (provider !== "offline") {
      const { system, user } = buildPrompts(question, chunks, mode, metrics, snapshot);
      const gemKey = process.env.GEMINI_API_KEY || "";
      const oaiKey = process.env.OPENAI_API_KEY || "";
      const order = provider === "openai" ? ["openai", "gemini"] : ["gemini", "openai"];

      for (const p of order) {
        if (p === "gemini" && gemKey) {
          try {
            const cand = await callGemini(system, user, gemKey);
            const ungrounded = validateGroundedNumbers(cand, snapshot, chunks);
            if (ungrounded.length) {
              errors.push(`Gemini ungrounded numbers rejected: ${ungrounded.join(", ")}`);
            } else {
              answer = cand;
              usedProvider = "Gemini Flash-Lite (Grounded)";
              break;
            }
          } catch (err) {
            errors.push(`Gemini: ${err?.message || "err"}`);
          }
        } else if (p === "openai" && oaiKey) {
          try {
            const cand = await callOpenAI(system, user, oaiKey);
            const ungrounded = validateGroundedNumbers(cand, snapshot, chunks);
            if (ungrounded.length) {
              errors.push(`OpenAI ungrounded numbers rejected: ${ungrounded.join(", ")}`);
            } else {
              answer = cand;
              usedProvider = "OpenAI gpt-4o-mini (Grounded)";
              break;
            }
          } catch (err) {
            errors.push(`OpenAI: ${err?.message || "err"}`);
          }
        }
      }
    }

    if (!answer) answer = offlineAnswer(question, chunks, metrics);
    const totalMs = performance.now() - t0;

    const citations = [
      {
        path: "public/data/metrics.json",
        title: `Verified Project Metrics Snapshot (${metrics.generated_at})`,
        score: 99.0,
        excerpt: snapshot.slice(0, 320),
      },
      ...chunks.map((c) => ({
        path: c.path,
        title: c.title,
        score: c.score,
        excerpt: c.text.slice(0, 320),
      })),
    ];

    return Response.json({
      question,
      answer,
      provider: usedProvider,
      retrieval_ms: Math.round(tRet * 100) / 100,
      total_ms: Math.round(totalMs * 10) / 10,
      metrics_generated_at: metrics.generated_at,
      fallback_notes: errors,
      citations,
    });
  } catch (err) {
    console.error("api/ask unhandled error:", err);
    return Response.json({ error: String(err?.message || err) }, { status: 500 });
  }
}
