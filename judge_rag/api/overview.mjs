import { MODEL_PACK } from "../lib/ps4_engine.mjs";

export async function GET() {
  return Response.json({
    n_test_vectors: MODEL_PACK.n_test,
    n_features: MODEL_PACK.n_features,
    n_hidden: MODEL_PACK.n_hidden,
    classes: MODEL_PACK.classes,
    golden: MODEL_PACK.golden,
    vivado: MODEL_PACK.vivado,
    yosys: MODEL_PACK.yosys,
    sims: MODEL_PACK.sims,
    code_excerpts: MODEL_PACK.code_excerpts,
  });
}
