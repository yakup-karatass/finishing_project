"use strict";
// Trains the Fuzzy-MAPPO method and its ablations on the v2 attack model.
//   mappo_v2          linear actor, linear reward, no gate   (first method retrained on v2 env)
//   mappo_v2_freward  + fuzzy reward only                    (option 1)
//   mappo_v2_gate     + fuzzy action gate only               (option 2)
//   fmappo_anfis      ANFIS fuzzy actor only                 (option 3)
//   fmappo_anfis_gate ANFIS actor + fuzzy gate                (options 2+3)
//   fmappo_full       ANFIS actor + fuzzy gate + fuzzy reward (options 1+2+3)
// Env: FMAPPO_VARIANTS=a,b  FMAPPO_ARCHS=fuzzy_main  MAPPO_UPDATES  MAPPO_SEED  FMAPPO_MODEL_DIR
const fs = require("node:fs");
const path = require("node:path");
const { MAPPO } = require("./mappo");
const { FMAPPO } = require("./fmappo");
const { RoutingEnv } = require("./routing-env");
const { describeRules } = require("../testbed/fmappo-core");

const VARIANTS = {
  mappo_v2:         { actor: "linear", gateBeta: 0, reward: "linear" },
  mappo_v2_freward: { actor: "linear", gateBeta: 0, reward: "fuzzy" },
  mappo_v2_gate:    { actor: "linear", gateBeta: 4, reward: "linear" },
  fmappo_anfis:     { actor: "anfis",  gateBeta: 0, reward: "linear" },
  fmappo_anfis_gate:{ actor: "anfis",  gateBeta: 4, reward: "linear" },
  fmappo_full:      { actor: "anfis",  gateBeta: 4, reward: "fuzzy" }
};
const list = (v, all) => (v ? v.split(",").map(s => s.trim()).filter(Boolean) : all);
const variants = list(process.env.FMAPPO_VARIANTS, Object.keys(VARIANTS));
const architectures = list(process.env.FMAPPO_ARCHS, ["fuzzy_main", "fuzzy_compact", "fuzzy_geo"]);
const updates = Number(process.env.MAPPO_UPDATES || 1024);
const episodesPerUpdate = Number(process.env.MAPPO_EPISODES_PER_UPDATE || 16);
const packetsPerEpisode = Number(process.env.MAPPO_PACKETS_PER_EPISODE || 16);
const seed = Number(process.env.MAPPO_SEED || 4952026);
const outRoot = path.resolve(process.env.FMAPPO_MODEL_DIR || path.join(__dirname, "..", "models", "fmappo"));

for (const name of variants) {
  const cfg = VARIANTS[name]; if (!cfg) throw new Error(`Unknown variant ${name}`);
  const outDir = path.join(outRoot, name); fs.mkdirSync(outDir, { recursive: true });
  for (let ai = 0; ai < architectures.length; ai++) {
    const architecture = architectures[ai], s0 = seed + ai * 1000;
    const policy = cfg.actor === "anfis" ? new FMAPPO(s0, { gateBeta: cfg.gateBeta }) : new MAPPO(s0, { gateBeta: cfg.gateBeta });
    const started = Date.now(), curve = [];
    let transitions = 0, window = { g: 0, d: 0 };
    for (let update = 0; update < updates; update++) {
      const episodes = [];
      for (let e = 0; e < episodesPerUpdate; e++) {
        const env = new RoutingEnv(architecture, seed + ai * 1_000_000 + update * episodesPerUpdate + e, { attackModel: "v2", reward: cfg.reward });
        const result = env.runEpisode(policy, packetsPerEpisode, false);
        episodes.push(result.transitions); transitions += result.transitions.length;
        window.g += result.stats.generated; window.d += result.stats.delivered;
      }
      const loss = policy.update(episodes);
      if ((update + 1) % 64 === 0 || update + 1 === updates) {
        curve.push({ update: update + 1, trainPdr: window.d / window.g, policyLoss: loss.policyLoss, valueLoss: loss.valueLoss });
        console.log(`${name} ${architecture} update=${update + 1}/${updates} trainPDR=${(100 * window.d / window.g).toFixed(1)}% policyLoss=${loss.policyLoss.toFixed(4)}`);
        window = { g: 0, d: 0 };
      }
    }
    const meta = { variant: name, config: cfg, attackModel: "v2", updates, episodesPerUpdate, packetsPerEpisode, seed: s0, transitions, trainingSeconds: (Date.now() - started) / 1000, curve };
    const json = cfg.actor === "anfis" ? policy.toJSON(architecture, { training: meta, ruleTable: describeRules(policy.params) }) : { ...policy.toJSON(architecture), training: meta };
    const file = path.join(outDir, `model-${architecture}.json`);
    fs.writeFileSync(file, JSON.stringify(json) + "\n");
    console.log(`saved ${file} (${meta.trainingSeconds.toFixed(1)} s)`);
  }
}
