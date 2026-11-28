"use strict";
// Synthetic held-out comparison of the first method (Fuzzy -> linear MAPPO,
// models/mappo-*.json) against Fuzzy-MAPPO and its ablations, on the v2
// attack model (route-attraction blackhole + variable grayhole).
const fs = require("node:fs");
const path = require("node:path");
const { MAPPO } = require("./mappo");
const { FMAPPO } = require("./fmappo");
const { RoutingEnv } = require("./routing-env");

const architectures = ["fuzzy_main", "fuzzy_compact", "fuzzy_geo"];
const episodes = Number(process.env.MAPPO_EVAL_EPISODES || 2000);
const packets = Number(process.env.MAPPO_EVAL_PACKETS || 20);
const baseSeed = Number(process.env.MAPPO_EVAL_SEED || 9100000); // disjoint from training seeds
const root = path.join(__dirname, "..");
const variants = ["mappo_v2", "mappo_v2_freward", "mappo_v2_gate", "fmappo_anfis", "fmappo_anfis_gate", "fmappo_full"];

function loadLinear(file) {
  const m = JSON.parse(fs.readFileSync(file, "utf8")), p = new MAPPO(1, { gateBeta: m.gateBeta || 0 });
  p.actor.set(m.actor); p.actorBias.set(m.actorBias); p.critic.set(m.critic); p.criticBias = m.criticBias; return p;
}
function loadAny(file) {
  const m = JSON.parse(fs.readFileSync(file, "utf8"));
  return m.algorithm.startsWith("FMAPPO") ? FMAPPO.fromJSON(m) : loadLinear(file);
}
function aggregate(arch, policy, results) {
  const sum = (rs, k) => rs.reduce((s, r) => s + r[k], 0);
  const pdr = rs => sum(rs, "generated") ? sum(rs, "delivered") / sum(rs, "generated") : null;
  const by = kind => results.filter(r => r.attackKind === kind);
  const attacked = results.filter(r => r.attacks);
  const delays = results.flatMap(r => r.delays).sort((a, b) => a - b);
  const res = results.reduce((a, r) => a.map((x, i) => x + r.resourceLevels[i]), [0, 0, 0]), rt = res.reduce((a, b) => a + b, 0) || 1;
  return {
    architecture: arch, policy, episodes: results.length, pdr: pdr(results), pdrBenign: pdr(by("none")),
    pdrBlackhole: pdr(by("blackhole")), pdrGrayhole: pdr(by("grayhole")),
    attackerPathRate: attacked.length ? sum(attacked, "attackerHops") / sum(attacked, "generated") : null,
    meanDelayMs: delays.length ? delays.reduce((a, b) => a + b, 0) / delays.length : null,
    p95DelayMs: delays.length ? delays[Math.min(delays.length - 1, Math.floor(delays.length * .95))] : null,
    meanHops: sum(results, "meanHops") / results.length, meanResource: sum(results, "meanResource") / results.length,
    resourceLevels: res.map(x => x / rt), meanRisk: sum(results, "meanRisk") / results.length
  };
}
const rows = [];
for (let ai = 0; ai < architectures.length; ai++) {
  const arch = architectures[ai];
  const policies = [["fuzzy_only", "fuzzy"], ["mappo_v1 (first method)", loadLinear(path.join(root, "models", `mappo-${arch}.json`))]];
  for (const v of variants) {
    const file = path.join(root, "models", "fmappo", v, `model-${arch}.json`);
    if (fs.existsSync(file)) policies.push([v, loadAny(file)]);
  }
  for (const [name, policy] of policies) {
    const results = [];
    for (let ep = 0; ep < episodes; ep++) results.push(new RoutingEnv(arch, baseSeed + ai * 1_000_000 + ep, { attackModel: "v2" }).runEpisode(policy, packets, true).stats);
    rows.push(aggregate(arch, name, results));
  }
}
const out = path.resolve(process.env.FMAPPO_RESULT || path.join(root, "results", "fmappo_synthetic_evaluation.json"));
fs.writeFileSync(out, JSON.stringify({ protocol: "synthetic stochastic forwarding env, attackModel v2 (30% episodes: route-attraction blackhole or 30-80% grayhole on node 2 or 3), greedy policies, held-out seeds", seed: baseSeed, episodes, packetsPerEpisode: packets, rows }, null, 2) + "\n");
const pct = x => x == null ? "-" : (100 * x).toFixed(2) + "%";
console.table(rows.map(r => ({ arch: r.architecture, policy: r.policy, PDR: pct(r.pdr), benign: pct(r.pdrBenign), blackhole: pct(r.pdrBlackhole), grayhole: pct(r.pdrGrayhole), attackerPath: pct(r.attackerPathRate), delayMs: r.meanDelayMs?.toFixed(1), resource: r.meanResource.toFixed(2) })));
console.log(`saved ${out}`);
