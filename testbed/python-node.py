#!/usr/local/bin/python
import json, math, os, resource, socket, sys, time

ID=int(os.getenv("NODE_ID","1")); COUNT=int(os.getenv("NODE_COUNT","5")); PORT=int(os.getenv("PORT","4401"))
ARCH=os.getenv("ARCH","fuzzy_main"); RATE=float(os.getenv("RATE_PPS","5")); DURATION=int(os.getenv("RUN_SECONDS","20")); RUN=os.getenv("RUN_ID","python")
LINKS=[int(x) for x in os.getenv("LINKS","").split(",") if x]; X=float(os.getenv("X","0")); Y=float(os.getenv("Y","0"))
OUT=f"/data/{RUN}-node-{ID}.jsonl"; sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); sock.bind(("0.0.0.0",PORT));sock.setblocking(False)
addr_cache={}
neighbors={}; incoming={}; trust={}; seen={}; routes=[]; pending={}; seq=0; hello_seq=0
c={"controlTx":0,"controlRx":0,"dataTx":0,"dataRx":0,"generated":0,"acked":0,"delivered":0,"hops":0,"delays":[],"duplicates":0}
ft={"risk":0.0,"suit":0.0,"n":0}

def log(event):
    with open(OUT,"a",encoding="utf8") as f:f.write(json.dumps({"time":int(time.time()*1000),"node":ID,"event":event},separators=(",",":"))+"\n")
def tx(to,msg,control=False):
    b=msg.encode();
    try:
        if to not in addr_cache:addr_cache[to]=(socket.gethostbyname(f"node{to}"),PORT)
        sock.sendto(b,addr_cache[to]);c["controlTx" if control else "dataTx"]+=len(b)
    except OSError:pass
def parse_path(s):return [int(x) for x in s.split(",") if x]
def pathstr(p):return ",".join(map(str,p))
def tr(n):
    if n not in trust:trust[n]={"a":1,"b":1,"obs":0}
    return trust[n]
def update_trust(n,ok):
    t=tr(n);t["a" if ok else "b"]+=1;t["obs"]+=1
def trap(x,abcd):
    a,b,d,e=abcd
    if x<a or x>e:return 0.0
    if b<=x<=d:return 1.0
    if x<b:return 1.0 if b==a else (x-a)/(b-a)
    return 1.0 if e==d else (e-x)/(e-d)
SETS={"input":{"low":[0,0,.25,.5],"medium":[.25,.45,.55,.75],"high":[.5,.75,1,1]},"risk":{"low":[0,0,.18,.4],"medium":[.25,.42,.58,.75],"high":[.6,.82,1,1]},"suit":{"poor":[0,0,.2,.42],"fair":[.28,.45,.58,.76],"good":[.6,.8,1,1]}}
SEC=[([("trust","low"),("confidence","high")],"high"),([("consistency","low"),("confidence","medium")],"high"),([("trust","medium"),("confidence","high")],"medium"),([("consistency","medium"),("confidence","high")],"medium"),([("link","low"),("confidence","high")],"medium"),([("trust","high"),("consistency","high"),("link","high"),("confidence","medium")],"low"),([("trust","high"),("consistency","high"),("link","high"),("confidence","high")],"low"),([("confidence","low")],"medium")]
NET=[([("link","low")],"poor"),([("queue","high")],"poor"),([("progress","low")],"poor"),([("link","high"),("queue","low"),("progress","high")],"good"),([("link","high"),("queue","medium"),("progress","high")],"good"),([("link","medium"),("queue","low"),("progress","high")],"fair"),([("link","medium"),("progress","medium")],"fair"),([("link","high"),("progress","medium")],"fair"),([("queue","medium"),("progress","low")],"poor")]
def infer(inputs,rules,output):
    xs=[i/1000 for i in range(1001)];agg=[0.0]*len(xs)
    for when,conseq in rules:
        strength=min(trap(max(0,min(1,inputs[k])),SETS["input"][label]) for k,label in when)
        if strength<=0:continue
        for i,x in enumerate(xs):agg[i]=max(agg[i],min(strength,trap(x,SETS[output][conseq])))
    area=sum(agg);return sum(x*y for x,y in zip(xs,agg))/area if area else .5
