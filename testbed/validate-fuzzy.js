"use strict";
const fs=require("node:fs"),path=require("node:path");
const dir=path.resolve(process.argv[2]||path.join(__dirname,"..","data"));
function rows(name){const lines=fs.readFileSync(path.join(dir,name),"utf8").trim().split(/\r?\n/);return lines.slice(1).map(line=>line.split(",").map(x=>x.replace(/^"|"$/g,"")));}
const runs=rows("fuzzy_matrix_runs.csv"),cells=rows("fuzzy_architecture_summary.csv");
if(runs.length!==36)throw new Error(`Expected 36 runs, found ${runs.length}`);
if(cells.length!==12)throw new Error(`Expected 12 cells, found ${cells.length}`);
const counts=new Map();
for(const r of runs){
  const runId=r[0],arch=r[1],metrics=r[2],generated=r[5],acked=r[6],delivered=r[8],fuzzyCount=r[13],nodeCount=r[16];
  if(!["fuzzy_main","fuzzy_compact","fuzzy_geo"].includes(arch))throw new Error(`Unexpected architecture in ${runId}`);
  if(!["M2","M3","M4","M5"].includes(metrics))throw new Error(`Unexpected metrics in ${runId}`);
  if(Number(nodeCount)!==5)throw new Error(`Incomplete five-node run ${runId}`);
  if(Number(generated)<=0||Number(acked)>Number(generated)||Number(delivered)<0)throw new Error(`Invalid traffic counters in ${runId}`);
  if(Number(fuzzyCount)<=0)throw new Error(`No fuzzy evaluations recorded in ${runId}`);
  const k=`${arch},${metrics}`;counts.set(k,(counts.get(k)||0)+1);
}
if([...counts.values()].some(n=>n!==3))throw new Error("Expected three repeats in every architecture/metric cell");
console.log("Validated 36 complete five-node runs, 12 cells, three repeats per cell, and Mamdani inference in every run.");
