import { readFileSync } from "node:fs";
import { MODEL_PACK } from "../lib/ps4_engine.mjs";

const KB = JSON.parse(readFileSync(new URL("../kb_index.json", import.meta.url), "utf8"));

export async function GET() {
  return Response.json({
    ok: true,
    chunks: KB.docs.length,
    n_test_vectors: MODEL_PACK.n_test,
    n_features: MODEL_PACK.n_features,
    runtime: "vercel-nodejs",
    webserial_ready: true,
  });
}
