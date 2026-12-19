import { runBatchBenchmark } from "../lib/ps4_engine.mjs";

export async function POST(request) {
  try {
    const req = await request.json().catch(() => ({}));
    const nSamples = Number(req?.n_samples ?? 300);
    return Response.json(runBatchBenchmark(Number.isFinite(nSamples) ? nSamples : 300));
  } catch (err) {
    return Response.json({ error: String(err?.message || err) }, { status: 500 });
  }
}
