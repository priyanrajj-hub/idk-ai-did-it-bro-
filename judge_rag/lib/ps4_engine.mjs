import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";

const PACK = JSON.parse(readFileSync(new URL("../data/model_pack.json", import.meta.url), "utf8"));
const VEC_RAW = gunzipSync(readFileSync(new URL("../data/test_vectors.bin.gz", import.meta.url)));

export function loadSiteMetrics() {
  for (const rel of ["../public/data/metrics.json", "../data/metrics.json"]) {
    try {
      return JSON.parse(readFileSync(new URL(rel, import.meta.url), "utf8"));
    } catch (_) {}
  }
  return null;
}

export function getCycleSpecs() {
  const m = loadSiteMetrics();
  const cm = m?.cycles || PACK?.golden?.cycle_model || {};
  const cyc8 = Number(cm.cycles_8b ?? cm.measured_rtl_cycles_8b);
  const cyc4 = Number(cm.cycles_4b ?? cm.measured_rtl_cycles_4b);
  if (Number.isFinite(cyc8) && Number.isFinite(cyc4) && cyc4 > 0) {
    return {
      cycles8: cyc8,
      cycles4: cyc4,
      plUs8: Math.round((cyc8 / 100.0) * 100) / 100,
      plUs4: Math.round((cyc4 / 100.0) * 100) / 100,
      speedup8to4: Math.round((cyc8 / cyc4) * 1000) / 1000,
    };
  }
  return { cycles8: null, cycles4: null, plUs8: null, plUs4: null, speedup8to4: null };
}

const N_TEST = PACK.n_test; // 2947
const N_FEAT = PACK.n_features; // 561
const N_HID = PACK.n_hidden; // 64
const N_CLS = PACK.n_classes; // 6
const ACC_MIN = -(1 << 25); // -33,554,432
const ACC_MAX = (1 << 25) - 1; // +33,554,431

let IMU_CAL = null;

function f16ToF32(h) {
  const s = (h & 0x8000) ? -1 : 1;
  const e = (h >> 10) & 0x1f;
  const f = h & 0x3ff;
  if (e === 0) return s * Math.pow(2, -14) * (f / 1024);
  if (e === 31) return f ? NaN : s * Infinity;
  return s * Math.pow(2, e - 15) * (1 + f / 1024);
}

function getImuCalibrator() {
  if (IMU_CAL) return IMU_CAL;
  const raw = JSON.parse(gunzipSync(readFileSync(new URL("../data/imu_calibrator.json.gz", import.meta.url))).toString("utf8"));
  const muBuf = Buffer.from(raw.mu_b64, "base64");
  const sdBuf = Buffer.from(raw.sd_b64, "base64");
  const wBuf = Buffer.from(raw.w_map_f16_b64, "base64");
  const mu = new Float32Array(raw.n_raw_features);
  const sd = new Float32Array(raw.n_raw_features);
  for (let i = 0; i < raw.n_raw_features; i++) {
    mu[i] = muBuf.readFloatLE(i * 4);
    sd[i] = sdBuf.readFloatLE(i * 4);
  }
  const nRows = raw.n_raw_features + 1;
  const wMap = new Float32Array(nRows * N_FEAT);
  for (let i = 0; i < nRows * N_FEAT; i++) {
    wMap[i] = f16ToF32(wBuf.readUInt16LE(i * 2));
  }
  IMU_CAL = { nRaw: raw.n_raw_features, mu, sd, wMap };
  return IMU_CAL;
}

export function roundHalfEven(val) {
  const sign = val < 0 ? -1 : 1;
  const a = Math.abs(val);
  const f = Math.floor(a);
  const d = a - f;
  let r;
  if (d > 0.5) r = f + 1;
  else if (d < 0.5) r = f;
  else r = f % 2 === 0 ? f : f + 1;
  return sign * r;
}

export function quantizeFloatRow(rowFloat, bits) {
  const scale = bits === 8 ? 128.0 : 8.0;
  const qmin = bits === 8 ? -128 : -8;
  const qmax = bits === 8 ? 127 : 7;
  const out = new Int8Array(N_FEAT);
  for (let i = 0; i < N_FEAT; i++) {
    const v = Number(rowFloat[i]) || 0;
    out[i] = clamp(roundHalfEven(v * scale), qmin, qmax);
  }
  return out;
}

function decodeI8(b64) {
  const buf = Buffer.from(b64, "base64");
  return new Int8Array(buf.buffer, buf.byteOffset, buf.byteLength);
}

function decodeI32(b64) {
  const buf = Buffer.from(b64, "base64");
  const copy = new Uint8Array(buf.byteLength);
  copy.set(buf);
  return new Int32Array(copy.buffer);
}

function loadParams(raw) {
  return {
    bits: raw.bits,
    shift1: raw.shift1,
    shift2: raw.shift2,
    xShiftScale: raw.x_shift_scale,
    xMin: -(1 << (raw.bits - 1)),
    xMax: (1 << (raw.bits - 1)) - 1,
    hMax: (1 << raw.bits) - 1,
    outMin: -(1 << (raw.bits - 1)),
    outMax: (1 << (raw.bits - 1)) - 1,
    w1: decodeI8(raw.w1_b64),
    b1: decodeI32(raw.b1_b64),
    w2: decodeI8(raw.w2_b64),
    b2: decodeI32(raw.b2_b64),
  };
}

