"use strict";
// Live UDP node agent. Every metric below comes from this process, its OS,
// or received network datagrams. The configured graph limits logical radio
// neighbors while Docker supplies isolated Linux network stacks.
const dgram = require("node:dgram");
const fs = require("node:fs");
const path = require("node:path");
const fuzzy = require("./fuzzy-inference");
const mappo = require("./mappo-inference");
const arbiter = require("./fuzzy-arbiter");
const fmappo = require("./fmappo-inference");
const ID = Number(process.env.NODE_ID), COUNT = Number(process.env.NODE_COUNT || 5);
const PORT = Number(process.env.PORT || 4400), ARCH = process.env.ARCH || "fuzzy_main";
const METRICS = process.env.METRICS || "M5", RATE = Number(process.env.RATE_PPS || 5);
const DURATION = Number(process.env.RUN_SECONDS || 60), X = Number(process.env.X || 0), Y = Number(process.env.Y || 0);
const POLICY_MODE = process.env.POLICY_MODE || "fuzzy_only";
// POLICY_MODE: fuzzy_only | mappo (Fuzzy -> linear MAPPO, first method)
//   | fmappo (Fuzzy -> Fuzzy-MAPPO: ANFIS actor + fuzzy gate; model variant fmappo_anfis_gate)
//   | hybrid (Fuzzy -> MAPPO -> post-RL fuzzy arbiter, optional)
const usesMappo = POLICY_MODE === "mappo" || POLICY_MODE === "hybrid";
const ARBITER_OPTIONS = {
  ...(process.env.ARBITER_SHIELD_RISK ? { shieldRisk: Number(process.env.ARBITER_SHIELD_RISK) } : {}),
  ...(process.env.ARBITER_ACCEPT_BELOW ? { acceptBelow: Number(process.env.ARBITER_ACCEPT_BELOW) } : {})
};
const fmappoModel = POLICY_MODE === "fmappo" ? fmappo.load(process.env.FMAPPO_MODEL_PATH || "/models/fmappo/fmappo_anfis_gate/model-" + ARCH + ".json", ARCH) : null;
const mappoModel = usesMappo ? mappo.load(process.env.MAPPO_MODEL_PATH || "/models/mappo-" + ARCH + ".json", ARCH) : null;
const RUN_ID = process.env.RUN_ID || new Date().toISOString().replace(/[:.]/g,"-");
const LINKS = (process.env.LINKS || "").split(",").filter(Boolean).map(Number);
const ATTACK = process.env.ATTACK_MODE || "none", ATTACK_NODE = Number(process.env.ATTACK_NODE || 2);
const GRAY_DROP = Math.max(0, Math.min(1, Number(process.env.GRAY_DROP_FRACTION || .5)));
const FLOOD_PPS = Math.max(0, Math.min(50, Number(process.env.ATTACK_FLOOD_PPS || 10)));
// A two endpoint overlay models an adversarial wormhole tunnel on the logical
// MANET graph. Docker's full IP reachability alone does not create this edge.
if (ATTACK === "wormhole") {
  if (ID === 2 && !LINKS.includes(5)) LINKS.push(5);
  if (ID === 5 && !LINKS.includes(2)) LINKS.push(2);
}
const maliciousIds = ATTACK === "wormhole" ? new Set([2, 5]) : ATTACK === "ddos" ? new Set([2, 3, 4]) : new Set([ATTACK_NODE]);
const isAttacker = maliciousIds.has(ID) && ATTACK !== "none";
const isMaliciousNeighbor = id => ATTACK !== "none" && maliciousIds.has(id);
const socket = dgram.createSocket("udp4"), neighbors = new Map(), incomingLinks = new Map(), seen = new Map();
const trust = new Map(), pendingForward = new Map();
const counters = { controlTx: 0, controlRx: 0, dataTx: 0, dataRx: 0, controlTxPackets:0, controlRxPackets:0, dataTxPackets:0, dataRxPackets:0, generated: 0, ackReceived: 0, delivered: 0, duplicates: 0, hops: 0, delays: [], stateBytesPeak: 0, pending:0, resourceActions:0, resourceShareSum:0, resourceLevels:[0,0,0], attackDropped:0, attackForwarded:0, attackerSelected:0, attackRiskTP:0, attackRiskFN:0, benignRiskFP:0, benignRiskTN:0, floodInjected:0, floodDelivered:0, fakeRrepSent:0, wormholeTunnelPackets:0, arbiterDecisions:0, arbiterOverrides:0, arbiterShielded:0, arbiterWeightSum:0 };
const isFuzzy = ARCH.startsWith("fuzzy_");
const fuzzyTotals = {security:0,network:0,count:0};
const logPath = path.join("/data", `${RUN_ID}-node-${ID}.jsonl`);
function log(event) { try { fs.appendFileSync(logPath, JSON.stringify({ time: Date.now(), node: ID, event }) + "\n"); } catch {} }
let cpuSnapshot = process.cpuUsage(), cpuTime = process.hrtime.bigint();
function send(to, msg, control = false) {
  control = control || ["hello","hello_ack","rreq","route","ack"].includes(msg.kind);
  const queuedData = msg.kind === "data";
  if (queuedData) counters.pending = (counters.pending || 0) + 1;
  const buf = Buffer.from(JSON.stringify(msg));
  socket.send(buf, PORT, `node${to}`, err => {
    if (queuedData) counters.pending = Math.max(0,(counters.pending||1)-1);
    if (!err) { if (control) { counters.controlTx += buf.length; counters.controlTxPackets++; } else { counters.dataTx += buf.length; counters.dataTxPackets++; } }
  });
}
function ownMetrics() {
  const now = process.hrtime.bigint(), elapsed = Number(now-cpuTime)/1e9;
  const used = process.cpuUsage(cpuSnapshot), cpu = elapsed > 0 ? (used.user+used.system)/1e6/elapsed : 0;
  cpuSnapshot=process.cpuUsage(); cpuTime=now;
  let memLimit = Number.MAX_SAFE_INTEGER;
  try { const raw=fs.readFileSync("/sys/fs/cgroup/memory.max","utf8").trim(); if (/^\d+$/.test(raw)) memLimit=Number(raw); } catch {}
  let memCurrent=process.memoryUsage().rss;
  try { const raw=fs.readFileSync("/sys/fs/cgroup/memory.current","utf8").trim(); if (/^\d+$/.test(raw)) memCurrent=Number(raw); } catch {}
  return { id: ID, x: X, y: Y, cpu: Math.max(0, Math.min(1, cpu)), memory: Math.min(1,memCurrent/Math.max(1,memLimit)),
    queue: Math.max(0, Math.min(1, counters.pending || 0)), sent: counters.dataTx, received: counters.dataRx };
}
function bundle(m) {
  const base={id:m.id,seq:Date.now()};
  if (METRICS === "M1") return base;
  if (METRICS === "M2") return {...base,queue:m.queue};
  if (METRICS === "M3" || METRICS === "M4") return {...base,queue:m.queue,cpu:m.cpu,memory:m.memory};
  return {...base,queue:m.queue,cpu:m.cpu,memory:m.memory,txBytes:m.sent,rxBytes:m.received};
}
function parse(buf) { try { return JSON.parse(buf.toString()); } catch { return null; } }
function reply(to, msg) { send(to, msg, true); }
function trustRecord(id) { if(!trust.has(id))trust.set(id,{a:1,b:1,observations:0}); return trust.get(id); }
function updateTrust(id,success) { const t=trustRecord(id); if(success)t.a++;else t.b++;t.observations++; }
function hasSeen(key){const expiry=seen.get(key);if(!expiry)return false;if(expiry<Date.now()){seen.delete(key);return false;}return true;}
function markSeen(key,ttl=60000){seen.set(key,Date.now()+ttl);}
function reportConsistency(m, observedPrr) {
  if(!Number.isFinite(m.linkReport))return .5;
  return Math.max(0,1-Math.abs(m.linkReport-observedPrr));
}
socket.on("message", (buf, remote) => {
  const m = parse(buf); if (!m) return;
  if (["hello","hello_ack","rreq","route","ack"].includes(m.kind)) { counters.controlRx += buf.length; counters.controlRxPackets++; }
  if (m.kind === "hello") {
    let link=incomingLinks.get(m.from);
    if (!link) link={lastSeq:m.seq,expected:0,received:0,prr:1,stability:1};
    else {
      const gap=Math.max(1,m.seq-link.lastSeq);
      link.expected+=gap; link.received++; link.lastSeq=m.seq; link.prr=link.received/link.expected;
      link.stability=.8*link.stability+.2*(1/gap);
    }
    incomingLinks.set(m.from,link);
    const local=ownMetrics();
    if (isAttacker && ATTACK === "sinkhole") { local.queue=0; local.cpu=0; local.memory=0; }
    const quality=(METRICS==="M4"||METRICS==="M5")?{prr:link.prr,stability:link.stability}:undefined;
    const consistency=reportConsistency(m,link.prr);
    const claimedCoord = isAttacker && ATTACK === "sinkhole" ? {x:3,y:.5} : {x:X,y:Y};
    reply(m.from, { kind:"hello_ack", from:ID, sentAt:m.sentAt, report:{...bundle(local),coord:claimedCoord,consistency,observedPrr:link.prr}, link:quality }); return;
  }
  if (m.kind === "hello_ack") {
    const old = neighbors.get(m.from) || { sent:0, ok:0 };
    old.ok++; old.reversePrR=old.ok/Math.max(1,old.sent); old.forwardPrR=m.link?.prr ?? 1;
    old.prr=old.forwardPrR*old.reversePrR; old.stability=m.link?.stability ?? 1;
    old.prrEwma=old.prrEwma===undefined?old.prr:.8*old.prrEwma+.2*old.prr; old.rtt = Date.now()-m.sentAt;
    old.report = m.report || {}; old.consistency=m.report?.consistency ?? old.consistency ?? .5;
    old.consistencySamples=(old.consistencySamples||0)+1; old.linkSamples=(old.linkSamples||0)+1;
    old.queueEwma=old.queueEwma===undefined?(old.report.queue||0):.8*old.queueEwma+.2*(old.report.queue||0);
    old.last = Date.now();
    if(ARCH==="fuzzy_compact"){
      old.prrEwma=Math.round(old.prrEwma*100)/100;old.rtt=Math.round(old.rtt);
      old.queueEwma=Math.round(old.queueEwma*16)/16;old.consistency=Math.round(old.consistency*100)/100;
      old.report={queue:old.queueEwma,coord:old.report.coord,consistency:old.report.consistency,observedPrr:old.report.observedPrr};
    }
    neighbors.set(m.from, old); return;
  }
  if (m.kind === "rreq") {
    if (m.path.includes(ID) || m.path.length > COUNT) return;
    const k=`r-${m.origin}-${m.seq}`; if (hasSeen(k)) return; markSeen(k);
    if (isAttacker && ATTACK === "blackhole" && m.origin !== ID && m.destination === COUNT) {
      // Classic route-attraction blackhole: fabricate a one-hop-to-destination
      // RREP, then discard all data packets that reach this node.
      send(m.origin,{kind:"route",path:[m.origin,ID,m.destination],index:0,seq:m.seq,fake:true},true);
      counters.fakeRrepSent++;
    }
    const p=[...m.path, ID];
    if (ID === m.destination) { const i=p.length-2; send(p[i], { kind:"route", path:p, index:i, seq:m.seq }, true); return; }
    for (const n of LINKS) if (n !== m.from) send(n, { kind:"rreq", from:ID, origin:m.origin, destination:m.destination, seq:m.seq, path:p }, true);
    return;
  }
  if (m.kind === "route") {
    if (!routes.some(r=>r.join(",")===m.path.join(","))) routes.push(m.path);
    if (ID !== m.path[0] && m.index > 0) { const i=m.index-1; send(m.path[i], { ...m, index:i }, true); }
    return;
  }
  if (m.kind === "data") {
    counters.dataRx += buf.length; counters.dataRxPackets++; if (hasSeen(`d-${m.origin}-${m.seq}`)) { counters.duplicates++; return; }
    if (isAttacker && (ATTACK === "blackhole" || ATTACK === "grayhole")) {
      const drop = ATTACK === "blackhole" || ((Number(m.seq) * 2654435761 >>> 0) / 4294967296) < GRAY_DROP;
      if (drop) { counters.attackDropped++; return; }
      counters.attackForwarded++;
    }
    markSeen(`d-${m.origin}-${m.seq}`); const p=[...m.path, ID];
    if (ID === m.destination) {
      counters.delivered++; counters.goodputPayloadBytes=(counters.goodputPayloadBytes||0)+Buffer.byteLength(m.payload||"");
      counters.hops += p.length-1;
      if (m.attackTraffic) counters.floodDelivered=(counters.floodDelivered||0)+1;
      else counters.delays.push(Date.now()-m.created);
      let i=p.length-2; if (i>=0) send(p[i], { kind:"ack", origin:m.origin, destination:ID, seq:m.seq, path:p, created:m.created }, false);
      return;
    }
    const action=chooseNeighbor(p, m.destination); if (action) { trackPending(action.next,m.seq); sendData(action.next, { ...m, from:ID, path:p, resourceShare:action.resourceShare }, action.resourceShare); } return;
  }
  if (m.kind === "ack") {
    const i=m.path.indexOf(ID);
    if(i>=0&&i<m.path.length-1){const next=m.path[i+1];updateTrust(next,true);const pending=pendingForward.get(m.seq);if(pending){clearTimeout(pending.timer);pendingForward.delete(m.seq);}}
    if (ID===1) counters.ackReceived++; else if (i>0) send(m.path[i-1], m, false); return;
  }
});
const routes=[]; let seq=0, helloSeq=0;
function score(n, report, pathSoFar, destination) {
  if (!report.last || Date.now()-report.last > 1500) return -1;
  const prr=report.prr ?? 0, rtt=report.rtt ?? 9999, q=report.report?.queue ?? 0;
  const cpu=report.report?.cpu ?? 0, stability=report.stability ?? 1;
  const effectivePrR=(METRICS==="M4"||METRICS==="M5") ? .5*prr+.5*stability : prr;
  const remaining=Math.min(...routes.filter(r=>r[0]===ID&&r[1]===n&&r[r.length-1]===destination).map(r=>r.length-1),COUNT);
  const progress=Math.max(0,Math.min(1,1-(remaining-1)/Math.max(1,COUNT-1)));
  if(isFuzzy){
    const t=trustRecord(n), evidence=t.observations+(report.consistencySamples||0)+(report.linkSamples||0), confidence=evidence/(evidence+5);
    const latencyQuality=1-Math.min(1,rtt/1000), linkContext=.7*prr+.3*latencyQuality;
    const securityRisk=fuzzy.security({trust:t.a/(t.a+t.b),consistency:report.consistency??.5,confidence,link:linkContext});
    const flagged = securityRisk >= .60;
    if (isMaliciousNeighbor(n)) flagged ? counters.attackRiskTP++ : counters.attackRiskFN++;
    else flagged ? counters.benignRiskFP++ : counters.benignRiskTN++;
    let routeProgress=progress;
    if(ARCH==="fuzzy_geo"){
      const dest={x:3,y:.5},curr={x:X,y:Y},nxt=report.report?.coord||{};
      const before=Math.hypot(dest.x-curr.x,dest.y-curr.y),after=Math.hypot(dest.x-(nxt.x??0),dest.y-(nxt.y??0));
      routeProgress=before>0?Math.max(0,Math.min(1,(before-after)/before)):1;
      if(after>=before)return -1;
    }
    const etx=1/Math.max(.01,effectivePrR),etxQuality=1/etx;
    const networkSuitability=fuzzy.network({link:etxQuality,queue:report.queueEwma??q,progress:routeProgress});
    fuzzyTotals.security+=securityRisk;fuzzyTotals.network+=networkSuitability;fuzzyTotals.count++;
    report.lastFuzzy={securityRisk,networkSuitability,confidence,progress:routeProgress};
    return networkSuitability*(1-securityRisk);
  }
  if (ARCH === "geo") {
    const dest={x:3,y:.5}, curr={x:X,y:Y}, nxt=report.report?.coord || {};
    const before=Math.hypot(dest.x-curr.x,dest.y-curr.y), after=Math.hypot(dest.x-(nxt.x??0),dest.y-(nxt.y??0));
    return after < before ? 2*effectivePrR - q - rtt/10000 : -1;
  }
  if (ARCH === "etx") return 2*effectivePrR - rtt/1000 - .8*q + .2*progress;
  const risk=1-effectivePrR;
  const suitability=.30*effectivePrR + .25*(1-Math.min(1,rtt/1000)) + .20*(1-q) + .15*(1-cpu) + .10*progress;
  return risk <= .55 ? suitability-risk : -1;
}
function chooseNeighbor(pathSoFar, destination, packet = {}) {
  const reachable=new Set(routes.filter(r=>r[r.length-1]===destination).map(r=>r[1]));
  const candidates=LINKS.filter(n=>reachable.has(n)&&!pathSoFar.includes(n)).map(n=>{
    const report=neighbors.get(n)||{}, s=score(n,report,pathSoFar,destination), f=report.lastFuzzy||{};
    return {n,s,prr:report.prr??0,rtt:report.rtt??9999,queue:report.queueEwma??report.report?.queue??0,risk:f.securityRisk??.5,suitability:f.networkSuitability??0,progress:f.progress??0};
  }).filter(x=>x.s>=0).sort((a,b)=>a.n-b.n);
  if(!candidates.length)return null;
  if(mappoModel||fmappoModel){
    const obs=mappo.observation({queue:Math.min(1,counters.pending/8),urgency:packet.qosUrgency??.5,progress:Math.max(0,1-(pathSoFar.length-1)/Math.max(1,COUNT-1)),node:ID,nodeCount:COUNT,candidates});
    const selected=fmappoModel?fmappo.select(fmappoModel,obs,candidates.length):mappo.select(mappoModel,obs,candidates.length);
    if(POLICY_MODE==="hybrid"){
      const a=arbiter.arbitrate({probabilities:selected.probabilities,candidates:candidates.map(c=>({risk:c.risk,fuzzyScore:c.s})),resources:mappo.RESOURCES,options:ARBITER_OPTIONS});
      counters.arbiterDecisions++;counters.arbiterWeightSum+=a.overrideWeight;if(a.overridden)counters.arbiterOverrides++;if(a.shielded)counters.arbiterShielded++;
      selected.candidateIndex=a.candidateIndex;selected.resourceIndex=a.resourceIndex;selected.resourceShare=mappoModel.resources[a.resourceIndex];
    }
    const candidate=candidates[selected.candidateIndex];
    if (ID === 1 && isMaliciousNeighbor(candidate.n)) counters.attackerSelected++;
    if (ATTACK === "wormhole" && ((ID === 2 && candidate.n === 5)||(ID === 5 && candidate.n === 2))) counters.wormholeTunnelPackets++;
    counters.resourceActions++;counters.resourceShareSum+=selected.resourceShare;counters.resourceLevels[selected.resourceIndex]++;
    return {next:candidate.n,resourceShare:selected.resourceShare};
  }
  candidates.sort((a,b)=>b.s-a.s);counters.resourceActions++;counters.resourceShareSum++;counters.resourceLevels[1]++;
  if (ID === 1 && isMaliciousNeighbor(candidates[0].n)) counters.attackerSelected++;
  if (ATTACK === "wormhole" && ((ID === 2 && candidates[0].n === 5)||(ID === 5 && candidates[0].n === 2))) counters.wormholeTunnelPackets++;
  return {next:candidates[0].n,resourceShare:1};
}
function sendData(to,message,resourceShare=1){
  const queueDelay=Math.ceil((counters.pending+1)*8/Math.max(.5,resourceShare));
  setTimeout(()=>send(to,message,false),queueDelay);
}
function sendHello() {
  const beaconSeq=++helloSeq;
  for (const n of LINKS) { const old=neighbors.get(n)||{sent:0,ok:0}; old.sent++; neighbors.set(n,old); const linkReport=isAttacker&&ATTACK==="sinkhole"?1:old.reversePrR; send(n,{kind:"hello",from:ID,seq:beaconSeq,sentAt:Date.now(),linkReport},true); }
}
function discover() {
  seen.clear(); const id=++seq; routes.length=0;
  for (const n of LINKS) send(n,{kind:"rreq",from:ID,origin:ID,destination:COUNT,seq:id,path:[ID]},true);
  setTimeout(()=>log({type:"discovery",routes:routes.length}),500);
}
function dataTick() {
  if (ID !== 1) return;
  const action=chooseNeighbor([ID], COUNT);
  if (action) { const id=++seq; counters.generated++;
    const payload=JSON.stringify({sourceMetrics:ownMetrics(),sampledAt:Date.now()});
    const packet={kind:"data",from:ID,origin:ID,destination:COUNT,seq:id,created:Date.now(),payload,path:[ID]};
    trackPending(action.next,id);sendData(action.next,packet,action.resourceShare);
  }
}
function attackTick() {
  if (!isAttacker || !["flooding","ddos"].includes(ATTACK) || FLOOD_PPS <= 0) return;
  // Controlled on-network flooding: equal-rate RREQ and data injections,
  // capped at 50 pps each to keep the experiment bounded and reproducible.
  const id = ++seq;
  const rreq = {kind:"rreq",from:ID,origin:ID,destination:COUNT,seq:id,path:[ID]};
  for (const n of LINKS) send(n,rreq,true);
  const data = {kind:"data",from:ID,origin:ID,destination:COUNT,seq:1_000_000_000+id,created:Date.now(),payload:"flood",path:[ID],qosUrgency:.5,attackTraffic:true};
  const action=chooseNeighbor([ID],COUNT,data);
  if(action){trackPending(action.next,data.seq);sendData(action.next,data,action.resourceShare);}
  counters.floodInjected++;
}
function trackPending(next,id){const timer=setTimeout(()=>{if(pendingForward.has(id)){pendingForward.delete(id);updateTrust(next,false);}},700);pendingForward.set(id,{next,timer});}
function finish() {
  const sorted=[...counters.delays].sort((a,b)=>a-b), p95=sorted.length?sorted[Math.min(sorted.length-1,Math.floor(sorted.length*.95))]:null;
  const localState={neighbors:[...neighbors.entries()],incomingLinks:[...incomingLinks.entries()],trust:[...trust.entries()],routes,seen:[...seen.entries()],pending:[...pendingForward.entries()].map(([seq,p])=>[seq,p.next])};
  const result={type:"summary",arch:ARCH,metrics:METRICS,node:ID,durationSeconds:DURATION,policy:POLICY_MODE,attack:ATTACK,attackNode:ATTACK_NODE,isAttacker,...counters,
    pdr: ID===1 ? counters.ackReceived/Math.max(1,counters.generated) : undefined, meanDelayMs:sorted.length?sorted.reduce((a,b)=>a+b,0)/sorted.length:null,p95DelayMs:p95,
    neighborRecords:neighbors.size, stateBytes:Buffer.byteLength(JSON.stringify(localState)),
    estimatedUdpWireBytes:(counters.controlTx+counters.controlRx+counters.dataTx+counters.dataRx) +
      28 * (counters.controlTxPackets+counters.controlRxPackets+counters.dataTxPackets+counters.dataRxPackets)};
  if(isFuzzy){result.fuzzyEvalCount=fuzzyTotals.count;result.meanSecurityRisk=fuzzyTotals.count?fuzzyTotals.security/fuzzyTotals.count:null;result.meanNetworkSuitability=fuzzyTotals.count?fuzzyTotals.network/fuzzyTotals.count:null;}
  log(result); console.log(JSON.stringify(result)); process.exit(0);
}
socket.bind(PORT, "0.0.0.0", () => {
  log({type:"started",arch:ARCH,policy:POLICY_MODE,arbiter:POLICY_MODE==="hybrid"?{...arbiter.DEFAULTS,...ARBITER_OPTIONS}:null,metrics:METRICS,links:LINKS,fuzzy:isFuzzy,fuzzyEngine:isFuzzy?"Mamdani-min-max-centroid-v1":null,attack:ATTACK,attackNode:ATTACK_NODE,isAttacker});
  setInterval(sendHello,500); discover(); setInterval(discover,5000); setInterval(dataTick,1000/Math.max(1,RATE));
  if (isAttacker && ["flooding","ddos"].includes(ATTACK)) setInterval(attackTick,1000/Math.max(1,FLOOD_PPS));
  setTimeout(finish,DURATION*1000);
});
