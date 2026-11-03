"use strict";
const dgram=require("node:dgram"),fs=require("node:fs"),dns=require("node:dns/promises"),fuzzy=require("./fuzzy-inference");
if(process.argv.includes("--fuzzy-self-test")){console.log(JSON.stringify({security:fuzzy.security({trust:.95,consistency:.95,confidence:.9,link:.95}),network:fuzzy.network({link:.95,queue:.05,progress:.9}),weakSecurity:fuzzy.security({trust:.2,consistency:.2,confidence:.9,link:.2}),weakNetwork:fuzzy.network({link:.2,queue:.9,progress:.1})}));process.exit(0)}
const ID=+process.env.NODE_ID,COUNT=+(process.env.NODE_COUNT||5),PORT=+(process.env.PORT||4401),RATE=+(process.env.RATE_PPS||5),DURATION=+(process.env.RUN_SECONDS||20),RUN=process.env.RUN_ID||"node";
const LINKS=(process.env.LINKS||"").split(",").filter(Boolean).map(Number),X=+(process.env.X||0),Y=+(process.env.Y||0),OUT=`/data/${RUN}-node-${ID}.jsonl`;
const sock=dgram.createSocket("udp4"),neighbors=new Map(),incoming=new Map(),trust=new Map(),seen=new Map(),pending=new Map(),addresses=new Map();let routes=[],seq=0,hseq=0;
const c={controlTx:0,controlRx:0,dataTx:0,dataRx:0,generated:0,acked:0,delivered:0,hops:0,delays:[],duplicates:0},ft={risk:0,suit:0,n:0};
const cpu0=process.cpuUsage(),hr0=process.hrtime.bigint();
function log(event){fs.appendFileSync(OUT,JSON.stringify({time:Date.now(),node:ID,event})+"\n")}
function tx(to,msg,control=false){const b=Buffer.from(msg);sock.send(b,PORT,addresses.get(to)||`node${to}`,e=>{if(!e)c[control?"controlTx":"dataTx"]+=b.length})}
function parsePath(s){return s.split(",").filter(Boolean).map(Number)}
function sendLog(to,msg,control){tx(to,msg,control)}
function tr(n){if(!trust.has(n))trust.set(n,{a:1,b:1,obs:0});return trust.get(n)}
function updateTrust(n,ok){const t=tr(n);t[ok?"a":"b"]++;t.obs++}
function inferScore(n,path,dest){const q=neighbors.get(n),t=tr(n),now=Date.now();if(!q||now-q.last>1500)return -1;
  const r=routes.find(x=>x[0]===ID&&x[1]===n&&x[x.length-1]===dest);if(!r)return -1;
  const progress=Math.max(0,Math.min(1,1-(r.length-2)/Math.max(1,COUNT-1))),evidence=t.obs+q.consistencyN+q.samples,confidence=evidence/(evidence+5),prr=q.prr;
  const link=.7*prr+.3*(1-Math.min(1,q.rtt/1000)),risk=fuzzy.security({trust:t.a/(t.a+t.b),consistency:q.consistency,confidence,link});
  const etx=1/Math.max(.01,prr),suit=fuzzy.network({link:1/etx,queue:q.queue,progress});ft.risk+=risk;ft.suit+=suit;ft.n++;return suit*(1-risk);
}
function choose(path,dest){const used=new Set(path);let best=null,bestScore=-1;
  for(const r of routes){if(r[0]!==ID||r.at(-1)!==dest||r.length<2)continue;const n=r[1];if(used.has(n)||!LINKS.includes(n))continue;const score=inferScore(n,path,dest);if(score>bestScore){best=n;bestScore=score}}
  return best;
}
function touch(key,ttl=60000){const now=Date.now(),until=seen.get(key)||0;if(until>now)return false;seen.set(key,now+ttl);return true}
function pendingData(n,s){const timer=setTimeout(()=>{if(pending.has(s)){pending.delete(s);updateTrust(n,false)}},700);pending.set(s,{n,timer})}
function msg(raw){let a=raw.toString().trim().split("|"),k=a[0];if(["H","A","Q","R","K"].includes(k))c.controlRx+=raw.length;
  if(k==="H"){
    const n=+a[1],s=+a[2],claim=+a[4];let l=incoming.get(n);if(!l)l={last:s,received:0,expected:0,prr:1};else{const gap=Math.max(1,s-l.last);l.expected+=gap;l.received++;l.last=s;l.prr=l.received/Math.max(1,l.expected)}incoming.set(n,l);
    const consistency=Number.isFinite(claim)?Math.max(0,1-Math.abs(claim-l.prr)):.5,queue=Math.min(1,pending.size/8);sendLog(n,`A|${ID}|${a[3]}|${queue.toFixed(5)}|${l.prr.toFixed(5)}|${consistency.toFixed(5)}|${X.toFixed(2)}|${Y.toFixed(2)}`,true);return;
  }
  if(k==="A"){
    const n=+a[1],q=neighbors.get(n)||{};
    for(const [key,value] of Object.entries({sent:0,ok:0,out:1,queue:0,consistency:.5,consistencyN:0,samples:0,reverse:1}))if(q[key]===undefined)q[key]=value;
    q.ok++;q.reverse=q.ok/Math.max(1,q.sent);q.prr=q.out*q.reverse;q.rtt=Date.now()- +a[2];q.queue=.8*q.queue+.2*(+a[3]);q.consistency=.8*q.consistency+.2*(+a[5]);q.consistencyN++;q.samples++;q.last=Date.now();q.x=+a[6];q.y=+a[7];neighbors.set(n,q);return;
  }
  if(k==="Q"){
    const from=+a[1],origin=+a[2],dest=+a[3],s=+a[4],p=parsePath(a[5]),key=`r${origin}-${s}`;if(p.includes(ID)||p.length>COUNT||!touch(key))return;p.push(ID);
    if(ID===dest){if(p.length>1)tx(p.at(-2),`R|${origin}|${dest}|${s}|${p.join(",")}`,true)}else for(const n of LINKS)if(n!==from)tx(n,`Q|${ID}|${origin}|${dest}|${s}|${p.join(",")}`,true);return;
  }
  if(k==="R"){
    const origin=+a[1],dest=+a[2],s=+a[3],p=parsePath(a[4]),i=p.indexOf(ID);if(i<0)return;if(i<p.length-1&&!routes.some(x=>x.join(",")===p.join(",")))routes.push(p);if(i>0)tx(p[i-1],raw.toString().trim(),true);return;
  }
  if(k==="D"){
    const from=+a[1],origin=+a[2],dest=+a[3],s=+a[4],created=+a[5],p=parsePath(a[6]);c.dataRx+=raw.length;if(!touch(`d${origin}-${s}`)){c.duplicates++;return}p.push(ID);
    if(ID===dest){c.delivered++;c.hops+=p.length-1;c.delays.push(Date.now()-created);if(p.length>1)tx(p.at(-2),`K|${origin}|${dest}|${s}|${p.join(",")}|${created}`,true)}else{const n=choose(p,dest);if(n!==null){pendingData(n,s);tx(n,`D|${ID}|${origin}|${dest}|${s}|${created}|${p.join(",")}|64`,false)}}return;
  }
  if(k==="K"){
    const origin=+a[1],dest=+a[2],s=+a[3],p=parsePath(a[4]),i=p.indexOf(ID);if(i>=0&&i<p.length-1){const n=p[i+1];updateTrust(n,true);const x=pending.get(s);if(x){clearTimeout(x.timer);pending.delete(s)}}if(ID===1)c.acked++;else if(i>0)tx(p[i-1],raw.toString().trim(),true);
  }
}
sock.on("message",msg);sock.bind(PORT,"0.0.0.0",async()=>{
  for(const n of LINKS){for(let i=0;i<30;i++){try{addresses.set(n,(await dns.lookup(`node${n}`)).address);break}catch{await new Promise(r=>setTimeout(r,100))}}}
  log({type:"started",arch:"fuzzy_main",lang:"nodejs",metrics:"M2",fuzzy:"Mamdani-v1"});const start=Date.now();
  const hello=setInterval(()=>{hseq++;for(const n of LINKS){const q=neighbors.get(n)||{sent:0,ok:0,out:1};q.sent++;q.out=q.ok/Math.max(1,q.sent-1);neighbors.set(n,q);tx(n,`H|${ID}|${hseq}|${Date.now()}|${q.out.toFixed(5)}|${Math.min(1,pending.size/8).toFixed(5)}`,true)}},500);
  const discovery=setInterval(()=>{seq++;routes=[];seen.clear();for(const n of LINKS)tx(n,`Q|${ID}|${ID}|${COUNT}|${seq}|${ID}`,true);log({type:"discovery",routes:routes.length})},5000);setTimeout(()=>{seq++;routes=[];for(const n of LINKS)tx(n,`Q|${ID}|${ID}|${COUNT}|${seq}|${ID}`,true)},500);
  const data=ID===1?setInterval(()=>{const n=choose([ID],COUNT);if(n!==null){seq++;c.generated++;const created=Date.now();pendingData(n,seq);tx(n,`D|${ID}|${ID}|${COUNT}|${seq}|${created}|${ID}|64`,false)}},1000/Math.max(1,RATE)):null;
  setTimeout(()=>{clearInterval(hello);clearInterval(discovery);if(data)clearInterval(data);const delays=c.delays.slice().sort((a,b)=>a-b),cpu=process.cpuUsage(cpu0),state={neighbors:[...neighbors],incoming:[...incoming],trust:[...trust],routes,seen:[...seen]};const sm={type:"summary",arch:"fuzzy_main",metrics:"M2",node:ID,durationSeconds:DURATION,...c,pdr:ID===1?c.acked/Math.max(1,c.generated):null,meanDelayMs:delays.length?delays.reduce((s,x)=>s+x,0)/delays.length:null,p95DelayMs:delays.length?delays[Math.min(delays.length-1,Math.floor(delays.length*.95))]:null,fuzzyEvalCount:ft.n,meanSecurityRisk:ft.n?ft.risk/ft.n:null,meanNetworkSuitability:ft.n?ft.suit/ft.n:null,neighborDebug:[...neighbors].map(([n,q])=>({n,prr:q.prr,out:q.out,reverse:q.reverse,consistency:q.consistency,consistencySamples:q.consistencyN,samples:q.samples,rtt:q.rtt})),trustDebug:[...trust],stateBytes:Buffer.byteLength(JSON.stringify(state)),rssKb:Math.round(process.memoryUsage.rss()/1024),cpuSeconds:(cpu.user+cpu.system)/1e6};log(sm);console.log(JSON.stringify(sm));sock.close()},DURATION*1000);
});
