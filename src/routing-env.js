"use strict";
const fuzzy = require("../testbed/fuzzy-inference");
const { arbitrate } = require("../testbed/fuzzy-arbiter");
const fuzzyReward = require("./fuzzy-reward");
const { OBS, GLOBAL, MAX_NEIGHBORS, RESOURCES } = require("./mappo");

const LINKS = { 1: [2, 3], 2: [1, 4], 3: [1, 4], 4: [2, 3, 5], 5: [4] };
const XY = { 1: [0, 0], 2: [1, 0], 3: [1, 1], 4: [2, .5], 5: [3, .5] };
const BASE_PRR = { "1-2": .94, "1-3": .91, "2-4": .92, "3-4": .90, "4-5": .94 };
const RESOURCE = [.65, 1, 1.35];
const clamp = (x, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, x));

function rng(seed) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
function key(a, b) { return a < b ? `${a}-${b}` : `${b}-${a}`; }
function shortest(node, destination, blocked = []) {
  const q = [[node]], seen = new Set(blocked);
  while (q.length) { const p = q.shift(), n = p[p.length - 1]; if (n === destination) return p; if (seen.has(n)) continue; seen.add(n); for (const m of LINKS[n]) if (!seen.has(m)) q.push([...p, m]); }
  return null;
}
const fuzzyCache = new Map();
function fuzzyScores(trust, consistency, confidence, prr, rtt, queue, progress) {
  const vals = [trust, consistency, confidence, prr, rtt, queue, progress].map(x => Math.round(x * 50) / 50);
  const k = vals.join(":"); if (fuzzyCache.has(k)) return fuzzyCache.get(k);
  const [t, c, cf, p, rt, q, prog] = vals;
  const link = .7 * p + .3 * (1 - Math.min(1, rt / 1000));
  const risk = fuzzy.security({ trust: t, consistency: c, confidence: cf, link });
  const suitability = fuzzy.network({ link: p, queue: q, progress: prog });
  const out = { risk, suitability, score: suitability * (1 - risk) };
  fuzzyCache.set(k, out); return out;
}
function quantize(x, step) { return Math.round(x / step) * step; }

