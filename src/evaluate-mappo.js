"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { MAPPO } = require("./mappo");
const { RoutingEnv } = require("./routing-env");

const architectures = ["fuzzy_main", "fuzzy_compact", "fuzzy_geo"];
const episodes = Number(process.env.MAPPO_EVAL_EPISODES || 2000);
const packets = Number(process.env.MAPPO_EVAL_PACKETS || 20);
const baseSeed = Number(process.env.MAPPO_EVAL_SEED || 900000);
const modelDir = path.resolve(process.env.MAPPO_MODEL_DIR || path.join(__dirname, "..", "models"));
const rows = [];
function aggregate(arch, policyName, results) {
  const delivered = results.reduce((s, r) => s + r.delivered, 0), generated = results.reduce((s, r) => s + r.generated, 0);
  const delays = results.flatMap(r => r.delays).sort((a, b) => a - b);
  const resources = results.reduce((a, r) => a.map((x, i) => x + r.resourceLevels[i]), [0,0,0]);
  const resourceTotal = resources.reduce((a,b)=>a+b,0)||1;
  return {
    architecture: arch, policy: policyName, episodes: results.length, generated, delivered,
    pdr: delivered / generated,
    meanDelayMs: delays.length ? delays.reduce((s, x) => s + x, 0) / delays.length : null,
    p95DelayMs: delays.length ? delays[Math.min(delays.length - 1, Math.floor(delays.length * .95))] : null,
    meanHops: results.reduce((s, r) => s + r.meanHops, 0) / results.length,
    meanResource: results.reduce((s, r) => s + r.meanResource, 0) / results.length,
    resourceLowFraction: resources[0] / resourceTotal, resourceNormalFraction: resources[1] / resourceTotal, resourceHighFraction: resources[2] / resourceTotal,
    meanRisk: results.reduce((s, r) => s + r.meanRisk, 0) / results.length,
    attackEpisodes: results.reduce((s, r) => s + r.attacks, 0),
    attackFailedPackets: results.reduce((s, r) => s + r.attackDetected, 0)
  };
}
for (let ai = 0; ai < architectures.length; ai++) {
  const arch = architectures[ai], modelPath = path.join(modelDir, `mappo-${arch}.json`);
  const serialized = JSON.parse(fs.readFileSync(modelPath, "utf8"));
  if (serialized.algorithm !== "MAPPO-shared-actor-centralized-critic" || serialized.architecture !== arch) throw new Error(`Invalid MAPPO model: ${modelPath}`);
  const policy = new MAPPO(1); policy.actor.set(serialized.actor); policy.actorBias.set(serialized.actorBias); policy.critic.set(serialized.critic); policy.criticBias = serialized.criticBias;
  const rlResults = [], fuzzyResults = [];
  for (let ep = 0; ep < episodes; ep++) {
    const seed = baseSeed + ai * 1_000_000 + ep;
    rlResults.push(new RoutingEnv(arch, seed).runEpisode(policy, packets, true).stats);
    fuzzyResults.push(new RoutingEnv(arch, seed).runEpisode("fuzzy", packets, true).stats);
  }
  rows.push(aggregate(arch, "fuzzy_only", fuzzyResults), aggregate(arch, "mappo_fuzzy", rlResults));
}
const out = path.resolve(process.env.MAPPO_RESULT || path.join(__dirname, "..", "results", "mappo_evaluation.json"));
fs.mkdirSync(path.dirname(out), { recursive: true });
fs.writeFileSync(out, JSON.stringify({
  protocol: "synthetic stochastic forwarding environment; Mamdani outputs feed a parameter-shared decentralized actor with centralized critic during training",
  seed: baseSeed, episodes, packetsPerEpisode: packets, rows
}, null, 2) + "\n");
console.table(rows.map(r => ({ architecture: r.architecture, policy: r.policy, PDR: (100 * r.pdr).toFixed(2) + "%", delayMs: r.meanDelayMs?.toFixed(2), hops: r.meanHops.toFixed(2), resource: r.meanResource.toFixed(2), resourceLow: (100*r.resourceLowFraction).toFixed(1)+"%", resourceNormal:(100*r.resourceNormalFraction).toFixed(1)+"%", resourceHigh:(100*r.resourceHighFraction).toFixed(1)+"%", risk: r.meanRisk.toFixed(3) })));
console.log(`saved ${out}`);