export const PARAMS = {
  "8b": loadParams(PACK.m8),
  "4b": loadParams(PACK.m4),
};

export const MODEL_PACK = PACK;

// Unpack binary vectors once: [yTrue (2947)] + [x8 (2947*561)] + [x4 (2947*561)]
const X8_OFFSET = N_TEST;
const X4_OFFSET = N_TEST + N_TEST * N_FEAT;

export const Y_TRUE = new Uint8Array(VEC_RAW.buffer, VEC_RAW.byteOffset, N_TEST);
export const X8_ALL = new Int8Array(VEC_RAW.buffer, VEC_RAW.byteOffset + X8_OFFSET, N_TEST * N_FEAT);
export const X4_ALL = new Int8Array(VEC_RAW.buffer, VEC_RAW.byteOffset + X4_OFFSET, N_TEST * N_FEAT);

function clamp(v, lo, hi) {
  return v < lo ? lo : v > hi ? hi : v;
}

function rawSoftmax(arr, tau = 1.0) {
  const t = tau > 0 ? tau : 1.0;
  const m = Math.max(...arr);
  const exps = arr.map((v) => Math.exp((v - m) / t));
  const sum = exps.reduce((a, b) => a + b, 0) || 1;
  return exps.map((e) => e / sum);
}

/**
 * Calibrated confidence probability combining:
 *   1. NLL-fitted Temperature Scaling (tau_8 = 11.0 for [-128..127], tau_4 = 1.0 for [-8..7])
 *   2. Laplace Rule-of-Succession Epistemic Prior eps_m = 1 - (correct + 1) / (N + 2)
 *      so no single sample ever falsely reports 100.0% certainty.
 */
function buildCalibratedConfidence(logits, modeKey, metrics) {
  const is8b = modeKey === "8b";
  const tau = is8b ? 11.0 : 1.0;
  const g = metrics?.golden || {};
  const nTest = Number(g.n_test) || N_TEST || 2947;
  const accPct = is8b ? Number(g?.accuracy_pct?.w8a8) : Number(g?.accuracy_pct?.w4a4);
  const kCorrect = Number.isFinite(accPct) ? Math.round((accPct / 100.0) * nTest) : (is8b ? 2796 : 2806);
  const priorAcc = (kCorrect + 1) / (nTest + 2);
  const eps = Math.max(0.01, 1.0 - priorAcc);

  const rawP = rawSoftmax(logits, 1.0);
  const tempP = rawSoftmax(logits, tau);
  const calPExact = tempP.map((p) => (1.0 - eps) * p + eps / N_CLS);
  const calP = calPExact.map((p) => Math.round(p * 10000) / 10000);

  const sorted = [...logits].sort((a, b) => b - a);
  const z1 = sorted[0] ?? 0;
  const z2 = sorted[1] ?? 0;
  const margin = z1 - z2;

  let entropyBits = 0;
  for (const p of calPExact) {
    if (p > 1e-12) entropyBits -= p * Math.log2(p);
  }
  const maxEntropyBits = Math.log2(N_CLS);
  const certaintyPct = Math.max(0, Math.min(100, (1.0 - entropyBits / maxEntropyBits) * 100.0));
  const theoreticalCapPct = (1.0 - (eps * (N_CLS - 1)) / N_CLS) * 100.0;

  return {
    softmax: calP,
    raw_softmax: rawP.map((p) => Math.round(p * 10000) / 10000),
    confidence_math: {
      formula: "P_cal(c|z) = (1 - eps) * softmax(z_c / tau) + eps / 6",
      tau,
      eps: Math.round(eps * 100000) / 100000,
      prior_acc_pct: Math.round(priorAcc * 10000) / 100,
      theoretical_cap_pct: Math.round(theoreticalCapPct * 100) / 100,
      raw_top_pct: Math.round(Math.max(...rawP) * 10000) / 100,
      cal_top_pct: Math.round(Math.max(...calPExact) * 10000) / 100,
      z_top1: z1,
      z_top2: z2,
      margin,
      entropy_bits: Math.round(entropyBits * 1000) / 1000,
      max_entropy_bits: Math.round(maxEntropyBits * 1000) / 1000,
      normalized_certainty_pct: Math.round(certaintyPct * 10) / 10,
      calibration_note: is8b
        ? "NLL-fitted on N=2,947 vectors: 0.7819 -> 0.1768 (T=1 -> tau=11.0 + Laplace prior)"
        : "Laplace prior on 4-bit [-8, +7] logits (tau=1.0, cap 95.99%)",
    },
  };
}

function hwArgmax(logits) {
  let bestIdx = 0;
  let bestVal = logits[0];
  for (let c = 1; c < logits.length; c++) {
    if (logits[c] > bestVal) {
      bestVal = logits[c];
      bestIdx = c;
    }
  }
  return bestIdx;
}

export function getSampleData(idx) {
  const i = clamp(Math.trunc(idx), 0, N_TEST - 1);
  const base = i * N_FEAT;
  return {
    idx: i,
    true_class: Y_TRUE[i],
    true_label: PACK.classes[Y_TRUE[i]],
    x8: Array.from(X8_ALL.subarray(base, base + N_FEAT)),
    x4: Array.from(X4_ALL.subarray(base, base + N_FEAT)),
  };
}