class RoutingEnv {
  // options.attackModel: "legacy" (v1: silent 72% dropper in 25% of episodes)
  // or "v2" (30% of episodes: route-attraction blackhole or 30-80% grayhole).
  // options.reward: "linear" (v1 hand-tuned) or "fuzzy" (Mamdani shaping).
  constructor(architecture, seed, options = {}) {
    this.architecture = architecture; this.random = rng(seed);
    this.attackModel = options.attackModel || "v2"; this.rewardMode = options.reward || "linear";
    this.reset();
  }
  reset() {
    const r = this.random;
    this.queue = Array.from({ length: 6 }, (_, i) => i ? clamp(.04 + r() * .32, 0, 1) : 0);
    this.trust = Array.from({ length: 6 }, (_, i) => i ? .75 : 1);
    this.consistency = Array.from({ length: 6 }, (_, i) => i ? .84 + r() * .16 : 1);
    this.evidence = Array.from({ length: 6 }, () => 0);
    if (this.attackModel === "legacy") {
      this.attackNode = r() < .25 ? (r() < .5 ? 2 : 3) : 0;
      this.attackKind = this.attackNode ? "dropper" : "none";
      this.attackDrop = this.attackNode ? .72 : 0;
    } else {
      this.attackNode = r() < .30 ? (r() < .5 ? 2 : 3) : 0;
      this.attackKind = this.attackNode ? (r() < .5 ? "blackhole" : "grayhole") : "none";
      this.attackDrop = this.attackKind === "blackhole" ? 1 : this.attackKind === "grayhole" ? .3 + r() * .5 : 0;
    }
    this.urgency = r(); this.packets = 0;
  }
  globalState(node, path, hops) {
    const g = new Float64Array(GLOBAL);
    for (let i = 1; i <= 5; i++) g[i - 1] = this.queue[i];
    for (let i = 1; i <= 5; i++) g[4 + i] = this.trust[i];
    g[10] = node / 5; g[11] = this.urgency; g[12] = hops / 5; g[13] = path.length / 5; g[14] = this.packets / 20;
    return g;
  }
  progress(node, next, remaining) {
    if (this.architecture === "fuzzy_geo") {
      const d = (a, b) => Math.hypot(XY[a][0] - XY[b][0], XY[a][1] - XY[b][1]);
      const before = d(node, 5), after = d(next, 5);
      return before ? clamp((before - after) / before) : 1;
    }
    return clamp(1 - Math.max(0, remaining - 1) / 4);
  }
  candidates(node, path) {
    const valid = LINKS[node].filter(n => !path.includes(n) && shortest(n, 5, path));
    return valid.slice(0, MAX_NEIGHBORS).map(n => {
      const prrBase = BASE_PRR[key(node, n)];
      const prr = clamp(prrBase + (this.random() - .5) * .14 - this.queue[node] * .05);
      const rtt = Math.max(1, 8 + this.queue[n] * 85 + this.random() * 16);
      let queue = this.queue[n], trust = this.trust[n], consistency = this.consistency[n];
      if (this.architecture === "fuzzy_compact") {
        queue = quantize(queue, 1 / 16); trust = quantize(trust, .01); consistency = quantize(consistency, .01);
      }
      const confidence = this.evidence[n] / (this.evidence[n] + 5);
      const remaining = (shortest(n, 5, path) || []).length - 1;
      let progress = this.progress(node, n, remaining);
      // Route-attraction blackhole: a fake RREP claims a one-hop route to the
      // destination. Hop-count progress is fooled; geographic progress (from
      // coordinates, as in the live fuzzy_geo node) is not.
      if (n === this.attackNode && this.attackKind === "blackhole" && this.architecture !== "fuzzy_geo") progress = 1;
      const f = fuzzyScores(trust, consistency, confidence, prr, rtt, queue, progress);
      return { node: n, prr, rtt, queue, risk: f.risk, suitability: f.suitability, fuzzyScore: f.score, progress };
    });
  }
  observation(node, candidates) {
    const obs = new Float64Array(OBS), path = shortest(node, 5) || [node];
    obs[0] = this.queue[node]; obs[1] = this.urgency; obs[2] = clamp(1 - (path.length - 1) / 4); obs[3] = node / 5; obs[4] = candidates.length / MAX_NEIGHBORS;
    for (let i = 0; i < candidates.length; i++) {
      const c = candidates[i], o = 5 + i * 6;
      obs[o] = c.prr; obs[o + 1] = clamp(c.rtt / 1000); obs[o + 2] = c.queue; obs[o + 3] = c.risk; obs[o + 4] = c.suitability; obs[o + 5] = c.progress;
    }
    const mask = Array(RESOURCES * MAX_NEIGHBORS).fill(false);
    for (let i = 0; i < candidates.length; i++) for (let resource = 0; resource < RESOURCES; resource++) mask[i * RESOURCES + resource] = true;
    return { obs, mask };
  }
  stepPacket(policy, greedy = false, options = {}) {
    const r = this.random, path = [1], transitions = [];
    let node = 1, delivered = false, packetDelay = 0, resourceSum = 0, riskSum = 0, hops = 0, failedAt = 0;
    const resourceCounts = [0,0,0], arbiter = { decisions: 0, overrides: 0, shielded: 0 };
    while (node !== 5 && hops < 5) {
      const candidates = this.candidates(node, path);
      if (!candidates.length) { failedAt = node; break; }
      const { obs, mask } = this.observation(node, candidates), global = this.globalState(node, path, hops);
      let action, oldLogp = 0, chosen, resourceIndex;
      if (policy === "fuzzy") {
        chosen = candidates.reduce((a, b) => b.fuzzyScore > a.fuzzyScore ? b : a);
        resourceIndex = 1; action = candidates.indexOf(chosen) * RESOURCES + resourceIndex;
      } else {
        const decision = policy.choose(obs, mask, r, greedy); action = decision.action; oldLogp = decision.logp;
        chosen = candidates[Math.floor(action / RESOURCES)]; resourceIndex = action % RESOURCES;
        if (options.arbiter) {
          // Post-RL fuzzy arbiter (evaluation only: the executed action may
          // differ from the sampled one, so it is not used for PPO updates).
          const a = arbitrate({ probabilities: decision.probabilities, candidates, resources: RESOURCES, options: options.arbiterOptions });
          arbiter.decisions++; if (a.overridden) arbiter.overrides++; if (a.shielded) arbiter.shielded++;
          chosen = candidates[a.candidateIndex]; resourceIndex = a.resourceIndex; action = a.candidateIndex * RESOURCES + resourceIndex;
        }
      }
      const resource = RESOURCE[resourceIndex], n = chosen.node;
      resourceCounts[resourceIndex]++;
      const delay = (chosen.rtt / 2 + chosen.queue * 72 + 12) / resource;
      packetDelay += delay; resourceSum += resource; riskSum += chosen.risk; hops++;
      const interference = clamp(this.queue[n] * .12, 0, .12);
      const maliciousDrop = n === this.attackNode ? this.attackDrop : 0;
      // Power may improve delivery probability, but the benefit is deliberately
      // modest so the agent must trade it against energy and delay.
      const successP = clamp(chosen.prr * (1 - interference) + (resource - 1) * .025, .02, .995);
      const transmitted = r() < successP;
      const arrival = transmitted && !(n === this.attackNode && r() < this.attackDrop);
      const delayWeight = .6 + this.urgency * 2.5;
      // Lower urgency favors energy saving; high urgency makes faster service
      // worth the additional resource cost. This cost is calibrated in reward
      // units (not a claim about real radio joules).
      const resourceCost = (resource - .65) * (.05 + .40 * (1 - this.urgency));
      let stepReward = this.rewardMode === "fuzzy"
        ? fuzzyReward.stepReward({ delayMs: delay, risk: chosen.risk, resourceCost, urgency: this.urgency })
        : -.02 - delay * delayWeight / 900 - chosen.risk * .20 - resourceCost;
      const done = !arrival || n === 5 || hops >= 5;
      if (!arrival) { stepReward -= .75; failedAt = n; }
      else if (n === 5) { delivered = true; stepReward += 1.0 - packetDelay / 700; }
      this.queue[node] = clamp(this.queue[node] + .035 * resource - .04, 0, 1);
      this.queue[n] = clamp(this.queue[n] + .07 * resource - .03, 0, 1);
      if (policy !== "fuzzy") transitions.push({ obs, mask, global, action, oldLogp, reward: stepReward, done });
      this.evidence[n]++;
      this.trust[n] = clamp(this.trust[n] + (arrival ? .035 : -.20), .05, .99);
      path.push(n); node = n;
      if (!arrival) break;
    }
    if (!delivered && hops >= 5 && !failedAt) failedAt = node;
    if (transitions.length && !transitions[transitions.length - 1].done) transitions[transitions.length - 1].done = true;
    // Team reward is shared across all forwarding agents for this packet.
    if (transitions.length) {
      const team = delivered ? .20 : -.12;
      for (const t of transitions) t.reward += team;
    }
    return { delivered, arbiter, delay: delivered ? packetDelay : null, hops, resource: hops ? resourceSum / hops : 0, resourceCounts, risk: hops ? riskSum / hops : 0, path, failedAt, transitions };
  }
  runEpisode(policy, packets = 16, greedy = false, options = {}) {
    const transitions = [], stats = { attackKind: this.attackKind, generated: packets, delivered: 0, delays: [], hops: 0, resource: 0, resourceLevels:[0,0,0], risk: 0, attacks: this.attackNode ? 1 : 0, attackDetected: 0, attackerHops: 0, arbiterDecisions: 0, arbiterOverrides: 0, arbiterShielded: 0 };
    for (let p = 0; p < packets; p++) {
      this.packets = p; this.urgency = this.random();
      const result = this.stepPacket(policy, greedy, options);
      stats.arbiterDecisions += result.arbiter.decisions; stats.arbiterOverrides += result.arbiter.overrides; stats.arbiterShielded += result.arbiter.shielded;
      if (this.attackNode && result.path.includes(this.attackNode)) stats.attackerHops++;
      if (result.delivered) { stats.delivered++; stats.delays.push(result.delay); }
      if (result.failedAt === this.attackNode && this.attackNode) stats.attackDetected++;
      stats.hops += result.hops; stats.resource += result.resource; stats.risk += result.risk;
      for(let i=0;i<3;i++)stats.resourceLevels[i]+=result.resourceCounts[i];
      transitions.push(...result.transitions);
    }
    stats.pdr = stats.delivered / packets;
    stats.meanDelay = stats.delays.length ? stats.delays.reduce((a, b) => a + b, 0) / stats.delays.length : null;
    stats.meanHops = stats.hops / packets; stats.meanResource = stats.resource / packets; stats.meanRisk = stats.risk / packets;stats.resourceActionCount=stats.resourceLevels.reduce((a,b)=>a+b,0);
    return { transitions, stats };
  }
}
module.exports = { RoutingEnv, LINKS, BASE_PRR };
