import json,collections,sys
f=sys.argv[1]; D=collections.defaultdict(lambda: collections.defaultdict(list))
for l in open(f):
    r=json.loads(l)
    if r.get('error'): continue
    p=r['policy'].split('+')[0].replace('kurt:',''); c=r['case']
    t=r['pdr'] if c.endswith('_yok') else r['apdr']
    D[(p,c)]['t'].append(t); D[(p,c)]['p95'].append(r['d95']); D[(p,c)]['gp'].append(r['goodput'])
    D[(p,c)]['ch'].append(r['chan_mean']); D[(p,c)]['ex'].append(r['extra']); D[(p,c)]['tx'].append(r['tx_kbps'])
    det=r.get('det') or {}; n=(det.get('fp',0)+det.get('tn',0)) or 1; D[(p,c)]['fa'].append(100*det.get('fp',0)/n)
m=lambda x: sum(x)/len(x)
out={f"{p}|{c}":{k:m(v) for k,v in d.items()} for (p,c),d in D.items()}
json.dump(out,open(sys.argv[2],'w'),indent=0)
pols=sorted({k[0] for k in D}); cases=sorted({k[1] for k in D})
print(pols); 
for c in cases: print(c, *[f"{p}:{out[p+'|'+c]['t']:.1f}/{out[p+'|'+c]['p95']:.0f}" for p in pols])
