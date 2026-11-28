"use strict";

// Fuzzy-MAPPO: MAPPO (CTDE, shared actor, centralized critic) whose actor is
// an ANFIS-style Takagi-Sugeno fuzzy system with a fuzzy risk gate. See
// testbed/fmappo-core.js for the forward pass shared with the live node.
const core = require("../testbed/fmappo-core");
const { GLOBAL } = require("./mappo");
const { RESOURCES, ACTIONS, FEATURES, RULES, MIN_SIGMA, MAX_SIGMA } = core;
const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));

function adamState(n) { return { t: 0, m: new Float64Array(n), v: new Float64Array(n) }; }
function adamStep(values, grads, state, lr, ascent) {
  state.t++;
  const b1 = .9, b2 = .999, eps = 1e-8, out = new Float64Array(values.length);
  for (let i = 0; i < values.length; i++) {
    state.m[i] = b1 * state.m[i] + (1 - b1) * grads[i];
    state.v[i] = b2 * state.v[i] + (1 - b2) * grads[i] * grads[i];
    const m = state.m[i] / (1 - b1 ** state.t), v = state.v[i] / (1 - b2 ** state.t);
    out[i] = values[i] + (ascent ? 1 : -1) * lr * m / (Math.sqrt(v) + eps);
  }
  return out;
}
const flatTheta = th => Float64Array.from(th.flat(2));
function unflattenTheta(flat) {
  return RULES.map((_, r) => Array.from({ length: RESOURCES }, (_, res) =>
    Array.from(flat.slice((r * RESOURCES + res) * FEATURES, (r * RESOURCES + res + 1) * FEATURES))));
}