export function quantizeFloatVectorTo4b(x8Arr, noiseVec = null) {
  const out = new Array(N_FEAT);
  for (let i = 0; i < N_FEAT; i++) {
    const xf = (x8Arr[i] / 128.0) + (noiseVec ? noiseVec[i] : 0);
    out[i] = clamp(roundHalfEven(xf * 8.0), -8, 7);
  }
  return out;
}

export function quantizeWithNoise8b(x8Arr, noiseVec) {
  const out = new Array(N_FEAT);
  for (let i = 0; i < N_FEAT; i++) {
    const xf = (x8Arr[i] / 128.0) + noiseVec[i];
    out[i] = clamp(roundHalfEven(xf * 128.0), -128, 127);
  }
  return out;
}

export function buildBitSerialTrace(xVec, params, neuronIdx = 0, featureIdx = 0) {
  const bCount = params.bits;
  const fIdx = clamp(Math.trunc(featureIdx), 0, N_FEAT - 1);
  const nIdx = clamp(Math.trunc(neuronIdx), 0, N_HID - 1);
  const wRowOffset = nIdx * N_FEAT;

  let accBefore = 0;
  for (let i = 0; i < fIdx; i++) {
    accBefore += xVec[i] * params.w1[wRowOffset + i];
  }

  const xVal = xVec[fIdx];
  const wVal = params.w1[wRowOffset + fIdx];
  const mask = (1 << bCount) - 1;
  const xU = xVal & mask;

  const steps = [];
  let running = accBefore;
  for (let b = 0; b < bCount; b++) {
    const bit = (xU >>> b) & 1;
    const isSign = b === bCount - 1;
    const shifted = wVal << b;
    const delta = bit ? (isSign ? -shifted : shifted) : 0;
    running += delta;
    steps.push({
      plane: b,
      x_bit: bit,
      is_sign_plane: isSign,
      op: bit ? (isSign ? "SUB" : "ADD") : "NOP",
      w_shifted: shifted,
      delta,
      acc_after: running,
    });
  }

  return {
    feature_idx: fIdx,
    neuron_idx: nIdx,
    mode_bits: bCount,
    x_val: xVal,
    x_binary: xU.toString(2).padStart(bCount, "0"),
    w_val: wVal,
    exact_product: xVal * wVal,
    acc_before: accBefore,
    acc_after: running,
    steps,
  };
}

/**
 * Execute exact LSB-first bit-serial inference matching Verilog RTL bit-for-bit,
 * and cross-check against the ARM C integer MAC baseline on the exact same vector.
 */
