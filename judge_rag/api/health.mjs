import { readFileSync } from "node:fs";

const KB = JSON.parse(readFileSync(new URL("../kb_index.json", import.meta.url), "utf8"));

export async function GET() {
  return Response.json({ ok: true, chunks: KB.docs.length, runtime: "vercel-nodejs" });
}
