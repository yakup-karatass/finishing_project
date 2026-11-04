"use strict";
const fs=require("node:fs"),path=require("node:path");
const data=path.resolve(process.argv[2]||path.join(__dirname,"..","data"));
const files=fs.readdirSync(data).filter(f=>/^(?:mappo|baseline)-fuzzy_(?:main|compact|geo)-M2-\d+-\d{8}-\d{6}-node-\d+\.jsonl$/.test(f));
const runs=new Map();
for(const file of files){
  const m=file.match(/^((?:mappo|baseline)-fuzzy_(?:main|compact|geo)-M2-\d+-\d{8}-\d{6})-node-(\d+)\.jsonl$/),runId=m[1];
  const lines=fs.readFileSync(path.join(data,file),"utf8").trim().split(/\r?\n/).filter(Boolean);
  const summary=lines.map(l=>JSON.parse(l)).map(x=>x.event).find(x=>x.type==="summary");
  if(!summary)continue;
  if(!["mappo","fuzzy_only"].includes(summary.policy))continue;
  if(!runs.has(runId))runs.set(runId,[]);runs.get(runId).push(summary);
}
const rows=[];
for(const [runId,nodes] of runs){
  if(nodes.length!==5)throw new Error(`${runId}: expected five node summaries, found ${nodes.length}`);
  const source=nodes.find(n=>n.node===1),destination=nodes.find(n=>n.node===5);if(!source||source.generated<=0)throw new Error(`${runId}: missing source traffic`);
  if(source.durationSeconds!==20)continue;
  const arch=source.arch,control=nodes.reduce((s,n)=>s+n.controlTx,0),dataBytes=nodes.reduce((s,n)=>s+n.dataTx,0);
  const resourceActions=nodes.reduce((s,n)=>s+n.resourceActions,0),resourceShareSum=nodes.reduce((s,n)=>s+n.resourceShareSum,0);
  const levels=nodes.reduce((a,n)=>a.map((v,i)=>v+((n.resourceLevels||[])[i]||0)),[0,0,0]);
  const levelTotal=levels.reduce((a,b)=>a+b,0)||1;
  rows.push({run_id:runId,architecture:arch,policy:source.policy,duration_seconds:source.durationSeconds,node_summaries:nodes.length,generated:source.generated,acked:source.ackReceived,pdr:source.ackReceived/Math.max(1,source.generated),delivered:destination?.delivered??0,mean_delay_ms:destination?.meanDelayMs??null,p95_delay_ms:destination?.p95DelayMs??null,mean_hops_per_delivered:destination?.delivered?destination.hops/destination.delivered:null,control_tx_bytes:control,data_tx_bytes:dataBytes,total_node_state_bytes:nodes.reduce((s,n)=>s+(n.stateBytes||0),0),fuzzy_evaluations:nodes.reduce((s,n)=>s+(n.fuzzyEvalCount||0),0),resource_actions:resourceActions,mean_resource_share:resourceShareSum/Math.max(1,resourceActions),resource_low_fraction:levels[0]/levelTotal,resource_normal_fraction:levels[1]/levelTotal,resource_high_fraction:levels[2]/levelTotal,mean_security_risk:nodes.reduce((s,n)=>s+(n.meanSecurityRisk||0),0)/nodes.length,mean_network_suitability:nodes.reduce((s,n)=>s+(n.meanNetworkSuitability||0),0)/nodes.length});
}
const latest=[];
for(const group of new Set(rows.map(r=>`${r.architecture}|${r.policy}`)))latest.push(...rows.filter(r=>`${r.architecture}|${r.policy}`===group).sort((a,b)=>a.run_id.localeCompare(b.run_id)).slice(-3));
rows.splice(0,rows.length,...latest);
rows.sort((a,b)=>a.architecture.localeCompare(b.architecture)||a.run_id.localeCompare(b.run_id));
const columns=Object.keys(rows[0]||{run_id:""});
const csv=[columns.join(","),...rows.map(r=>columns.map(c=>JSON.stringify(r[c]??"")).join(","))].join("\n")+"\n";
fs.writeFileSync(path.join(data,"mappo_live_runs.csv"),csv);
const groups=[...new Map(rows.map(r=>[`${r.architecture}|${r.policy}`,{architecture:r.architecture,policy:r.policy}])).values()];
const summary=groups.map(({architecture,policy})=>{const x=rows.filter(r=>r.architecture===architecture&&r.policy===policy);const avg=k=>x.reduce((s,r)=>s+(r[k]??0),0)/x.length;const sum=k=>x.reduce((s,r)=>s+(r[k]??0),0);return {architecture,policy,repetitions:x.length,generated:sum("generated"),acked:sum("acked"),pooled_pdr:sum("acked")/Math.max(1,sum("generated")),delivered:sum("delivered"),mean_delay_ms:avg("mean_delay_ms"),mean_p95_delay_ms:avg("p95_delay_ms"),mean_hops_per_delivered:avg("mean_hops_per_delivered"),mean_control_tx_bytes:avg("control_tx_bytes"),mean_data_tx_bytes:avg("data_tx_bytes"),mean_state_bytes:avg("total_node_state_bytes"),mean_resource_share:avg("mean_resource_share"),resource_low_fraction:avg("resource_low_fraction"),resource_normal_fraction:avg("resource_normal_fraction"),resource_high_fraction:avg("resource_high_fraction"),mean_security_risk:avg("mean_security_risk"),mean_network_suitability:avg("mean_network_suitability")};});
const scols=Object.keys(summary[0]||{architecture:""});
fs.writeFileSync(path.join(data,"mappo_live_summary.csv"),[scols.join(","),...summary.map(r=>scols.map(c=>JSON.stringify(r[c]??"")).join(","))].join("\n")+"\n");
console.table(summary);console.log(`Wrote ${rows.length} live runs across ${groups.length} architecture/policy groups.`);