export function inferBitSerialAndSW(xVec, modeKey, trueClass = 0, traceFeature = 0, traceNeuron = 0) {
  const p = PARAMS[modeKey];
  const B = p.bits;
  const mask = (1 << B) - 1;

  // --- 1. Hardware Exact Bit-Serial Path (Mod 1..4) ---
  const acc1 = new Int32Array(N_HID);
  for (let j = 0; j < N_HID; j++) {
    let a = 0;
    const rowOff = j * N_FEAT;
    for (let i = 0; i < N_FEAT; i++) {
      const xiU = xVec[i] & mask;
      const w = p.w1[rowOff + i];
      for (let b = 0; b < B; b++) {
        if ((xiU >>> b) & 1) {
          const term = w << b;
          a += b === B - 1 ? -term : term;
        }
      }
    }
    a += p.b1[j];
    if (a < ACC_MIN || a > ACC_MAX) {
      throw new Error(`26b acc1 overflow on neuron ${j}: ${a}`);
    }
    acc1[j] = a;
  }

  const h1 = new Int32Array(N_HID);
  for (let j = 0; j < N_HID; j++) {
    let v = acc1[j] > 0 ? acc1[j] : 0;
    if (p.shift1 > 0) v = v >> p.shift1;
    h1[j] = clamp(v, 0, p.hMax);
  }

  const acc2 = new Int32Array(N_CLS);
  for (let c = 0; c < N_CLS; c++) {
    let a = 0;
    const rowOff = c * N_HID;
    for (let j = 0; j < N_HID; j++) {
      const hjU = h1[j] & mask;
      const w = p.w2[rowOff + j];
      for (let b = 0; b < B; b++) {
        if ((hjU >>> b) & 1) {
          a += w << b; // unsigned post-ReLU input in FC2: all planes add
        }
      }
    }
    a += p.b2[c];
    if (a < ACC_MIN || a > ACC_MAX) {
      throw new Error(`26b acc2 overflow on class ${c}: ${a}`);
    }
    acc2[c] = a;
  }

  const logits = new Array(N_CLS);
  for (let c = 0; c < N_CLS; c++) {
    const shifted = p.shift2 > 0 ? (acc2[c] >> p.shift2) : acc2[c];
    logits[c] = clamp(shifted, p.outMin, p.outMax);
  }
  const pred = hwArgmax(logits);

  // --- 2. Software C Integer Baseline Check (sw/main.c run_arm_baseline_sample) ---
  const swH1 = new Int32Array(N_HID);
  for (let j = 0; j < N_HID; j++) {
    let s = p.b1[j];
    const rowOff = j * N_FEAT;
    for (let i = 0; i < N_FEAT; i++) {
      s += xVec[i] * p.w1[rowOff + i];
    }
    const r = s > 0 ? (s >> p.shift1) : 0;
    swH1[j] = clamp(r, 0, p.hMax);
  }
  const swLogits = new Array(N_CLS);
  for (let c = 0; c < N_CLS; c++) {
    let s = p.b2[c];
    const rowOff = c * N_HID;
    for (let j = 0; j < N_HID; j++) {
      s += swH1[j] * p.w2[rowOff + j];
    }
    swLogits[c] = clamp(p.shift2 > 0 ? (s >> p.shift2) : s, p.outMin, p.outMax);
  }
  const swPred = hwArgmax(swLogits);
  const hwVsSwExact =
    pred === swPred && logits.every((v, idx) => v === swLogits[idx]);

  const is8b = B === 8;
  const cycSpec = getCycleSpecs();
  const cycles = is8b ? cycSpec.cycles8 : cycSpec.cycles4;
  const plUs = is8b ? cycSpec.plUs8 : cycSpec.plUs4;
  const correct = pred === trueClass;
  const metrics = loadSiteMetrics();
  const dspZeroOk = metrics?.gates?.dsp48_used === 0 ? 1 : 0;
  const leds =
    (dspZeroOk << 7) | // LD7: 0-DSP48 verified active from metrics.json
    (1 << 6) | // LD6: done toggle
    ((correct ? 1 : 0) << 4) | // LD4: match
    ((is8b ? 1 : 0) << 3) | // LD3: mode
    (pred & 0x7); // LD[2:0]: predicted class

  const cal = buildCalibratedConfidence(logits, modeKey, metrics);

  return {
    mode: modeKey,
    mode_bits: B,
    pred_class: pred,
    pred_label: PACK.classes[pred],
    correct,
    cycles: cycles ?? "pending",
    pl_us: plUs ?? "pending",
    leds,
    dsp0: dspZeroOk,
    hw_vs_sw_exact: hwVsSwExact,
    logits,
    softmax: cal.softmax,
    raw_softmax: cal.raw_softmax,
    confidence_math: cal.confidence_math,
    h1: Array.from(h1),
    acc1: Array.from(acc1),
    acc2: Array.from(acc2),
    sw_baseline: {
      pred_class: swPred,
      pred_label: PACK.classes[swPred],
      logits: swLogits,
      bit_exact: hwVsSwExact,
    },
    trace: buildBitSerialTrace(xVec, p, traceNeuron, traceFeature),
  };
}

function fastInferSample(xSub, offset, p) {
  // Fast integer MAC mathematically proved identical to inferBitSerialAndSW
  const h1 = new Int32Array(N_HID);
  for (let j = 0; j < N_HID; j++) {
    let s = p.b1[j];
    const rowOff = j * N_FEAT;
    for (let i = 0; i < N_FEAT; i++) {
      s += xSub[offset + i] * p.w1[rowOff + i];
    }
    const r = s > 0 ? (s >> p.shift1) : 0;
    h1[j] = clamp(r, 0, p.hMax);
  }
  let bestIdx = 0;
  let bestVal = -999999;
  for (let c = 0; c < N_CLS; c++) {
    let s = p.b2[c];
    const rowOff = c * N_HID;
    for (let j = 0; j < N_HID; j++) {
      s += h1[j] * p.w2[rowOff + j];
    }
    const v = clamp(p.shift2 > 0 ? (s >> p.shift2) : s, p.outMin, p.outMax);
    if (v > bestVal) {
      bestVal = v;
      bestIdx = c;
    }
  }
  return bestIdx;
}

export function runBatchBenchmark(nSamples = 300) {
  const n = clamp(Math.trunc(nSamples), 1, N_TEST);
  const t0 = performance.now();
  const cm8 = Array.from({ length: N_CLS }, () => new Array(N_CLS).fill(0));
  const cm4 = Array.from({ length: N_CLS }, () => new Array(N_CLS).fill(0));
  let ok8 = 0;
  let ok4 = 0;
  let exactMismatches = 0;
  const p8 = PARAMS["8b"];
  const p4 = PARAMS["4b"];

  for (let s = 0; s < n; s++) {
    const yt = Y_TRUE[s];
    const base = s * N_FEAT;
    const pred8 = fastInferSample(X8_ALL, base, p8);
    const pred4 = fastInferSample(X4_ALL, base, p4);
    cm8[yt][pred8] += 1;
    cm4[yt][pred4] += 1;
    if (pred8 === yt) ok8 += 1;
    if (pred4 === yt) ok4 += 1;

    // Cross-verify full bit-plane loop on every 16th sample (including boundaries)
    if (s % 16 === 0 || s === n - 1) {
      const r8 = inferBitSerialAndSW(X8_ALL.subarray(base, base + N_FEAT), "8b", yt);
      const r4 = inferBitSerialAndSW(X4_ALL.subarray(base, base + N_FEAT), "4b", yt);
      if (r8.pred_class !== pred8 || !r8.hw_vs_sw_exact) exactMismatches += 1;
      if (r4.pred_class !== pred4 || !r4.hw_vs_sw_exact) exactMismatches += 1;
    }
  }

  const elapsedMs = Math.round((performance.now() - t0) * 10) / 10;
  const cycSpec = getCycleSpecs();
  return {
    n_samples: n,
    elapsed_ms: elapsedMs,
    classes: PACK.classes,
    speedup_8b_to_4b: cycSpec.speedup8to4 ?? "pending",
    mismatches_hw_vs_sw: exactMismatches,
    mode8: {
      correct: ok8,
      acc_pct: Math.round((10000 * ok8) / n) / 100,
      cycles: cycSpec.cycles8 ?? "pending",
      pl_us: cycSpec.plUs8 ?? "pending",
    },
    mode4: {
      correct: ok4,
      acc_pct: Math.round((10000 * ok4) / n) / 100,
      cycles: cycSpec.cycles4 ?? "pending",
      pl_us: cycSpec.plUs4 ?? "pending",
    },
    cm8,
    cm4,
  };
}