class FMAPPO {
  constructor(seed = 1, { gateBeta = 4, mfLR = .0005 } = {}) {
    let s = seed >>> 0;
    this.rng = () => { s = (1664525 * s + 1013904223) >>> 0; return s / 4294967296; };
    this.params = core.initialParams({ gateBeta }, this.rng);
    this.mfLR = mfLR;
    this.critic = Float64Array.from({ length: GLOBAL }, () => (this.rng() - .5) * .16);
    this.criticBias = 0;
    this.opt = { theta: adamState(RULES.length * RESOURCES * FEATURES), centers: adamState(9), sigmas: adamState(9), critic: adamState(GLOBAL), criticBias: adamState(1) };
  }
  candidateCount(mask) { let c = 0; for (let i = 0; i < mask.length; i += RESOURCES) if (mask[i]) c = i / RESOURCES + 1; return c; }
  value(state) { let v = this.criticBias; for (let i = 0; i < GLOBAL; i++) v += this.critic[i] * state[i]; return v; }
  choose(obs, mask, rng, greedy = false) {
    const { logits } = core.logits(this.params, obs, this.candidateCount(mask));
    const p = core.softmax(logits, mask);
    let action = -1;
    if (greedy) { for (let a = 0; a < ACTIONS; a++) if (mask[a] && (action < 0 || p[a] > p[action])) action = a; }
    else { let x = rng(); for (let a = 0; a < ACTIONS; a++) if (mask[a] && (x -= p[a]) <= 0) { action = a; break; } }
    if (action < 0) action = mask.findIndex(Boolean);
    return { action, logp: Math.log(Math.max(1e-12, p[action])), probabilities: p };
  }
  update(episodes, { gamma = .98, lambda = .95, clip = .2, epochs = 4, actorLR = .003, criticLR = .01, entropy = .01 } = {}) {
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
      const gTheta = new Float64Array(RULES.length * RESOURCES * FEATURES), gC = new Float64Array(9), gS = new Float64Array(9);
      const gCritic = new Float64Array(GLOBAL); let gCriticBias = 0;
      for (const t of samples) {
        const { logits, cache } = core.logits(this.params, t.obs, this.candidateCount(t.mask));
        const p = core.softmax(logits, t.mask), logp = Math.log(Math.max(1e-12, p[t.action]));
        const ratio = Math.exp(clamp(logp - t.oldLogp, -10, 10)), clipped = clamp(ratio, 1 - clip, 1 + clip);
        const useGrad = !(t.advantage > 0 && ratio > 1 + clip) && !(t.advantage < 0 && ratio < 1 - clip);
        const ent = -p.reduce((s, x) => s + (x ? x * Math.log(x) : 0), 0);
        actorLoss += -Math.min(ratio * t.advantage, clipped * t.advantage) - entropy * ent;
        for (let a = 0; a < ACTIONS; a++) {
          if (!t.mask[a] || !p[a]) continue;
          const pg = useGrad ? ratio * t.advantage * ((a === t.action ? 1 : 0) - p[a]) : 0;
          const eg = -entropy * p[a] * (Math.log(Math.max(p[a], 1e-12)) + ent);
          const g = (pg + eg) / samples.length; // d objective / d logit_a
          const slot = Math.floor(a / RESOURCES), res = a % RESOURCES, f = cache[slot];
          for (let r = 0; r < RULES.length; r++) {
            const w = f.wbar[r]; if (w < 1e-9) continue;
            const base = (r * RESOURCES + res) * FEATURES;
            for (let k = 0; k < FEATURES; k++) gTheta[base + k] += g * w * f.phi[k];
            // d anfis / d f_r scaled back to membership parameters.
            const err = f.y[r][res] - f.anfis[res];
            for (let v = 0; v < 3; v++) {
              const l = RULES[r][v], idx = v * 3 + l, x = f.phi[core.RULE_INPUTS[v]];
              const m = this.params.centers[v][l], s = this.params.sigmas[v][l], d = x - m;
              gC[idx] += g * w * err * d / (s * s);
              gS[idx] += g * w * err * d * d / (s * s * s);
            }
          }
        }
        const err = t.target - this.value(t.global);
        criticLoss += err * err;
        for (let j = 0; j < GLOBAL; j++) gCritic[j] += 2 * err * t.global[j] / samples.length;
        gCriticBias += 2 * err / samples.length;
      }
      this.params.theta = unflattenTheta(adamStep(flatTheta(this.params.theta), gTheta, this.opt.theta, actorLR, true));
      const c = adamStep(Float64Array.from(this.params.centers.flat()), gC, this.opt.centers, this.mfLR, true);
      const s = adamStep(Float64Array.from(this.params.sigmas.flat()), gS, this.opt.sigmas, this.mfLR, true);
      this.params.centers = [0, 1, 2].map(v => [0, 1, 2].map(l => clamp(c[v * 3 + l])));
      this.params.sigmas = [0, 1, 2].map(v => [0, 1, 2].map(l => clamp(s[v * 3 + l], MIN_SIGMA, MAX_SIGMA)));
      this.critic = adamStep(this.critic, gCritic, this.opt.critic, criticLR, true);
      this.criticBias = adamStep(Float64Array.of(this.criticBias), Float64Array.of(gCriticBias), this.opt.criticBias, criticLR, true)[0];
    }
    return { transitions: samples.length, policyLoss: actorLoss / (samples.length * epochs), valueLoss: criticLoss / (samples.length * epochs) };
  }
  toJSON(architecture, extra = {}) {
    return { algorithm: "FMAPPO-anfis-actor-fuzzy-gate", version: 2, architecture, obsDim: core.OBS, maxNeighbors: core.MAX_NEIGHBORS,
      resources: [.65, 1, 1.35], ruleInputs: core.RULE_INPUT_NAMES, labels: core.LABELS, ...extra,
      params: this.params, critic: Array.from(this.critic), criticBias: this.criticBias };
  }
  static fromJSON(json) {
    const p = new FMAPPO(1); p.params = json.params; p.critic = Float64Array.from(json.critic); p.criticBias = json.criticBias; return p;
  }
}
module.exports = { FMAPPO };
