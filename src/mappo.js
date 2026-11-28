"use strict";

// Small, dependency-free MAPPO implementation for the five-node routing
// environment. Actors share parameters and act on local observations; a
// centralized critic sees the full training state (CTDE).
const { gate } = require("../testbed/fmappo-core");
const OBS = 29, GLOBAL = 15, MAX_NEIGHBORS = 4, RESOURCES = 3, ACTIONS = MAX_NEIGHBORS * RESOURCES;
const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));
function zeros(n) { return new Float64Array(n); }
function randn(rng) { return (rng() + rng() + rng() + rng() - 2) * 0.08; }
function softmax(logits, mask) {
  let max = -Infinity;
  for (let i = 0; i < logits.length; i++) if (mask[i]) max = Math.max(max, logits[i]);
  const p = zeros(logits.length); let sum = 0;
  for (let i = 0; i < logits.length; i++) if (mask[i]) { p[i] = Math.exp(logits[i] - max); sum += p[i]; }
  if (!sum) return p;
  for (let i = 0; i < p.length; i++) p[i] /= sum;
  return p;
}
function adam(param, grad, state, lr, ascent = true) {
  state.t++;
  const b1 = 0.9, b2 = 0.999, eps = 1e-8;
  for (let i = 0; i < param.length; i++) {
    state.m[i] = b1 * state.m[i] + (1 - b1) * grad[i];
    state.v[i] = b2 * state.v[i] + (1 - b2) * grad[i] * grad[i];
    const m = state.m[i] / (1 - Math.pow(b1, state.t));
    const v = state.v[i] / (1 - Math.pow(b2, state.t));
    param[i] += (ascent ? 1 : -1) * lr * m / (Math.sqrt(v) + eps);
  }
}
function optimizer(n) { return { t: 0, m: zeros(n), v: zeros(n) }; }