function resampleTo128x6(win) {
  const T = win.length;
  const out = Array.from({ length: 128 }, () => new Float64Array(6));
  if (T === 128) {
    for (let t = 0; t < 128; t++) {
      for (let c = 0; c < 6; c++) out[t][c] = Number(win[t][c]) || 0;
    }
    return out;
  }
  for (let t = 0; t < 128; t++) {
    const pos = T <= 1 ? 0 : (t * (T - 1)) / 127;
    const lo = Math.floor(pos);
    const hi = Math.min(T - 1, lo + 1);
    const f = pos - lo;
    for (let c = 0; c < 6; c++) {
      out[t][c] = (1 - f) * (Number(win[lo][c]) || 0) + f * (Number(win[hi][c]) || 0);
    }
  }
  return out;
}

function percentileSorted(sorted, q) {
  const idx = (sorted.length - 1) * q;
  const lo = Math.floor(idx);
  const hi = Math.ceil(idx);
  const f = idx - lo;
  return sorted[lo] * (1 - f) + sorted[hi] * f;
}

const BUTTER3_B = [6.451849129090928e-06, 1.9355547387272784e-05, 1.9355547387272784e-05, 6.451849129090928e-06];
const BUTTER3_A1 = -2.9246062354506974;
const BUTTER3_A2 = 2.852027818593894;
const BUTTER3_A3 = -0.9273699683501638;
const BUTTER3_ZI = [0.9999935481487046, -1.9246320428430455, 0.9273764201972843];

const FFT_COS_64x128 = new Float64Array(64 * 128);
const FFT_SIN_64x128 = new Float64Array(64 * 128);
for (let k = 1; k <= 64; k++) {
  const base = (k - 1) * 128;
  const step = (-2 * Math.PI * k) / 128;
  for (let t = 0; t < 128; t++) {
    const ang = step * t;
    FFT_COS_64x128[base + t] = Math.cos(ang);
    FFT_SIN_64x128[base + t] = Math.sin(ang);
  }
}

function lfilterButter3(arr) {
  const n = arr.length;
  const out = new Float64Array(n);
  const x0 = n ? arr[0] : 0;
  let z0 = BUTTER3_ZI[0] * x0;
  let z1 = BUTTER3_ZI[1] * x0;
  let z2 = BUTTER3_ZI[2] * x0;
  const [b0, b1, b2, b3] = BUTTER3_B;
  for (let t = 0; t < n; t++) {
    const xn = arr[t];
    const yn = b0 * xn + z0;
    z0 = b1 * xn - BUTTER3_A1 * yn + z1;
    z1 = b2 * xn - BUTTER3_A2 * yn + z2;
    z2 = b3 * xn - BUTTER3_A3 * yn;
    out[t] = yn;
  }
  return out;
}

function filtfiltButter3_03Hz(sig128x3) {
  const N = 128;
  const p = 27;
  const ga = Array.from({ length: N }, () => new Float64Array(3));
  const ext = new Float64Array(N + 2 * p);
  for (let a = 0; a < 3; a++) {
    for (let k = 0; k < p; k++) ext[k] = 2 * sig128x3[0][a] - sig128x3[p - k][a];
    for (let t = 0; t < N; t++) ext[p + t] = sig128x3[t][a];
    for (let k = 0; k < p; k++) ext[p + N + k] = 2 * sig128x3[N - 1][a] - sig128x3[N - 2 - k][a];
    const yf = lfilterButter3(ext);
    yf.reverse();
    const yb = lfilterButter3(yf);
    for (let t = 0; t < N; t++) ga[t][a] = yb[ext.length - 1 - (p + t)];
  }
  return ga;
}