def security(v):return infer(v,SEC,"risk")
def network(v):return infer(v,NET,"suit")
def choose(path,dest):
    best=None;bestscore=-1.0;now=int(time.time()*1000);used=set(path)
    for r in routes:
        if not r or r[-1]!=dest or r[0]!=ID or len(r)<2:continue
        n=r[1]
        if n in used or n not in LINKS:continue
        q=neighbors.get(n)
        if not q or now-q["last"]>1500:continue
        p=max(0,min(1,1-(len(r)-2)/max(1,COUNT-1)))
        t=tr(n);evidence=t["obs"]+q["consistencyN"]+q["samples"];conf=evidence/(evidence+5)
        prr=q["prr"];link=.7*prr+.3*(1-min(1,q["rtt"]/1000))
        risk=security({"trust":t["a"]/(t["a"]+t["b"]),"consistency":q["consistency"],"confidence":conf,"link":link})
        etx=1/max(.01,prr);suit=network({"link":1/etx,"queue":q["queue"],"progress":p});ft["risk"]+=risk;ft["suit"]+=suit;ft["n"]+=1
        score=suit*(1-risk)
        if score>bestscore:best,bestscore=n,score
    return best
def handle(raw):
    try:a=raw.decode().strip().split("|");kind=a[0]
    except Exception:return
    if kind in ("H","A","Q","R","K"):c["controlRx"]+=len(raw)
    if kind=="H":
        n=int(a[1]);s=int(a[2]);claimed=float(a[4]);q=float(a[5]);l=incoming.get(n)
        if not l:l={"last":s,"received":0,"expected":0,"prr":1.0}
        else:
            gap=max(1,s-l["last"]);l["expected"]+=gap;l["received"]+=1;l["last"]=s;l["prr"]=l["received"]/max(1,l["expected"])
        incoming[n]=l;cons=.5 if not math.isfinite(claimed) else max(0,1-abs(claimed-l["prr"]))
        localq=min(1.0,len(pending)/8);tx(n,f"A|{ID}|{a[3]}|{localq:.5f}|{l['prr']:.5f}|{cons:.5f}|{X:.2f}|{Y:.2f}",True);return
    if kind=="A":
        n=int(a[1]);q=neighbors.get(n,{})
        for key,value in {"sent":0,"ok":0,"out":1.0,"queue":0.0,"consistency":.5,"consistencyN":0,"samples":0,"reverse":1.0}.items():q.setdefault(key,value)
        q["ok"]+=1;q["reverse"]=q["ok"]/max(1,q["sent"]);q["prr"]=q["out"]*q["reverse"] if "out" in q else q["reverse"]
        q["rtt"]=int(time.time()*1000)-int(a[2]);q["queue"]=.8*q["queue"]+.2*float(a[3]);q["consistency"]=.8*q["consistency"]+.2*float(a[5]);q["consistencyN"]+=1;q["samples"]+=1;q["last"]=int(time.time()*1000);q["x"]=float(a[6]);q["y"]=float(a[7]);neighbors[n]=q;return
    if kind=="Q":
        origin,dest,s=int(a[2]),int(a[3]),int(a[4]);p=parse_path(a[5]);key=(origin,s)
        if ID in p or len(p)>COUNT or key in seen:return
        seen[key]=time.time()+60;p=p+[ID]
        if ID==dest:
            if len(p)>1:tx(p[-2],f"R|{origin}|{dest}|{s}|{pathstr(p)}",True)
        else:
            for n in LINKS:
                if n!=int(a[1]):tx(n,f"Q|{ID}|{origin}|{dest}|{s}|{pathstr(p)}",True)
        return
    if kind=="R":
        origin,dest,s=int(a[1]),int(a[2]),int(a[3]);p=parse_path(a[4])
        if ID in p:
            i=p.index(ID)
            if i<len(p)-1 and not any(x==p for x in routes):routes.append(p)
            if i>0:tx(p[i-1],raw.decode().strip(),True)
        return
    if kind=="D":
        origin,dest,s,created=int(a[2]),int(a[3]),int(a[4]),int(a[5]);p=parse_path(a[6]);c["dataRx"]+=len(raw)
        key=("d",origin,s)
        if seen.get(key,0)>time.time():c["duplicates"]+=1;return
        seen[key]=time.time()+60;p=p+[ID]
        if ID==dest:
            c["delivered"]+=1;c["hops"]+=len(p)-1;c["delays"].append(int(time.time()*1000)-created)
            if len(p)>1:tx(p[-2],f"K|{origin}|{dest}|{s}|{pathstr(p)}|{created}",True)
        else:
            n=choose(p,dest)
            if n is not None:
                timer=time.monotonic()+.7;pending[s]=(n,timer);tx(n,f"D|{ID}|{origin}|{dest}|{s}|{created}|{pathstr(p)}|64",False)
        return
    if kind=="K":
        origin,dest,s=int(a[1]),int(a[2]),int(a[3]);p=parse_path(a[4]);i=p.index(ID) if ID in p else -1
        if 0<=i<len(p)-1:
            n=p[i+1];update_trust(n,True);pending.pop(s,None)
        if ID==1:c["acked"]+=1
        elif i>0:tx(p[i-1],raw.decode().strip(),False)

