"use strict";
const fs = require("node:fs");
const { gate } = require("./fmappo-core");
const MAX_NEIGHBORS = 4, RESOURCES = 3, OBS = 29;
function load(modelPath, expectedArchitecture) {
  const model = JSON.parse(fs.readFileSync(modelPath, "utf8"));
  if (model.algorithm !== "MAPPO-shared-actor-centralized-critic" || model.obsDim !== OBS || model.actor.length !== OBS * MAX_NEIGHBORS * RESOURCES) throw new Error("Invalid MAPPO actor model");
  if (expectedArchitecture && model.architecture !== expectedArchitecture) throw new Error(`MAPPO model architecture ${model.architecture} does not match ${expectedArchitecture}`);
  return model;
}
function observation({ queue, urgency = .5, progress = .5, node = 1, nodeCount = 5, candidates }) {
  const out = Array(OBS).fill(0);
  out[0] = clamp(queue); out[1] = clamp(urgency); out[2] = clamp(progress); out[3] = clamp(node / nodeCount); out[4] = clamp(candidates.length / MAX_NEIGHBORS);
  candidates.slice(0, MAX_NEIGHBORS).forEach((c, i) => {
    const at = 5 + i * 6;
    out[at] = clamp(c.prr); out[at + 1] = clamp(c.rtt / 1000); out[at + 2] = clamp(c.queue); out[at + 3] = clamp(c.risk); out[at + 4] = clamp(c.suitability); out[at + 5] = clamp(c.progress);
  });
  return out;
}
function select(model, obs, candidateCount) {
  const size = MAX_NEIGHBORS * RESOURCES, logits = Array(size).fill(-Infinity);
  for (let a = 0; a < candidateCount * RESOURCES; a++) {
    let z = model.actorBias[a];
    for (let i = 0; i < OBS; i++) z += model.actor[a * OBS + i] * obs[i];
    if (model.gateBeta) z += gate(obs, Math.floor(a / RESOURCES), model.gateBeta);
    logits[a] = z;
  }
  let best = 0;
  for (let a = 1; a < size; a++) if (logits[a] > logits[best]) best = a;
  const max = logits[best], exp = logits.map(z => Number.isFinite(z) ? Math.exp(z - max) : 0), sum = exp.reduce((s, x) => s + x, 0) || 1;
  return { candidateIndex: Math.floor(best / RESOURCES), resourceIndex: best % RESOURCES, resourceShare: model.resources[best % RESOURCES], probabilities: exp.map(x => x / sum) };
}
function clamp(x) { return Math.max(0, Math.min(1, Number.isFinite(Number(x)) ? Number(x) : 0)); }
module.exports = { load, observation, select, RESOURCES };