function pushStats3Flex(sigKx3, outArr) {
  const K = sigKx3.length;
  const cols = [new Float64Array(K), new Float64Array(K), new Float64Array(K)];
  let sma = 0;
  for (let t = 0; t < K; t++) {
    sma += Math.abs(sigKx3[t][0]) + Math.abs(sigKx3[t][1]) + Math.abs(sigKx3[t][2]);
    for (let a = 0; a < 3; a++) cols[a][t] = sigKx3[t][a];
  }
  const mns = [], sds = [], mds = [], mxs = [], mis = [], ens = [], iqrs = [];
  for (let a = 0; a < 3; a++) {
    const arr = cols[a];
    let s = 0, s2 = 0, mnV = Infinity, mxV = -Infinity;
    for (let t = 0; t < K; t++) {
      const v = arr[t];
      s += v; s2 += v * v;
      if (v < mnV) mnV = v;
      if (v > mxV) mxV = v;
    }
    const mean = s / K;
    const varV = Math.max(0, s2 / K - mean * mean);
    const sorted = Array.from(arr).sort((x, y) => x - y);
    const mid = sorted.length >> 1;
    const med = sorted.length % 2 ? sorted[mid] : 0.5 * (sorted[mid - 1] + sorted[mid]);
    const devs = sorted.map((x) => Math.abs(x - med)).sort((x, y) => x - y);
    const mad = devs.length % 2 ? devs[mid] : 0.5 * (devs[mid - 1] + devs[mid]);
    const iqr = percentileSorted(sorted, 0.75) - percentileSorted(sorted, 0.25);
    mns.push(mean); sds.push(Math.sqrt(varV)); mds.push(mad);
    mxs.push(mxV); mis.push(mnV); ens.push(s2 / K); iqrs.push(iqr);
  }
  outArr.push(...mns, ...sds, ...mds, ...mxs, ...mis, sma / K, ...ens, ...iqrs);
}

function pushCorr3(sig128x3, outArr) {
  const N = 128;
  const m = [0, 0, 0];
  for (let t = 0; t < N; t++) for (let a = 0; a < 3; a++) m[a] += sig128x3[t][a] / N;
  const norm = [0, 0, 0];
  const c = [new Float64Array(N), new Float64Array(N), new Float64Array(N)];
  for (let a = 0; a < 3; a++) {
    let ss = 0;
    for (let t = 0; t < N; t++) {
      const v = sig128x3[t][a] - m[a];
      c[a][t] = v;
      ss += v * v;
    }
    norm[a] = Math.sqrt(ss) + 1e-8;
  }
  let xy = 0, xz = 0, yz = 0;
  for (let t = 0; t < N; t++) {
    const ux = c[0][t] / norm[0], uy = c[1][t] / norm[1], uz = c[2][t] / norm[2];
    xy += ux * uy; xz += ux * uz; yz += uy * uz;
  }
  outArr.push(xy, xz, yz);
}

function pushAr4(sig128x3, outArr) {
  const N = 128;
  const m = [0, 0, 0];
  for (let t = 0; t < N; t++) for (let a = 0; a < 3; a++) m[a] += sig128x3[t][a] / N;
  const vr = [0, 0, 0];
  const c = [new Float64Array(N), new Float64Array(N), new Float64Array(N)];
  for (let a = 0; a < 3; a++) {
    let ss = 0;
    for (let t = 0; t < N; t++) {
      const v = sig128x3[t][a] - m[a];
      c[a][t] = v;
      ss += v * v;
    }
    vr[a] = ss + 1e-8;
  }
  for (let lag = 1; lag <= 4; lag++) {
    for (let a = 0; a < 3; a++) {
      let s = 0;
      for (let t = 0; t < N - lag; t++) s += c[a][t] * c[a][t + lag];
      outArr.push(s / vr[a]);
    }
  }
}

function pushStats1Flex(arr, outArr) {
  const K = arr.length;
  let s = 0, s2 = 0, mnV = Infinity, mxV = -Infinity;
  for (let t = 0; t < K; t++) {
    const v = arr[t];
    s += v; s2 += v * v;
    if (v < mnV) mnV = v;
    if (v > mxV) mxV = v;
  }
  const mean = s / K;
  const sd = Math.sqrt(Math.max(0, s2 / K - mean * mean));
  const sorted = Array.from(arr).sort((x, y) => x - y);
  const mid = sorted.length >> 1;
  const med = sorted.length % 2 ? sorted[mid] : 0.5 * (sorted[mid - 1] + sorted[mid]);
  const devs = sorted.map((x) => Math.abs(x - med)).sort((x, y) => x - y);
  const mad = devs.length % 2 ? devs[mid] : 0.5 * (devs[mid - 1] + devs[mid]);
  const iqr = percentileSorted(sorted, 0.75) - percentileSorted(sorted, 0.25);
  outArr.push(mean, sd, mad, mxV, mnV, s2 / K, iqr);
}

function fftMagsBins1to64(sig128x3) {
  const out = Array.from({ length: 64 }, () => new Float64Array(3));
  for (let k = 0; k < 64; k++) {
    const base = k * 128;
    for (let a = 0; a < 3; a++) {
      let re = 0, im = 0;
      for (let t = 0; t < 128; t++) {
        const x = sig128x3[t][a];
        re += x * FFT_COS_64x128[base + t];
        im += x * FFT_SIN_64x128[base + t];
      }
      out[k][a] = Math.hypot(re, im);
    }
  }
  return out;
}

