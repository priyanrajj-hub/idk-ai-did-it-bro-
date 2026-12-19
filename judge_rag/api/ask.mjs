import { readFileSync } from "node:fs";

const KB = JSON.parse(readFileSync(new URL("../kb_index.json", import.meta.url), "utf8"));

const STOPWORDS = new Set([
  "the", "and", "for", "with", "that", "this", "from", "into", "are", "was",
  "were", "will", "not", "all", "can", "use", "only", "when", "then", "also",
  "have", "has", "each", "both", "one", "per", "via", "using", "our", "your",
  "how", "why", "what", "does", "you", "tell", "about", "explain",
]);

const EXPANSIONS = {
  dsp: ["dsp48", "dsp48e1", "use_dsp", "multiplier"],
  "4b": ["w4a4", "9312", "speedup", "sw0", "planes"],
  "8b": ["w8a8", "18544", "94.88", "planes"],
  "2x": ["1.991x", "18544", "9312", "ratio"],
  dma: ["axi_dma", "tvalid", "tready", "564", "hp0", "cache"],
  arm: ["ps", "cortex", "xtime_gettimer", "baseline", "uart"],
  team: ["priyanraj", "mahadevan", "cce25020", "cce25004", "workstream"],
  member: ["priyanraj", "mahadevan", "cce25020", "cce25004"],
  vivado: ["wns", "0.439", "lut", "bram", "2883", "timing"],
  timing: ["wns", "0.439", "100", "fmax", "104.59", "pipeline"],
  argmax: ["post_proc_argmax", "tie", "logit", "class"],
  acc: ["26", "9191424", "overflow", "signed"],
  accumulator: ["26", "9191424", "overflow", "signed"],
  bram: ["ramb36", "ramb18", "140", "24", "17.14"],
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
      ["docs/QA_CHEATSHEET.md", "docs/ARCHITECTURE.md", "docs/partition_and_plan.md", "reports/BENCHMARKS.md"].includes(doc.path)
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

function buildPrompts(question, chunks, mode) {
  const style =
    mode === "fast"
      ? "Answer in 3-5 crisp bullets (max ~110 words) ready to speak aloud to Zed Rush Review 1 judges."
      : "Give a thorough engineering answer (max ~220 words) with exact module names, equations, metrics, and trade-offs.";

  const system =
    "You are the technical spokesperson for Team PS 4 (PRIYANRAJ J - CCE25020, MAHADEVAN MS - CCE25004) at the Zed Rush FPGA Hackathon.\n" +
    "Rules:\n" +
    "1. Rely ONLY on the Verified Snapshot and Retrieved Context below. Never invent unmeasured values.\n" +
    "2. If asked about on-board ARM vs PL ZedBoard timing/counts not yet captured on physical hardware, state honestly that on-board ARM/UART capture is pending board run while RTL/xsim cycles (18,544 vs 9,312) and Vivado post-impl timing (+0.439 ns, 0 DSP48) are already verified.\n" +
    "3. Write clean plain text/Markdown (no LaTeX $...$ math delimiters) so every bullet reads cleanly on screen.\n" +
    `4. ${style} Always mention the exact supporting file path(s) at the end.`;

  const ctxParts = chunks.map((c) => `[${c.path} | ${c.title}]\n${c.text.slice(0, 1000)}`);
  const user = `${KB.pinned_facts}\n\nRETRIEVED CONTEXT:\n${ctxParts.join("\n---\n")}\n\nJUDGE QUESTION: ${question}`;
  return { system, user };
}

async function callGemini(system, user, key) {
  const body = JSON.stringify({
    systemInstruction: { parts: [{ text: system }] },
    contents: [{ role: "user", parts: [{ text: user }] }],
    generationConfig: { temperature: 0.1, maxOutputTokens: 420 },
  });
  const models = ["gemini-3.5-flash-lite", "gemini-flash-lite-latest", "gemini-3.8-flash", "gemini-flash-latest"];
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
      temperature: 0.1,
      max_tokens: 350,
    }),
    signal: AbortSignal.timeout(8000),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return data.choices[0].message.content.trim();
}

function offlineAnswer(chunks) {
  if (!chunks.length) return `Local KB Instant Summary:\n${KB.pinned_facts}`;
  const bullets = chunks.slice(0, 3).map((c) => {
    const snippet = c.text
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter((l) => l && !l.startsWith("#"))
      .slice(0, 3)
      .join(" ")
      .slice(0, 280);
    return `- **${c.title}** (\`${c.path}\`): ${snippet}`;
  });
  return `Local KB Instant Summary (offline fallback):\n${bullets.join("\n")}`;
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

    const t0 = performance.now();
    const chunks = retrieve(question, 5);
    const tRet = performance.now() - t0;

    let answer = "";
    let usedProvider = "Local Offline KB";
    const errors = [];

    if (provider !== "offline") {
      const { system, user } = buildPrompts(question, chunks, mode);
      const gemKey = process.env.GEMINI_API_KEY || "";
      const oaiKey = process.env.OPENAI_API_KEY || "";
      const order = provider === "openai" ? ["openai", "gemini"] : ["gemini", "openai"];

      for (const p of order) {
        if (p === "gemini" && gemKey) {
          try {
            answer = await callGemini(system, user, gemKey);
            usedProvider = "Gemini Flash-Lite (Vercel)";
            break;
          } catch (err) {
            console.error("Gemini provider error:", err?.message || err);
            errors.push(`Gemini: ${err?.message || "err"}`);
          }
        } else if (p === "openai" && oaiKey) {
          try {
            answer = await callOpenAI(system, user, oaiKey);
            usedProvider = "OpenAI gpt-4o-mini (Vercel)";
            break;
          } catch (err) {
            console.error("OpenAI provider error:", err?.message || err);
            errors.push(`OpenAI: ${err?.message || "err"}`);
          }
        }
      }
    }

    if (!answer) answer = offlineAnswer(chunks);
    const totalMs = performance.now() - t0;

    return Response.json({
      question,
      answer,
      provider: usedProvider,
      retrieval_ms: Math.round(tRet * 100) / 100,
      total_ms: Math.round(totalMs * 10) / 10,
      fallback_notes: errors,
      citations: chunks.map((c) => ({
        path: c.path,
        title: c.title,
        score: c.score,
        excerpt: c.text.slice(0, 320),
      })),
    });
  } catch (err) {
    console.error("api/ask unhandled error:", err);
    return Response.json({ error: String(err?.message || err) }, { status: 500 });
  }
}
