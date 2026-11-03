"use strict";
const fs=require("node:fs"), path=require("node:path");
const dir=path.resolve(process.argv[2]||path.join(__dirname,"..","data"));
const out=path.resolve(process.argv[3]||path.join(dir,"summary.csv"));
const runs=new Map();
for(const name of fs.readdirSync(dir).filter(n=>n.endsWith(".jsonl"))){
  const match=name.match(/^(.*)-node-(\d+)\.jsonl$/); if(!match)continue;
  const runId=match[1];
  for(const line of fs.readFileSync(path.join(dir,name),"utf8").split(/\r?\n/).filter(Boolean)){
    let row;try{row=JSON.parse(line)}catch{continue}
    if(!row.event)continue;
    if(!runs.has(runId))runs.set(runId,{runId,arch:row.event.arch,metrics:row.event.metrics,nodes:new Map(),discoveryEvents:0,routesFound:0});
    const run=runs.get(runId);
    if(row.event.type==="discovery"&&Number(match[2])===1){run.discoveryEvents++;run.routesFound+=row.event.routes||0;}
    if(row.event.type==="summary")run.nodes.set(Number(match[2]),row.event);
  }
}
const headers=["run_id","architecture","metrics","source_discoveries","source_routes_found","source_generated","source_acked","pdr","destination_delivered","mean_delay_ms","p95_delay_ms","goodput_payload_bytes","control_tx_bytes","estimated_wire_io_bytes","neighbor_state_bytes_sum","node_summaries"];
const quote=v=>'"'+String(v??"").replaceAll('"','""')+'"';
const lines=[headers.join(",")];
for(const r of [...runs.values()].sort((a,b)=>a.runId.localeCompare(b.runId))){
  const s=r.nodes.get(1)||{}, d=r.nodes.get(5)||{};
  const controlTx=[...r.nodes.values()].reduce((n,x)=>n+(x.controlTx||0),0);
  const state=[...r.nodes.values()].reduce((n,x)=>n+(x.stateBytes||0),0);
  const wire=[...r.nodes.values()].reduce((n,x)=>n+(x.estimatedUdpWireBytes||0),0);
  lines.push([r.runId,r.arch,r.metrics,r.discoveryEvents,r.routesFound,s.generated,s.ackReceived,s.pdr,d.delivered,d.meanDelayMs,d.p95DelayMs,d.goodputPayloadBytes,controlTx,wire,state,r.nodes.size].map(quote).join(","));
}
fs.mkdirSync(path.dirname(out),{recursive:true});fs.writeFileSync(out,lines.join("\r\n")+"\r\n");
console.log(`Wrote ${runs.size} completed runs to ${out}`);