function pushFreqFeats3(sig128x3, outArr) {
  const f = fftMagsBins1to64(sig128x3);
  pushStats3Flex(f.slice(0, 31), outArr);
  const ent = [0, 0, 0], maxIdx = [0, 0, 0], meanFreq = [0, 0, 0];
  const b1 = [0, 0, 0], b2 = [0, 0, 0], b3 = [0, 0, 0], b4 = [0, 0, 0];
  for (let a = 0; a < 3; a++) {
    let psum = 1e-9, fsum = 1e-9, fweighted = 0;
    for (let k = 0; k < 64; k++) {
      const fv = f[k][a], pv = fv * fv;
      psum += pv; fsum += fv; fweighted += fv * (k + 1);
      if (k < 8) b1[a] += pv;
      else if (k < 16) b2[a] += pv;
      else if (k < 24) b3[a] += pv;
      else if (k < 32) b4[a] += pv;
    }
    let e = 0, bestK = 0, bestV = -Infinity;
    for (let k = 0; k < 64; k++) {
      const fv = f[k][a], pn = (fv * fv) / psum;
      e -= pn * Math.log2(pn + 1e-12);
      if (k < 32 && fv > bestV) { bestV = fv; bestK = k; }
    }
    ent[a] = e;
    maxIdx[a] = bestK / 32.0;
    meanFreq[a] = fweighted / fsum;
    b1[a] /= 8; b2[a] /= 8; b3[a] /= 8; b4[a] /= 8;
  }
  outArr.push(...ent, ...maxIdx, ...meanFreq, ...b1, ...b2, ...b3, ...b4);
}

function fftMag1DBins1to31(mag128) {
  const out = new Float64Array(31);
  for (let k = 0; k < 31; k++) {
    const base = k * 128;
    let re = 0, im = 0;
    for (let t = 0; t < 128; t++) {
      const x = mag128[t];
      re += x * FFT_COS_64x128[base + t];
      im += x * FFT_SIN_64x128[base + t];
    }
    out[k] = Math.hypot(re, im);
  }
  return out;
}

function meanVec3(sig128x3) {
  const m = [0, 0, 0];
  for (let t = 0; t < 128; t++) { m[0] += sig128x3[t][0]; m[1] += sig128x3[t][1]; m[2] += sig128x3[t][2]; }
  return [m[0] / 128, m[1] / 128, m[2] / 128];
}

function pushAngles(ba, ga, baj, bg, bgj, outArr) {
  const gm = meanVec3(ga);
  const gn = Math.hypot(gm[0], gm[1], gm[2]) + 1e-8;
  const ug = gm.map((v) => v / gn);
  outArr.push(...ug);
  for (const u of ug) outArr.push(Math.acos(Math.max(-1, Math.min(1, u))));
  for (const sig of [ba, baj, bg, bgj]) {
    const vm = meanVec3(sig);
    const vn = Math.hypot(vm[0], vm[1], vm[2]) + 1e-8;
    const dot = (vm[0] * gm[0] + vm[1] * gm[1] + vm[2] * gm[2]) / (vn * gn);
    outArr.push(Math.acos(Math.max(-1, Math.min(1, dot))));
  }
}

export function extractRaw6ImuTo561Float(rawWin) {
  const cal = getImuCalibrator();
  const w128 = resampleTo128x6(rawWin);
  const ta = Array.from({ length: 128 }, (_, t) => [w128[t][0], w128[t][1], w128[t][2]]);
  const bg = Array.from({ length: 128 }, (_, t) => [w128[t][3], w128[t][4], w128[t][5]]);

  const ga = filtfiltButter3_03Hz(ta);
  const ba = Array.from({ length: 128 }, (_, t) => [ta[t][0] - ga[t][0], ta[t][1] - ga[t][1], ta[t][2] - ga[t][2]]);
  const baj = Array.from({ length: 128 }, (_, t) => t === 0 ? [0, 0, 0] : [ba[t][0] - ba[t - 1][0], ba[t][1] - ba[t - 1][1], ba[t][2] - ba[t - 1][2]]);
  const bgj = Array.from({ length: 128 }, (_, t) => t === 0 ? [0, 0, 0] : [bg[t][0] - bg[t - 1][0], bg[t][1] - bg[t - 1][1], bg[t][2] - bg[t - 1][2]]);
  const mag3 = (s) => Float64Array.from(s, ([x, y, z]) => Math.hypot(x, y, z));
  const mBa = mag3(ba), mGa = mag3(ga), mBaj = mag3(baj), mBg = mag3(bg), mBgj = mag3(bgj);

  const feat = [];
  pushStats3Flex(ba, feat); pushCorr3(ba, feat); pushAr4(ba, feat);
  pushStats3Flex(ga, feat); pushCorr3(ga, feat); pushAr4(ga, feat);
  pushStats3Flex(baj, feat); pushCorr3(baj, feat); pushAr4(baj, feat);
  pushStats3Flex(bg, feat); pushCorr3(bg, feat); pushAr4(bg, feat);
  pushStats3Flex(bgj, feat); pushCorr3(bgj, feat);
  pushStats1Flex(mBa, feat); pushStats1Flex(mGa, feat); pushStats1Flex(mBaj, feat); pushStats1Flex(mBg, feat); pushStats1Flex(mBgj, feat);
  pushFreqFeats3(ba, feat); pushFreqFeats3(baj, feat); pushFreqFeats3(bg, feat);
  pushStats1Flex(fftMag1DBins1to31(mBa), feat);
  pushStats1Flex(fftMag1DBins1to31(mBg), feat);
  pushAngles(ba, ga, baj, bg, bgj, feat);

  const norm = new Float64Array(cal.nRaw + 1);
  for (let i = 0; i < cal.nRaw; i++) norm[i] = (feat[i] - cal.mu[i]) / cal.sd[i];
  norm[cal.nRaw] = 1.0;

  const out561 = new Array(N_FEAT);
  for (let col = 0; col < N_FEAT; col++) {
    let s = 0;
    for (let r = 0; r <= cal.nRaw; r++) s += norm[r] * cal.wMap[r * N_FEAT + col];
    out561[col] = s < -1 ? -1 : s > 1 ? 1 : s;
  }
  return out561;
}

