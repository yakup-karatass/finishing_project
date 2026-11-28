"use strict";

// Mamdani min-max inference with centroid defuzzification. All inputs are
// normalized to [0, 1]; outputs are normalized crisp scores in [0, 1].
const clamp = x => Math.max(0, Math.min(1, Number.isFinite(Number(x)) ? Number(x) : 0));
function trap(x, [a,b,c,d]) {
  if (x < a || x > d) return 0;
  if (x >= b && x <= c) return 1;
  if (x < b) return b === a ? 1 : (x-a)/(b-a);
  return d === c ? 1 : (d-x)/(d-c);
}
const sets = {
  input: {
    low: [0,0,.25,.5], medium: [.25,.45,.55,.75], high: [.5,.75,1,1]
  },
  risk: {
    low: [0,0,.18,.4], medium: [.25,.42,.58,.75], high: [.6,.82,1,1]
  },
  suitability: {
    poor: [0,0,.2,.42], fair: [.28,.45,.58,.76], good: [.6,.8,1,1]
  }
};
const mu = (name, x) => trap(clamp(x), sets.input[name]);
function infer(inputs, rules, outputSet) {
  const xs = Array.from({length:1001}, (_,i)=>i/1000), aggregate = new Float64Array(xs.length);
  for (const rule of rules) {
    const strength = Math.min(...rule.when.map(([key,label])=>mu(label,inputs[key])));
    if (!strength) continue;
    const mf = sets[outputSet][rule.then];
    for (let i=0;i<xs.length;i++) aggregate[i]=Math.max(aggregate[i],Math.min(strength,trap(xs[i],mf)));
  }
  let area=0,moment=0;
  for(let i=0;i<xs.length;i++){area+=aggregate[i];moment+=aggregate[i]*xs[i];}
  return area ? moment/area : .5;
}

// Security risk: uncertain evidence alone is neutral; corroborated low trust
// or poor report consistency increases risk.
const securityRules = [
  {when:[["trust","low"],["confidence","high"]],then:"high"},
  {when:[["consistency","low"],["confidence","medium"]],then:"high"},
  {when:[["trust","medium"],["confidence","high"]],then:"medium"},
  {when:[["consistency","medium"],["confidence","high"]],then:"medium"},
  {when:[["link","low"],["confidence","high"]],then:"medium"},
  {when:[["trust","high"],["consistency","high"],["link","high"],["confidence","medium"]],then:"low"},
  {when:[["trust","high"],["consistency","high"],["link","high"],["confidence","high"]],then:"low"},
  {when:[["confidence","low"]],then:"medium"}
];
// Network suitability: quality, predicted queue, and progress are the
// measurable Docker inputs. CBR is intentionally not fabricated: Docker's
// bridge does not expose wireless channel-busy ratio.
const networkRules = [
  {when:[["link","low"]],then:"poor"},
  {when:[["queue","high"]],then:"poor"},
  {when:[["progress","low"]],then:"poor"},
  {when:[["link","high"],["queue","low"],["progress","high"]],then:"good"},
  {when:[["link","high"],["queue","medium"],["progress","high"]],then:"good"},
  {when:[["link","medium"],["queue","low"],["progress","high"]],then:"fair"},
  {when:[["link","medium"],["progress","medium"]],then:"fair"},
  {when:[["link","high"],["progress","medium"]],then:"fair"},
  {when:[["queue","medium"],["progress","low"]],then:"poor"}
];
function security(input) { return infer(input,securityRules,"risk"); }
function network(input) { return infer(input,networkRules,"suitability"); }
module.exports={security,network,infer,trap,sets,securityRules,networkRules};