class MAPPO {
  constructor(seed = 1, { gateBeta = 0 } = {}) {
    this.gateBeta = gateBeta;
    let s = seed >>> 0;
    const rng = () => { s = (1664525 * s + 1013904223) >>> 0; return s / 4294967296; };
    this.actor = Float64Array.from({ length: OBS * ACTIONS }, () => randn(rng));
    this.actorBias = zeros(ACTIONS);
    // Fuzzy-informed prior: start near the existing safe ranking, then let
    // PPO learn when link/queue/urgency observations justify changing it.
    for (let slot = 0; slot < MAX_NEIGHBORS; slot++) for (let resource = 0; resource < RESOURCES; resource++) {
      const action = slot * RESOURCES + resource, base = action * OBS, feature = 5 + slot * 6;
      this.actor[base + feature] += .25;       // link PRR
      this.actor[base + feature + 1] -= .12;   // RTT
      this.actor[base + feature + 2] -= .25;   // queue
      this.actor[base + feature + 3] -= 1.5;   // security risk
      this.actor[base + feature + 4] += 1.5;   // network suitability
      this.actor[base + feature + 5] += .15;   // destination progress
      this.actor[base + 1] += resource === 2 ? 1 : resource === 0 ? -1 : 0;
      this.actorBias[action] = resource === 2 ? -.6 : resource === 0 ? .4 : 0;
    }
    this.critic = Float64Array.from({ length: GLOBAL }, () => randn(rng));
    this.criticBias = 0;
    this.actorOpt = { w: optimizer(this.actor.length), b: optimizer(ACTIONS) };
    this.criticOpt = { w: optimizer(GLOBAL), b: optimizer(1) };
  }
  logits(obs) {
    const out = Float64Array.from(this.actorBias);
    for (let a = 0; a < ACTIONS; a++) for (let j = 0; j < OBS; j++) out[a] += this.actor[a * OBS + j] * obs[j];
    if (this.gateBeta) for (let a = 0; a < ACTIONS; a++) out[a] += gate(obs, Math.floor(a / RESOURCES), this.gateBeta);
    return out;
  }
  value(state) { let v = this.criticBias; for (let i = 0; i < GLOBAL; i++) v += this.critic[i] * state[i]; return v; }
  choose(obs, mask, rng, greedy = false) {
    const p = softmax(this.logits(obs), mask);
    let action = -1;
    if (greedy) { for (let a = 0; a < ACTIONS; a++) if (mask[a] && (action < 0 || p[a] > p[action])) action = a; }
    else { let x = rng(); for (let a = 0; a < ACTIONS; a++) if (mask[a] && (x -= p[a]) <= 0) { action = a; break; } }
    if (action < 0) action = mask.findIndex(Boolean);
    return { action, logp: Math.log(Math.max(1e-12, p[action])), probabilities: p };
  }
  update(episodes, { gamma = 0.98, lambda = 0.95, clip = 0.2, epochs = 4, actorLR = 0.003, criticLR = 0.01, entropy = 0.01 } = {}) {
    const samples = [];
    for (const ep of episodes) {
      let gae = 0;
      for (let i = ep.length - 1; i >= 0; i--) {
        const t = ep[i], nextV = i === ep.length - 1 ? 0 : this.value(ep[i + 1].global);
        const delta = t.reward + (t.done ? 0 : gamma * nextV) - this.value(t.global);
        gae = delta + (t.done ? 0 : gamma * lambda * gae);
        samples.push({ ...t, advantage: gae, target: gae + this.value(t.global) });
      }
    }
    if (!samples.length) return { transitions: 0 };
    const mean = samples.reduce((s, t) => s + t.advantage, 0) / samples.length;
    const sd = Math.sqrt(samples.reduce((s, t) => s + (t.advantage - mean) ** 2, 0) / samples.length) || 1;
    for (const t of samples) t.advantage = (t.advantage - mean) / sd;
    let actorLoss = 0, criticLoss = 0;
    for (let epoch = 0; epoch < epochs; epoch++) {
      const gw = zeros(this.actor.length), gb = zeros(ACTIONS), cg = zeros(GLOBAL);
      let cb = 0;
      for (const t of samples) {
        const p = softmax(this.logits(t.obs), t.mask), logp = Math.log(Math.max(1e-12, p[t.action]));
        const ratio = Math.exp(clamp(logp - t.oldLogp, -10, 10));
        const clipped = Math.max(1 - clip, Math.min(1 + clip, ratio));
        const useGrad = !(t.advantage > 0 && ratio > 1 + clip) && !(t.advantage < 0 && ratio < 1 - clip);
        const entropyValue = -p.reduce((s, x) => s + (x ? x * Math.log(x) : 0), 0);
        actorLoss += -Math.min(ratio * t.advantage, clipped * t.advantage) - entropy * entropyValue;
        for (let a = 0; a < ACTIONS; a++) if (t.mask[a]) {
          const pg = useGrad ? ratio * t.advantage * ((a === t.action ? 1 : 0) - p[a]) : 0;
          const eg = -entropy * p[a] * (Math.log(Math.max(p[a], 1e-12)) + entropyValue);
          const g = (pg + eg) / samples.length;
          gb[a] += g;
          for (let j = 0; j < OBS; j++) gw[a * OBS + j] += g * t.obs[j];
        }
        const prediction = this.value(t.global), err = t.target - prediction;
        criticLoss += err * err;
        for (let j = 0; j < GLOBAL; j++) cg[j] += 2 * err * t.global[j] / samples.length;
        cb += 2 * err / samples.length;
      }
      adam(this.actor, gw, this.actorOpt.w, actorLR);
      adam(this.actorBias, gb, this.actorOpt.b, actorLR);
      adam(this.critic, cg, this.criticOpt.w, criticLR);
      const bias = Float64Array.of(this.criticBias); adam(bias, Float64Array.of(cb), this.criticOpt.b, criticLR); this.criticBias = bias[0];
    }
    return { transitions: samples.length, policyLoss: actorLoss / (samples.length * epochs), valueLoss: criticLoss / (samples.length * epochs) };
  }
  toJSON(architecture) { return { algorithm: "MAPPO-shared-actor-centralized-critic", version: 1, architecture, obsDim: OBS, globalDim: GLOBAL, maxNeighbors: MAX_NEIGHBORS, resources: [0.65, 1, 1.35], gateBeta: this.gateBeta, actor: Array.from(this.actor), actorBias: Array.from(this.actorBias), critic: Array.from(this.critic), criticBias: this.criticBias }; }
}

module.exports = { MAPPO, OBS, GLOBAL, MAX_NEIGHBORS, RESOURCES, softmax };
