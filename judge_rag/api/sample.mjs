import { getSampleData } from "../lib/ps4_engine.mjs";

export async function GET(request) {
  const url = new URL(request.url);
  const idx = Number(url.searchParams.get("idx") || "0");
  return Response.json(getSampleData(Number.isFinite(idx) ? idx : 0));
}
