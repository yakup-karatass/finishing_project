"use strict";
const fs=require("node:fs"),path=require("node:path");
const dir=path.resolve(process.argv[2]||path.join(__dirname,"..","data"));
const perRun=path.join(dir,"fuzzy_matrix_runs.csv"),aggregate=path.join(dir,"fuzzy_architecture_summary.csv");
const runs=new Map();
for(const name of fs.readdirSync(dir).filter(n=>n.endsWith(".jsonl"))){
  const m=name.match(/^(fuzzy-(fuzzy_main|fuzzy_compact|fuzzy_geo)-M[2-5]-\d+-\d{8}-\d{6})-node-(\d+)\.jsonl$/);if(!m)continue;
  const [,runId,architecture,nodeText]=m,node=Number(nodeText);
  if(!runs.has(runId))runs.set(runId,{runId,architecture,metrics:runId.match(/-M[2-5]-/)[0].slice(1,-1),nodes:new Map(),discoveries:0,routesFound:0});
  const run=runs.get(runId);
  for(const line of fs.readFileSync(path.join(dir,name),"utf8").split(/\r?\n/).filter(Boolean)){
    let row;try{row=JSON.parse(line)}catch{continue}const e=row.event;if(!e)continue;
    if(e.type==="summary"){run.nodes.set(node,e);run.duration=e.durationSeconds;}
    if(e.type==="discovery"&&node===1){run.discoveries++;run.routesFound+=e.routes||0;}
  }
}
const runsOut=["run_id,architecture,metrics,discoveries,routes_found,generated,acked,pdr,delivered,mean_delay_ms,p95_delay_ms,control_tx_bytes,neighbor_state_bytes,fuzzy_evaluations,mean_security_risk,mean_network_suitability,node_summaries"].map(x=>x);
const complete=[...runs.values()].filter(r=>r.nodes.size===5&&r.duration===20).sort((a,b)=>a.runId.localeCompare(b.runId));
// Keep the latest three 20-second repetitions per cell. This excludes an
// earlier interrupted/retried attempt and short smoke runs from the matrix.
const good=[];
for(const cell of new Set(complete.map(r=>`${r.architecture}|${r.metrics}`)))
  good.push(...complete.filter(r=>`${r.architecture}|${r.metrics}`===cell).slice(-3));
const quote=x=>'"'+String(x??"").replaceAll('"','""')+'"';
for(const r of good){
  const src=r.nodes.get(1)||{},dst=r.nodes.get(5)||{},nodes=[...r.nodes.values()];
  const count=nodes.reduce((s,n)=>s+(n.fuzzyEvalCount||0),0),risk=nodes.reduce((s,n)=>s+(n.meanSecurityRisk||0)*(n.fuzzyEvalCount||0),0),suit=nodes.reduce((s,n)=>s+(n.meanNetworkSuitability||0)*(n.fuzzyEvalCount||0),0);
  const row=[r.runId,r.architecture,r.metrics,r.discoveries,r.routesFound,src.generated,src.ackReceived,src.pdr,dst.delivered,dst.meanDelayMs,dst.p95DelayMs,nodes.reduce((s,n)=>s+(n.controlTx||0),0),nodes.reduce((s,n)=>s+(n.stateBytes||0),0),count,count?risk/count:null,count?suit/count:null,nodes.length];
  runsOut.push(row.map(quote).join(","));r.derived={generated:src.generated||0,acked:src.ackReceived||0,delivered:dst.delivered||0,pdr:src.pdr??0,delay:dst.meanDelayMs,p95:dst.p95DelayMs,control:nodes.reduce((s,n)=>s+(n.controlTx||0),0),state:nodes.reduce((s,n)=>s+(n.stateBytes||0),0),fuzzyCount:count,risk:count?risk/count:null,suit:count?suit/count:null};
}
fs.writeFileSync(perRun,runsOut.join("\r\n")+"\r\n");
const keys=[...new Set(good.map(r=>`${r.architecture},${r.metrics}`))].sort();
const agg=["architecture,metrics,repetitions,generated,acked,pooled_pdr,mean_run_pdr,delivered,mean_delay_ms,mean_run_p95_ms,mean_control_tx_bytes,control_bytes_per_delivered,mean_state_bytes,mean_fuzzy_evaluations,mean_security_risk,mean_network_suitability,run_pdr_min,run_pdr_max"];
for(const key of keys){const [architecture,metrics]=key.split(","),rs=good.filter(r=>r.architecture===architecture&&r.metrics===metrics),sum=k=>rs.reduce((s,r)=>s+(r.derived[k]||0),0),avg=k=>sum(k)/Math.max(1,rs.length),generated=sum("generated"),delivered=sum("delivered");
  const values=[architecture,metrics,rs.length,generated,sum("acked"),sum("acked")/Math.max(1,generated),avg("pdr"),delivered,avg("delay"),avg("p95"),avg("control"),sum("control")/Math.max(1,delivered),avg("state"),avg("fuzzyCount"),avg("risk"),avg("suit"),Math.min(...rs.map(r=>r.derived.pdr)),Math.max(...rs.map(r=>r.derived.pdr))];
  agg.push(values.map(quote).join(","));
}
fs.writeFileSync(aggregate,agg.join("\r\n")+"\r\n");
console.log(`Wrote ${good.length} five-node runs to ${perRun}; ${keys.length} architecture/metric aggregates to ${aggregate}`);
