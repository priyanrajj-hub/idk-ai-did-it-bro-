import { redactSecrets } from "./ask.mjs";

const MAX_B64_LEN = 5_500_000; // ~4 MB raw audio cap

function cleanTranscript(raw) {
  return String(raw || "")
    .replace(/^["'`]+|["'`]+$/g, "")
    .replace(/\s+/g, " ")
    .trim();
}

async function transcribeWithGemini(audioB64, mimeType, lang, key) {
  const cleanMime = String(mimeType || "audio/webm").split(";")[0].trim() || "audio/webm";
  const body = JSON.stringify({
    contents: [
      {
        role: "user",
        parts: [
          {
            text: `Transcribe the spoken English (${lang || "en-IN"}) audio verbatim into a single plain-text question about an FPGA/hardware hackathon project. Output ONLY the transcript text with no quotes, markdown, or commentary. If the audio is silent or unintelligible, output empty text.`,
          },
          {
            inline_data: {
              mime_type: cleanMime,
              data: audioB64,
            },
          },
        ],
      },
    ],
    generationConfig: { temperature: 0.0, maxOutputTokens: 200 },
  });

  const models = ["gemini-flash-lite-latest", "gemini-flash-latest"];
  let lastErr = null;
  for (const mdl of models) {
    try {
      const resp = await fetch(
        `https://generativelanguage.googleapis.com/v1beta/models/${mdl}:generateContent`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json", "x-goog-api-key": key },
          body,
          signal: AbortSignal.timeout(15000),
        }
      );
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const parts = data.candidates?.[0]?.content?.parts || [];
      const text = parts
        .filter((p) => !p.thought && typeof p.text === "string")
        .map((p) => p.text)
        .join(" ");
      return cleanTranscript(text);
    } catch (err) {
      lastErr = err;
    }
  }
  throw lastErr || new Error("Gemini transcription failed");
}

async function transcribeWithOpenAI(audioB64, mimeType, lang, key) {
  const cleanMime = String(mimeType || "audio/webm").split(";")[0].trim() || "audio/webm";
  const ext = cleanMime.includes("mp4") ? "mp4" : cleanMime.includes("ogg") ? "ogg" : cleanMime.includes("wav") ? "wav" : "webm";
  const bytes = Buffer.from(audioB64, "base64");
  const form = new FormData();
  form.append("file", new Blob([bytes], { type: cleanMime }), `voice.${ext}`);
  form.append("model", "whisper-1");
  form.append("language", String(lang || "en").slice(0, 2).toLowerCase() || "en");
  const resp = await fetch("https://api.openai.com/v1/audio/transcriptions", {
    method: "POST",
    headers: { Authorization: `Bearer ${key}` },
    body: form,
    signal: AbortSignal.timeout(15000),
  });
  if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
  const data = await resp.json();
  return cleanTranscript(data.text || "");
}

export async function POST(request) {
  try {
    const reqBody = await request.json();
    const audioB64 = String(reqBody?.audio_b64 || "").trim();
    const mimeType = String(reqBody?.mime_type || "audio/webm").trim();
    const lang = String(reqBody?.lang || "en-IN").trim();

    if (!audioB64 || audioB64.length < 200) {
      return Response.json({ error: "No audio captured." }, { status: 400 });
    }
    if (audioB64.length > MAX_B64_LEN) {
      return Response.json({ error: "Audio clip too large (keep questions under ~30 seconds)." }, { status: 413 });
    }

    const gemKey = process.env.GEMINI_API_KEY || "";
    const oaiKey = process.env.OPENAI_API_KEY || "";
    if (!gemKey && !oaiKey) {
      return Response.json(
        { error: "Server audio transcription is not configured; use Chrome/Edge Web Speech or type below." },
        { status: 503 }
      );
    }

    let transcript = "";
    let provider = "";
    const errors = [];

    if (gemKey) {
      try {
        transcript = await transcribeWithGemini(audioB64, mimeType, lang, gemKey);
        provider = "Gemini Audio STT";
      } catch (err) {
        errors.push(redactSecrets(`Gemini: ${err?.message || "err"}`).text);
      }
    }
    if (!transcript && oaiKey) {
      try {
        transcript = await transcribeWithOpenAI(audioB64, mimeType, lang, oaiKey);
        provider = "OpenAI Whisper STT";
      } catch (err) {
        errors.push(redactSecrets(`OpenAI: ${err?.message || "err"}`).text);
      }
    }

    const safe = redactSecrets(transcript).text;
    return Response.json({
      transcript: safe,
      provider: provider || "none",
      errors,
    });
  } catch (err) {
    return Response.json({ error: redactSecrets(String(err?.message || err)).text }, { status: 500 });
  }
}