export function evalImportedBatch({ rowsFloat = null, rowsX8 = null, rowsRawImu = null, labels = null }) {
  const t0 = performance.now();
  let floatRows = rowsFloat ? rowsFloat.slice() : null;
  let sourceType = rowsRawImu ? "raw_imu_128x6" : rowsFloat ? "uci_har_561_float" : "quantized_int8";
  if (rowsRawImu && rowsRawImu.length) {
    floatRows = rowsRawImu.map((win) => extractRaw6ImuTo561Float(win));
  }

  const n = floatRows ? floatRows.length : (rowsX8 ? rowsX8.length : 0);
  if (!n) throw new Error("No valid rows provided in import payload.");

  const hasLabels = Array.isArray(labels) && labels.length === n;
  const cm8 = hasLabels ? Array.from({ length: N_CLS }, () => new Array(N_CLS).fill(0)) : null;
  const cm4 = hasLabels ? Array.from({ length: N_CLS }, () => new Array(N_CLS).fill(0)) : null;
  let ok8 = 0, ok4 = 0, mismatches = 0;
  const classCounts8 = new Array(N_CLS).fill(0);
  const classCounts4 = new Array(N_CLS).fill(0);
  const rowsOut = [];
  let firstVector8 = null, firstVector4 = null;

  for (let i = 0; i < n; i++) {
    let yt = 0;
    if (hasLabels) {
      let lv = Math.trunc(Number(labels[i]));
      // Support both 1..6 (raw UCI HAR y_test.txt) and 0..5
      if (lv >= 1 && lv <= 6 && !labels.includes(0)) lv -= 1;
      yt = clamp(lv, 0, 5);
    }
    let x8, x4;
    if (floatRows) {
      x8 = quantizeFloatRow(floatRows[i], 8);
      x4 = quantizeFloatRow(floatRows[i], 4);
    } else {
      x8 = Int8Array.from(rowsX8[i], (v) => clamp(Math.trunc(Number(v) || 0), -128, 127));
      x4 = Int8Array.from(x8, (v) => clamp(roundHalfEven(v / 16.0), -8, 7));
    }
    if (i === 0) {
      firstVector8 = Array.from(x8);
      firstVector4 = Array.from(x4);
    }

    const r8 = inferBitSerialAndSW(x8, "8b", yt);
    const r4 = inferBitSerialAndSW(x4, "4b", yt);
    if (!r8.hw_vs_sw_exact || !r4.hw_vs_sw_exact) mismatches += 1;
    classCounts8[r8.pred_class] += 1;
    classCounts4[r4.pred_class] += 1;
    if (hasLabels) {
      cm8[yt][r8.pred_class] += 1;
      cm4[yt][r4.pred_class] += 1;
      if (r8.correct) ok8 += 1;
      if (r4.correct) ok4 += 1;
    }
    if (rowsOut.length < 150) {
      rowsOut.push({
        row: i,
        true_class: hasLabels ? yt : null,
        true_label: hasLabels ? PACK.classes[yt] : null,
        pred8: r8.pred_class,
        pred8_label: r8.pred_label,
        conf8: Math.round(r8.softmax[r8.pred_class] * 1000) / 10,
        pred4: r4.pred_class,
        pred4_label: r4.pred_label,
        conf4: Math.round(r4.softmax[r4.pred_class] * 1000) / 10,
        hw_vs_sw_exact: r8.hw_vs_sw_exact && r4.hw_vs_sw_exact,
      });
    }
  }

  const cycSpec = getCycleSpecs();
  return {
    n_samples: n,
    source_type: sourceType,
    has_labels: hasLabels,
    elapsed_ms: Math.round((performance.now() - t0) * 10) / 10,
    classes: PACK.classes,
    speedup_8b_to_4b: cycSpec.speedup8to4 ?? "pending",
    mismatches_hw_vs_sw: mismatches,
    mode8: {
      correct: hasLabels ? ok8 : null,
      acc_pct: hasLabels ? Math.round((10000 * ok8) / n) / 100 : null,
      cycles: cycSpec.cycles8 ?? "pending",
      pl_us: cycSpec.plUs8 ?? "pending",
      class_counts: classCounts8,
    },
    mode4: {
      correct: hasLabels ? ok4 : null,
      acc_pct: hasLabels ? Math.round((10000 * ok4) / n) / 100 : null,
      cycles: cycSpec.cycles4 ?? "pending",
      pl_us: cycSpec.plUs4 ?? "pending",
      class_counts: classCounts4,
    },
    cm8,
    cm4,
    rows: rowsOut,
    first_x8: firstVector8,
    first_x4: firstVector4,
  };
}