def run():
    global routes,seen
    start=time.monotonic();end=start+DURATION;nexthello=start+.1;nextdisc=start+.5;nextdata=start+1;seq=0;hseq=0
    for n in LINKS:
        for _ in range(30):
            try:addr_cache[n]=(socket.gethostbyname(f"node{n}"),PORT);break
            except OSError:time.sleep(.1)
    log({"type":"started","arch":ARCH,"lang":"python","metrics":"M2","fuzzy":"Mamdani-v1"})
    while time.monotonic()<end:
        try:
            while True:
                raw,_=sock.recvfrom(4096);handle(raw)
        except BlockingIOError:pass
        now=time.monotonic();wall=int(time.time()*1000)
        for s,(n,deadline) in list(pending.items()):
            if now>=deadline:pending.pop(s,None);update_trust(n,False)
        if now>=nexthello:
            hseq+=1;nexthello=now+.5
            for n in LINKS:
                q=neighbors.get(n,{"sent":0,"ok":0,"out":1.0});q["sent"]+=1;q["out"]=q["ok"]/max(1,q["sent"]-1);neighbors[n]=q
                tx(n,f"H|{ID}|{hseq}|{wall}|{q['out']:.5f}|{min(1,len(pending)/8):.5f}",True)
        if now>=nextdisc:
            seq+=1;nextdisc=now+5;routes=[];seen={k:v for k,v in seen.items() if v>time.time()};seen.clear()
            for n in LINKS:tx(n,f"Q|{ID}|{ID}|{COUNT}|{seq}|{ID}",True)
            log({"type":"discovery","routes":len(routes)})
        if ID==1 and now>=nextdata:
            nextdata=now+1/max(1,RATE);n=choose([ID],COUNT)
            if n is not None:
                seq+=1;c["generated"]+=1;created=wall;pending[seq]=(n,now+.7)
                tx(n,f"D|{ID}|{ID}|{COUNT}|{seq}|{created}|{ID}|64",False)
        time.sleep(.002)
    ds=sorted(c["delays"]);state={"neighbors":neighbors,"incoming":incoming,"trust":trust,"routes":routes,"seen":[[str(k),v] for k,v in seen.items()]}
    sm={"type":"summary","arch":ARCH,"metrics":"M2","node":ID,"durationSeconds":DURATION,**c,"pdr":c["acked"]/max(1,c["generated"]),"meanDelayMs":sum(ds)/len(ds) if ds else None,"p95DelayMs":ds[min(len(ds)-1,int(len(ds)*.95))] if ds else None,"fuzzyEvalCount":ft["n"],"meanSecurityRisk":ft["risk"]/ft["n"] if ft["n"] else None,"meanNetworkSuitability":ft["suit"]/ft["n"] if ft["n"] else None,"stateBytes":len(json.dumps(state,separators=(",",":"))),"rssKb":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"cpuSeconds":resource.getrusage(resource.RUSAGE_SELF).ru_utime+resource.getrusage(resource.RUSAGE_SELF).ru_stime}
    log(sm);print(json.dumps(sm),flush=True);sock.close()
if __name__=="__main__":
    if "--fuzzy-self-test" in sys.argv:
        print(json.dumps({"security":security({"trust":.95,"consistency":.95,"confidence":.9,"link":.95}),"network":network({"link":.95,"queue":.05,"progress":.9}),"weakSecurity":security({"trust":.2,"consistency":.2,"confidence":.9,"link":.2}),"weakNetwork":network({"link":.2,"queue":.9,"progress":.1})},separators=(",",":")))
    else:run()
