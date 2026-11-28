"use strict";
// Behavioral checks for the post-RL fuzzy arbiter. Run: node testbed/validate-arbiter.js
const assert = require("node:assert/strict");
const { arbitrate, override } = require("./fuzzy-arbiter");

const flat = candidateProbs => candidateProbs.flatMap(p => [0, p, 0]);

// 1. Confident MAPPO pick with low risk is accepted unchanged.
let r = arbitrate({ probabilities: flat([.9, .1]), candidates: [{ risk: .2, fuzzyScore: .5 }, { risk: .2, fuzzyScore: .8 }] });
assert.equal(r.candidateIndex, 0); assert.equal(r.overridden, false);

// 2. MAPPO picks a high-risk node while a safe one exists: shield removes it.
r = arbitrate({ probabilities: flat([.95, .05]), candidates: [{ risk: .85, fuzzyScore: .1 }, { risk: .25, fuzzyScore: .6 }] });
assert.equal(r.candidateIndex, 1); assert.equal(r.shielded, true);

// 3. Uncertain MAPPO pick that is riskier than an alternative is overridden.
r = arbitrate({ probabilities: flat([.55, .45]), candidates: [{ risk: .62, fuzzyScore: .2 }, { risk: .2, fuzzyScore: .7 }] });
assert.equal(r.candidateIndex, 1); assert.equal(r.overridden, true);

// 4. All candidates high risk: shield cannot help, still returns a valid index.
r = arbitrate({ probabilities: flat([.3, .7]), candidates: [{ risk: .9, fuzzyScore: .05 }, { risk: .8, fuzzyScore: .1 }] });
assert.ok(r.candidateIndex === 0 || r.candidateIndex === 1);

// 5. Single candidate passes through.
r = arbitrate({ probabilities: [.2, .5, .3], candidates: [{ risk: .9, fuzzyScore: 0 }] });
assert.equal(r.candidateIndex, 0); assert.equal(r.resourceIndex, 1);

// 6. Override output is monotone in risk gap.
assert.ok(override({ confidence: .5, pickRisk: .4, riskGap: 1 }) > override({ confidence: .5, pickRisk: .4, riskGap: 0 }));

console.log("fuzzy-arbiter: 6 checks passed");
