import {
  MODEL_PACK,
  getSampleData,
  inferBitSerialAndSW,
  quantizeFloatVectorTo4b,
  quantizeWithNoise8b,
} from "../lib/ps4_engine.mjs";

function seededNoise(idx, noiseStd, count) {
  if (!noiseStd || noiseStd <= 0) return null;
  // Deterministic Mulberry32 PRNG keyed on idx + noiseStd so repeated clicks are reproducible
  let seed = (Math.trunc(idx) + 1) * 2654435761 + Math.round(noiseStd * 10000);
  const out = new Array(count);
  const nextU = () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  for (let i = 0; i < count; i++) {
    const u1 = Math.max(1e-7, nextU());
    const u2 = nextU();
    const z = Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
    out[i] = z * noiseStd;
  }
  return out;
}

export async function POST(request) {
  try {
    const req = await request.json();
    const idx = Number.isFinite(Number(req?.idx)) ? Math.trunc(Number(req.idx)) : 0;
    const mode = String(req?.mode || "both");
    const noiseStd = Math.max(0, Number(req?.noise_std || 0));
    const traceFeature = Number.isFinite(Number(req?.trace_feature)) ? Math.trunc(Number(req.trace_feature)) : 0;
    const traceNeuron = Number.isFinite(Number(req?.trace_neuron)) ? Math.trunc(Number(req.trace_neuron)) : 0;
    const sample = getSampleData(idx);

    let x8 = sample.x8;
    let x4 = sample.x4;
    const hasCustomX8 = Array.isArray(req?.custom_x8) && req.custom_x8.length === MODEL_PACK.n_features;
    const hasCustomX4 = Array.isArray(req?.custom_x4) && req.custom_x4.length === MODEL_PACK.n_features;

    if (hasCustomX8 || hasCustomX4) {
      if (hasCustomX8) {
        x8 = req.custom_x8.map((v) => Math.max(-128, Math.min(127, Math.trunc(Number(v) || 0))));
      }
      x4 = hasCustomX4
        ? req.custom_x4.map((v) => Math.max(-8, Math.min(7, Math.trunc(Number(v) || 0))))
        : quantizeFloatVectorTo4b(x8);
    } else if (noiseStd > 0) {
      const noise = seededNoise(sample.idx, noiseStd, MODEL_PACK.n_features);
      x8 = quantizeWithNoise8b(sample.x8, noise);
      x4 = quantizeFloatVectorTo4b(sample.x8, noise);
    }

    let trueClass = sample.true_class;
    let trueLabel = sample.true_label;
    if (Number.isFinite(Number(req?.true_class))) {
      trueClass = Math.max(0, Math.min(5, Math.trunc(Number(req.true_class))));
      trueLabel = MODEL_PACK.classes[trueClass];
    }

    const modes = mode === "both" ? ["8b", "4b"] : [mode === "4b" ? "4b" : "8b"];
    const results = {};
    for (const m of modes) {
      const vec = m === "8b" ? x8 : x4;
      results[m] = inferBitSerialAndSW(vec, m, trueClass, traceFeature, traceNeuron);
    }

    const out = {
      idx: sample.idx,
      true_class: trueClass,
      true_label: trueLabel,
      backend: "vercel_bitserial_exact",
      noise_std: noiseStd,
      x8,
      x4,
      results,
    };
    if (results["8b"] && results["4b"]) {
      out.speedup_8b_to_4b = Math.round((results["8b"].cycles / results["4b"].cycles) * 1000) / 1000;
    }
    return Response.json(out);
  } catch (err) {
    return Response.json({ error: String(err?.message || err) }, { status: 500 });
  }
}
