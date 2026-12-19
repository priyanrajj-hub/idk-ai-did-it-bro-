import { evalImportedBatch } from "../lib/ps4_engine.mjs";

export async function POST(request) {
  try {
    const req = await request.json();
    const res = evalImportedBatch({
      rowsFloat: Array.isArray(req?.rows_float) ? req.rows_float : null,
      rowsX8: Array.isArray(req?.rows_x8) ? req.rows_x8 : null,
      rowsRawImu: Array.isArray(req?.rows_raw_imu) ? req.rows_raw_imu : null,
      labels: Array.isArray(req?.labels) ? req.labels : null,
    });
    return Response.json(res);
  } catch (err) {
    return Response.json({ error: String(err?.message || err) }, { status: 400 });
  }
}
