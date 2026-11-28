"use strict";

// Post-RL fuzzy decision arbiter: Fuzzy (pre) -> MAPPO -> Fuzzy (post).
//
// The pre-RL Mamdani blocks turn raw link/trust evidence into security risk
// and network suitability. MAPPO then ranks (next-hop, resource) actions.
// This third Mamdani block sits after the actor and decides how much the
// learned preference should be trusted for the current packet:
//   - policyConfidence: how strongly MAPPO prefers its own pick
//   - pickRisk:         fuzzy security risk of MAPPO's pick
//   - riskGap:          how much riskier the pick is than the safest candidate
// Output "override" in [0,1] blends the MAPPO candidate distribution with the
// normalized fuzzy ranking. A crisp risk shield first removes candidates whose
// fuzzy risk is high whenever a lower-risk alternative exists.
const { infer } = require("./fuzzy-inference");

const clamp = x => Math.max(0, Math.min(1, Number.isFinite(Number(x)) ? Number(x) : 0));
const DEFAULTS = Object.freeze({
  shieldRisk: .70,      // candidates at or above this fuzzy risk are shielded
  acceptBelow: .35,     // override below this keeps MAPPO's action unchanged
  riskGapScale: .40     // risk difference mapped to riskGap = 1
});

const arbiterRules = [
  {when:[["pickRisk","high"]],then:"high"},
  {when:[["riskGap","high"],["confidence","low"]],then:"high"},
  {when:[["riskGap","high"],["confidence","medium"]],then:"high"},
  {when:[["riskGap","high"],["confidence","high"]],then:"medium"},
  {when:[["riskGap","medium"],["confidence","low"]],then:"medium"},
  {when:[["pickRisk","medium"],["confidence","low"]],then:"medium"},
  {when:[["pickRisk","low"],["riskGap","low"]],then:"low"},
  {when:[["confidence","high"],["pickRisk","low"]],then:"low"},
  {when:[["confidence","high"],["riskGap","low"]],then:"low"}
];

const cache = new Map();
function override(input) {
  const q = x => Math.round(clamp(x) * 50) / 50;
  const v = { confidence: q(input.confidence), pickRisk: q(input.pickRisk), riskGap: q(input.riskGap) };
  const key = `${v.confidence}:${v.pickRisk}:${v.riskGap}`;
  if (!cache.has(key)) {
    if (cache.size > 20000) cache.clear();
    cache.set(key, infer(v, arbiterRules, "risk"));
  }
  return cache.get(key);
}

function argmax(values, allowed = values.map(() => true)) {
  let best = -1;
  for (let i = 0; i < values.length; i++) if (allowed[i] && (best < 0 || values[i] > values[best])) best = i;
  return best;
}

// probabilities: flat MAPPO softmax over candidate*resources + resource.
// candidates: [{ risk, fuzzyScore }] in the same order the actor saw them.
function arbitrate({ probabilities, candidates, resources = 3, options = {} }) {
  const opt = { ...DEFAULTS, ...options }, k = candidates.length;
  const candidateP = candidates.map((_, i) => {
    let s = 0;
    for (let r = 0; r < resources; r++) s += Number(probabilities[i * resources + r]) || 0;
    return s;
  });
  const bestResource = i => {
    let best = 0;
    for (let r = 1; r < resources; r++) if ((probabilities[i * resources + r] || 0) > (probabilities[i * resources + best] || 0)) best = r;
    return best;
  };
  const rlIndex = argmax(candidateP);
  const base = { rlCandidateIndex: rlIndex, overrideWeight: 0, overridden: false, shielded: false };
  if (k <= 1) return { ...base, candidateIndex: Math.max(0, rlIndex), resourceIndex: bestResource(Math.max(0, rlIndex)) };

  const risks = candidates.map(c => clamp(c.risk ?? .5));
  const safe = risks.map(r => r < opt.shieldRisk);
  const allowed = safe.some(Boolean) ? safe : risks.map(() => true);
  const allowedP = candidateP.map((p, i) => allowed[i] ? p : 0);
  const pSum = allowedP.reduce((a, b) => a + b, 0) || 1;
  const policyP = allowedP.map(p => p / pSum);
  const pick = argmax(policyP, allowed);
  const shielded = pick !== rlIndex;

  const allowedK = allowed.filter(Boolean).length;
  const uniform = 1 / allowedK;
  const confidence = allowedK > 1 ? clamp((policyP[pick] - uniform) / (1 - uniform)) : 1;
  const minRisk = Math.min(...risks.filter((_, i) => allowed[i]));
  const riskGap = clamp((risks[pick] - minRisk) / opt.riskGapScale);
  const w = override({ confidence, pickRisk: risks[pick], riskGap });

  let finalIndex = pick;
  if (w >= opt.acceptBelow) {
    const scores = candidates.map(c => Math.max(0, Number(c.fuzzyScore) || 0));
    const maxScore = Math.max(...scores.filter((_, i) => allowed[i])) || 1;
    const blended = policyP.map((p, i) => (1 - w) * p + w * scores[i] / maxScore);
    finalIndex = argmax(blended, allowed);
  }
  return {
    candidateIndex: finalIndex, resourceIndex: bestResource(finalIndex), rlCandidateIndex: rlIndex,
    overrideWeight: w, overridden: finalIndex !== rlIndex, shielded,
    inputs: { confidence, pickRisk: risks[pick], riskGap }
  };
}

module.exports = { arbitrate, override, arbiterRules, DEFAULTS };
