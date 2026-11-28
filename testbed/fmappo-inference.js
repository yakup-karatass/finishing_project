"use strict";
// Live-node inference for Fuzzy-MAPPO models (ANFIS actor + fuzzy gate).
const fs = require("node:fs");
const core = require("./fmappo-core");
function load(modelPath, expectedArchitecture) {
  const model = JSON.parse(fs.readFileSync(modelPath, "utf8"));
  if (!String(model.algorithm).startsWith("FMAPPO") || model.obsDim !== core.OBS || model.params?.theta?.length !== core.RULES.length) throw new Error("Invalid FMAPPO model");
  if (expectedArchitecture && model.architecture !== expectedArchitecture) throw new Error(`FMAPPO model architecture ${model.architecture} does not match ${expectedArchitecture}`);
  return model;
}
function select(model, obs, candidateCount) {
  const { logits } = core.logits(model.params, obs, candidateCount), p = core.softmax(logits);
  let best = 0;
  for (let a = 1; a < p.length; a++) if (p[a] > p[best]) best = a;
  return { candidateIndex: Math.floor(best / core.RESOURCES), resourceIndex: best % core.RESOURCES, resourceShare: model.resources[best % core.RESOURCES], probabilities: Array.from(p) };
}
module.exports = { load, select };
