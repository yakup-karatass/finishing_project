"use strict";
const fs = require("node:fs");
const path = require("node:path");
const { MAPPO } = require("./mappo");
const { RoutingEnv } = require("./routing-env");

const architectures = ["fuzzy_main", "fuzzy_compact", "fuzzy_geo"];
const updates = Number(process.env.MAPPO_UPDATES || 1024);
const episodesPerUpdate = Number(process.env.MAPPO_EPISODES_PER_UPDATE || 16);
const packetsPerEpisode = Number(process.env.MAPPO_PACKETS_PER_EPISODE || 16);
const seed = Number(process.env.MAPPO_SEED || 4952026);
const outDir = path.resolve(process.env.MAPPO_MODEL_DIR || path.join(__dirname, "..", "models"));
fs.mkdirSync(outDir, { recursive: true });

for (let ai = 0; ai < architectures.length; ai++) {
  const architecture = architectures[ai], policy = new MAPPO(seed + ai * 1000);
  let transitionCount = 0, lastLoss = null;
  const started = Date.now();
  for (let update = 0; update < updates; update++) {
    const episodes = [];
    for (let e = 0; e < episodesPerUpdate; e++) {
      const env = new RoutingEnv(architecture, seed + ai * 1_000_000 + update * episodesPerUpdate + e);
      const result = env.runEpisode(policy, packetsPerEpisode, false);
      episodes.push(result.transitions); transitionCount += result.transitions.length;
    }
    lastLoss = policy.update(episodes);
    if ((update + 1) % 128 === 0 || update + 1 === updates) {
      console.log(`${architecture} update=${update + 1}/${updates} transitions=${transitionCount} policyLoss=${lastLoss.policyLoss.toFixed(4)} valueLoss=${lastLoss.valueLoss.toFixed(4)}`);
    }
  }
  const modelPath = path.join(outDir, `mappo-${architecture}.json`);
  fs.writeFileSync(modelPath, JSON.stringify(policy.toJSON(architecture)) + "\n");
  console.log(`saved ${modelPath} elapsedSeconds=${((Date.now() - started) / 1000).toFixed(1)}`);
}
