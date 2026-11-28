"use strict";

// Fuzzy-MAPPO actor core shared by training (src/fmappo.js) and the live UDP
// node (testbed/node.js). Two fuzzy mechanisms live INSIDE the policy:
//
//  1. ANFIS-style actor (first-order Takagi-Sugeno). Rules over the
//     candidate's fuzzy security risk, its fuzzy network suitability and the
//     packet urgency (3 Gaussian labels each = 27 rules). Each rule has a
//     linear consequent per resource level over the candidate feature vector.
//     Rules are shared across neighbor slots, and membership centers/widths
//     are trained by PPO together with the consequents.
//  2. Fuzzy action gate. The Mamdani "high risk" membership of each candidate
//     lowers its logit by gateBeta * mu_high(risk) before the softmax. The
//     gate is part of the policy, so PPO ratios stay on-policy.
//
// Observation layout (29): [localQueue, urgency, localProgress, node/N,
// candidates/MAX, then per slot i: prr, rtt, queue, risk, suitability, progress].
const { trap, sets } = require("./fuzzy-inference");

const OBS = 29, MAX_NEIGHBORS = 4, RESOURCES = 3, ACTIONS = MAX_NEIGHBORS * RESOURCES;
const FEATURES = 10;                    // phi = [1, prr, rtt, queue, risk, suit, progress, localQueue, urgency, localProgress]
const RULE_INPUTS = [4, 5, 8];          // indices in phi: risk, suitability, urgency
const RULE_INPUT_NAMES = ["risk", "suitability", "urgency"];
const LABELS = ["low", "medium", "high"];
const RULES = Array.from({ length: 27 }, (_, r) => [Math.floor(r / 9), Math.floor(r / 3) % 3, r % 3]);
const MIN_SIGMA = .06, MAX_SIGMA = .5;

function features(obs, slot) {
  const at = 5 + slot * 6;
  return [1, obs[at], obs[at + 1], obs[at + 2], obs[at + 3], obs[at + 4], obs[at + 5], obs[0], obs[1], obs[2]];
}
function dangerMembership(risk) { return trap(Math.max(0, Math.min(1, risk)), sets.risk.high); }
function gate(obs, slot, beta) { return beta ? -beta * dangerMembership(obs[5 + slot * 6 + 3]) : 0; }

// params: { centers[3][3], sigmas[3][3], theta[27][RESOURCES][FEATURES], gateBeta }
function slotForward(params, obs, slot) {
  const phi = features(obs, slot);
  const mu = RULE_INPUTS.map((fi, v) => LABELS.map((_, l) => {
    const d = phi[fi] - params.centers[v][l], s = params.sigmas[v][l];
    return Math.exp(-(d * d) / (2 * s * s));
  }));
  const firing = RULES.map(r => mu[0][r[0]] * mu[1][r[1]] * mu[2][r[2]]);
  const total = firing.reduce((a, b) => a + b, 0) || 1e-12;
  const wbar = firing.map(f => f / total);
  const y = RULES.map((_, r) => Array.from({ length: RESOURCES }, (_, res) => {
    const th = params.theta[r][res]; let z = 0;
    for (let k = 0; k < FEATURES; k++) z += th[k] * phi[k];
    return z;
  }));
  const anfis = Array.from({ length: RESOURCES }, (_, res) => wbar.reduce((s, w, r) => s + w * y[r][res], 0));
  return { phi, wbar, y, anfis, gate: gate(obs, slot, params.gateBeta) };
}
function logits(params, obs, candidateCount) {
  const out = new Float64Array(ACTIONS).fill(-Infinity), cache = [];
  for (let slot = 0; slot < Math.min(candidateCount, MAX_NEIGHBORS); slot++) {
    const f = slotForward(params, obs, slot); cache.push(f);
    for (let res = 0; res < RESOURCES; res++) out[slot * RESOURCES + res] = f.anfis[res] + f.gate;
  }
  return { logits: out, cache };
}
function softmax(z, mask) {
  let max = -Infinity;
  for (let i = 0; i < z.length; i++) if ((!mask || mask[i]) && Number.isFinite(z[i])) max = Math.max(max, z[i]);
  const p = new Float64Array(z.length); let sum = 0;
  for (let i = 0; i < z.length; i++) if ((!mask || mask[i]) && Number.isFinite(z[i])) { p[i] = Math.exp(z[i] - max); sum += p[i]; }
  for (let i = 0; i < p.length; i++) p[i] /= sum || 1;
  return p;
}

// Interpretable initialization: every rule starts from the earlier
// fuzzy-informed linear prior; rules whose antecedent says "high risk" or
// "low suitability" start with a negative bias, "low risk + high
// suitability" with a positive one. PPO then adapts all of it.
function initialParams({ gateBeta = 4 } = {}, rng = Math.random) {
  const centers = RULE_INPUTS.map(() => [.15, .5, .85]);
  const sigmas = RULE_INPUTS.map(() => [.2, .2, .2]);
  const theta = RULES.map(([riskL, suitL]) => Array.from({ length: RESOURCES }, (_, res) => {
    const t = Array.from({ length: FEATURES }, () => (rng() - .5) * .02);
    t[1] += .25; t[2] -= .12; t[3] -= .25; t[4] -= 1.5; t[5] += 1.5; t[6] += .15;
    t[8] += res === 2 ? 1 : res === 0 ? -1 : 0;
    t[0] += (res === 2 ? -.6 : res === 0 ? .4 : 0) + (riskL === 2 ? -1 : 0) + (suitL === 0 ? -.5 : 0) + (riskL === 0 && suitL === 2 ? .5 : 0);
    return t;
  }));
  return { centers, sigmas, theta, gateBeta };
}

// Human-readable rule table: strongest resource consequent per rule at the
// feature mean. Used in reports to explain the learned fuzzy policy.
function describeRules(params) {
  return RULES.map((r, i) => ({
    rule: i, if: RULE_INPUT_NAMES.map((n, v) => `${n}=${LABELS[r[v]]}`).join(" AND "),
    bias: params.theta[i].map(t => +t[0].toFixed(3)),
    riskWeight: params.theta[i].map(t => +t[4].toFixed(3)),
    suitabilityWeight: params.theta[i].map(t => +t[5].toFixed(3))
  }));
}

module.exports = { OBS, MAX_NEIGHBORS, RESOURCES, ACTIONS, FEATURES, RULES, RULE_INPUTS, RULE_INPUT_NAMES, LABELS, MIN_SIGMA, MAX_SIGMA,
  features, dangerMembership, gate, slotForward, logits, softmax, initialParams, describeRules };
