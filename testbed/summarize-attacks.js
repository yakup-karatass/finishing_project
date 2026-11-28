"use strict";
const fs=require("node:fs"),path=require("node:path");
const dataDir=path.resolve(__dirname,"..","data"),outDir=path.resolve(__dirname,"..","results");
const runAfter=process.argv[2]||process.env.ATTACK_RUN_AFTER||"";
const files=fs.readdirSync(dataDir).filter(f=>/^attack-.*-node-[1-5]\.jsonl$/.test(f));
const grouped=new Map();
for(const file of files){
  const m=/^(attack-.*)-node-(\d+)\.jsonl$/.exec(file);if(!m)continue;
  const runId=m[1],node=Number(m[2]);
  const stamp=/(\d{8}-\d{6})$/.exec(runId)?.[1]||"";
  if(runAfter&&stamp<runAfter)continue;
  let rows;
  try{rows=fs.readFileSync(path.join(dataDir,file),"utf8").trim().split(/\r?\n/).filter(Boolean).map(s=>JSON.parse(s));}catch{continue;}
  const summary=rows.map(x=>x.event).find(e=>e?.type==="summary");if(!summary)continue;
  if(!grouped.has(runId))grouped.set(runId,{runId,nodes:{}});grouped.get(runId).nodes[node]=summary;
}
function runMetrics(run){
  const n=Object.values(run.nodes),src=run.nodes[1],dst=run.nodes[5];
  if(!src||!dst||n.length!==5)return null;
  const add=k=>n.reduce((s,x)=>s+(Number(x[k])||0),0),att=n.filter(x=>x.isAttacker);
  const tp=add("attackRiskTP"),fn=add("attackRiskFN"),fp=add("benignRiskFP"),tn=add("benignRiskTN");
  const dropped=add("attackDropped"),forwarded=add("attackForwarded"),selected=Number(src.attackerSelected)||0;
  const floodSent=add("floodInjected"),floodDelivered=add("floodDelivered");
  const mode=src.attack,den=mode==="blackhole"||mode==="grayhole"?dropped+forwarded:mode==="sinkhole"||mode==="wormhole"?src.generated:mode==="flooding"||mode==="ddos"?floodSent:0;
  const successNumerator=mode==="blackhole"||mode==="grayhole"?dropped:mode==="sinkhole"?selected:mode==="wormhole"?add("wormholeTunnelPackets"):mode==="flooding"||mode==="ddos"?floodDelivered:0;
  const delaySamples=n.flatMap(x=>x.node===5?(x.delays||[]):[]).sort((a,b)=>a-b);
  const fuzzyCount=add("fuzzyEvalCount"),riskSum=n.reduce((s,x)=>s+(Number(x.meanSecurityRisk)||0)*(Number(x.fuzzyEvalCount)||0),0);
  const controlTxBytes=add("controlTx");
  const dataTxBytes=add("dataTx"),controlTxPackets=add("controlTxPackets");
  return {runId:run.runId,architecture:src.arch,policy:src.policy,attack:mode,repeat:/-r(\d+)-/.exec(run.runId)?.[1]||"",durationSeconds:src.durationSeconds,generated:src.generated,ackReceived:src.ackReceived,pdr:Math.max(0,(Number(dst.delivered)||0)-(Number(dst.floodDelivered)||0))/Math.max(1,src.generated),ackBasedPdr:src.ackReceived/Math.max(1,src.generated),uniqueLegitimateDelivered:Math.max(0,(Number(dst.delivered)||0)-(Number(dst.floodDelivered)||0)),meanDelayMs:delaySamples.length?delaySamples.reduce((a,b)=>a+b,0)/delaySamples.length:null,p95DelayMs:delaySamples.length?delaySamples[Math.min(delaySamples.length-1,Math.floor(delaySamples.length*.95))]:null,controlTxBytes,controlTxPackets,dataTxBytes,dataTxPackets:add("dataTxPackets"),controlBytesPerGeneratedPacket:controlTxBytes/Math.max(1,src.generated),controlBytesPerDataByte:controlTxBytes/Math.max(1,dataTxBytes),controlUdpWireBytesPerSecond:(controlTxBytes+28*controlTxPackets)/Math.max(1,src.durationSeconds),stateBytesTotal:add("stateBytes"),maxNodeStateBytes:Math.max(...n.map(x=>Number(x.stateBytes)||0)),attackDropped:dropped,attackForwarded:forwarded,attackInbound:dropped+forwarded,attackerSelected:selected,attackerSelectionRate:src.generated?selected/src.generated:null,attackSuccessRate:den?successNumerator/den:null,fakeRrepSent:add("fakeRrepSent"),floodInjected:add("floodInjected"),floodDelivered:add("floodDelivered"),wormholeTunnelPackets:add("wormholeTunnelPackets"),riskTP:tp,riskFN:fn,riskFP:fp,riskTN:tn,detPrecision:tp/(tp+fp||1),detRecall:tp/(tp+fn||1),detF1:2*tp/(2*tp+fp+fn||1),falsePositiveRate:fp/(fp+tn||1),meanSecurityRisk:fuzzyCount?riskSum/fuzzyCount:null,controlBytesPerSecond:controlTxBytes/Math.max(1,src.durationSeconds),attackerNodes:att.length,arbiterOverrideRate:add("arbiterDecisions")?add("arbiterOverrides")/add("arbiterDecisions"):null,arbiterShieldRate:add("arbiterDecisions")?add("arbiterShielded")/add("arbiterDecisions"):null};
}
const runs=[...grouped.values()].map(runMetrics).filter(Boolean).sort((a,b)=>a.architecture.localeCompare(b.architecture)||a.policy.localeCompare(b.policy)||a.attack.localeCompare(b.attack)||a.repeat-b.repeat);
const keys=["architecture","policy","attack"],groups=new Map();
for(const r of runs){const k=keys.map(x=>r[x]).join("|");if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r);}
const metrics=["pdr","meanDelayMs","p95DelayMs","controlTxBytes","controlBytesPerSecond","controlUdpWireBytesPerSecond","controlBytesPerGeneratedPacket","controlBytesPerDataByte","stateBytesTotal","maxNodeStateBytes","attackSuccessRate","attackerSelectionRate","detPrecision","detRecall","detF1","falsePositiveRate","meanSecurityRisk","attackDropped","fakeRrepSent","floodInjected","floodDelivered","wormholeTunnelPackets","arbiterOverrideRate","arbiterShieldRate"];
const summary=[];
for(const rs of groups.values()){
  const row={architecture:rs[0].architecture,policy:rs[0].policy,attack:rs[0].attack,repeats:rs.length};
  for(const k of metrics){const v=rs.map(r=>r[k]).filter(Number.isFinite);row[k+"Mean"]=v.length?v.reduce((a,b)=>a+b,0)/v.length:null;row[k+"Min"]=v.length?Math.min(...v):null;row[k+"Max"]=v.length?Math.max(...v):null;}
  summary.push(row);
}
const benign=new Map(summary.filter(r=>r.attack==="none").map(r=>[`${r.architecture}|${r.policy}`,r]));
for(const r of summary){const b=benign.get(`${r.architecture}|${r.policy}`);if(!b)continue;r.pdrDeltaVsBenignPp=(r.pdrMean-b.pdrMean)*100;r.meanDelayDeltaVsBenignMs=r.meanDelayMsMean==null||b.meanDelayMsMean==null?null:r.meanDelayMsMean-b.meanDelayMsMean;r.controlOverheadDeltaVsBenignPct=b.controlBytesPerSecondMean?100*(r.controlBytesPerSecondMean/b.controlBytesPerSecondMean-1):null;}
fs.mkdirSync(outDir,{recursive:true});
fs.writeFileSync(path.join(outDir,"attack_matrix_runs.json"),JSON.stringify({method:"Live Docker UDP five-node emulation; attack labels and behaviors configured in-node; no wireless PHY/MAC emulation",riskThreshold:.60,runAfter:runAfter||null,attackNode:2,grayDropFraction:Number(process.env.GRAY_DROP_FRACTION||.5),floodPps:Number(process.env.ATTACK_FLOOD_PPS||10),runs,summary},null,2)+"\n");
function csv(rows){if(!rows.length)return "";const cols=Object.keys(rows[0]);return [cols.join(","),...rows.map(r=>cols.map(k=>{const v=r[k];return v==null?"":typeof v==="string"&&/[",\r\n]/.test(v)?`"${v.replaceAll('"','""')}"`:v;}).join(","))].join("\n")+"\n";}
fs.writeFileSync(path.join(outDir,"attack_matrix_runs.csv"),csv(runs));fs.writeFileSync(path.join(outDir,"attack_matrix_summary.csv"),csv(summary));
console.log(`Parsed ${runs.length} complete Docker runs into ${summary.length} architecture/policy/attack rows.`);
console.table(summary.map(r=>({architecture:r.architecture,policy:r.policy,attack:r.attack,runs:r.repeats,PDR:(100*r.pdrMean).toFixed(1)+"%",delayMs:r.meanDelayMsMean?.toFixed(2),p95Ms:r.p95DelayMsMean?.toFixed(2),controlBps:Math.round(r.controlBytesPerSecondMean),controlDelta:r.controlOverheadDeltaVsBenignPct?.toFixed(1)+"%",attackSuccess:(100*(r.attackSuccessRateMean||0)).toFixed(1)+"%",precision:(100*r.detPrecisionMean).toFixed(1)+"%",recall:(100*r.detRecallMean).toFixed(1)+"%",F1:(100*r.detF1Mean).toFixed(1)+"%",FPR:(100*r.falsePositiveRateMean).toFixed(1)+"%"})));
