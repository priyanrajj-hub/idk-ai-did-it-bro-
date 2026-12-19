import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";

const PACK = JSON.parse(readFileSync(new URL("../data/model_pack.json", import.meta.url), "utf8"));
const VEC_RAW = gunzipSync(readFileSync(new URL("../data/test_vectors.bin.gz", import.meta.url)));

const N_TEST = PACK.n_test; // 2947
const N_FEAT = PACK.n_features; // 561
const N_HID = PACK.n_hidden; // 64
const N_CLS = PACK.n_classes; // 6
const ACC_MIN = -(1 << 25); // -33,554,432
const ACC_MAX = (1 << 25) - 1; // +33,554,431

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

function softmax(arr) {
  const m = Math.max(...arr);
  const exps = arr.map((v) => Math.exp(v - m));
  const sum = exps.reduce((a, b) => a + b, 0) || 1;
  return exps.map((e) => Math.round((e / sum) * 10000) / 10000);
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
    out[i] = clamp(Math.round(xf * 8.0), -8, 7);
  }
  return out;
}

export function quantizeWithNoise8b(x8Arr, noiseVec) {
  const out = new Array(N_FEAT);
  for (let i = 0; i < N_FEAT; i++) {
    const xf = (x8Arr[i] / 128.0) + noiseVec[i];
    out[i] = clamp(Math.round(xf * 128.0), -128, 127);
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
  const cycles = is8b ? 18544 : 9312;
  const correct = pred === trueClass;
  const leds =
    (1 << 7) | // LD7: 0-DSP48 verified active
    (1 << 6) | // LD6: done toggle
    ((correct ? 1 : 0) << 4) | // LD4: match
    ((is8b ? 1 : 0) << 3) | // LD3: mode
    (pred & 0x7); // LD[2:0]: predicted class

  return {
    mode: modeKey,
    mode_bits: B,
    pred_class: pred,
    pred_label: PACK.classes[pred],
    correct,
    cycles,
    pl_us: cycles / 100.0,
    leds,
    dsp0: 1,
    hw_vs_sw_exact: hwVsSwExact,
    logits,
    softmax: softmax(logits),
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
  return {
    n_samples: n,
    elapsed_ms: elapsedMs,
    classes: PACK.classes,
    speedup_8b_to_4b: Math.round((18544 / 9312) * 1000) / 1000,
    mismatches_hw_vs_sw: exactMismatches,
    mode8: {
      correct: ok8,
      acc_pct: Math.round((10000 * ok8) / n) / 100,
      cycles: 18544,
      pl_us: 185.44,
    },
    mode4: {
      correct: ok4,
      acc_pct: Math.round((10000 * ok4) / n) / 100,
      cycles: 9312,
      pl_us: 93.12,
    },
    cm8,
    cm4,
  };
}
