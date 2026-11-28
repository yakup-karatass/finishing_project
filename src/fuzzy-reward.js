"use strict";

// Mamdani per-hop reward shaping for (F)MAPPO training. Delivery success,
// failure and team terms stay crisp (they are facts); the per-hop trade-off
// between delay, security risk and resource cost is decided by fuzzy rules
// instead of a hand-tuned linear sum.
const { infer } = require("../testbed/fuzzy-inference");

const rewardRules = [
  {when:[["risk","high"]],then:"poor"},
  {when:[["delay","high"],["urgency","high"]],then:"poor"},
  {when:[["cost","high"],["urgency","low"]],then:"poor"},
  {when:[["risk","medium"],["delay","medium"]],then:"poor"},
  {when:[["risk","medium"]],then:"fair"},
  {when:[["delay","medium"],["urgency","high"]],then:"fair"},
  {when:[["risk","low"],["cost","medium"],["urgency","low"]],then:"fair"},
  {when:[["risk","low"],["delay","low"]],then:"good"},
  {when:[["risk","low"],["cost","low"],["urgency","low"]],then:"good"},
  {when:[["risk","low"],["cost","high"],["delay","low"],["urgency","high"]],then:"good"}
];

const clamp = x => Math.max(0, Math.min(1, Number.isFinite(x) ? x : 0));
const cache = new Map();
// delayMs: this hop's delay; resourceCost: same units as the linear reward.
function quality({ delayMs, risk, resourceCost, urgency }) {
  const q = x => Math.round(clamp(x) * 20) / 20;
  const v = { delay: q(delayMs / 150), risk: q(risk), cost: q(resourceCost / .32), urgency: q(urgency) };
  const key = `${v.delay}:${v.risk}:${v.cost}:${v.urgency}`;
  if (!cache.has(key)) cache.set(key, infer(v, rewardRules, "suitability"));
  return cache.get(key);
}
// Maps quality in [0,1] to a step reward roughly on the scale of the linear
// shaping terms it replaces (about -0.3 .. +0.3).
function stepReward(input) { return -.02 + .6 * (quality(input) - .5); }

module.exports = { quality, stepReward, rewardRules };
