import json,collections,statistics as st,sys
f,key=sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'pdr'
d=collections.defaultdict(dict); vs=[]
for l in open(f):
    r=json.loads(l)
    if 'error' in r: d[r['case']].setdefault(r['var'],[]).append(None); continue
    v=r.get(key)
    if isinstance(v,dict): v=v.get('hello_payload_bytes_sent')
    if r['var'] not in vs: vs.append(r['var'])
    if v is not None: d[r['case']].setdefault(r['var'],[]).append(v)
vs.sort(); print('%-20s'%key,*('%16s'%v for v in vs))
for c in sorted(d):
    o=[]
    for v in vs:
        x=[a for a in d[c].get(v,[]) if a is not None]; o.append('%16s'%('%.1f±%.1f n%d'%(st.mean(x),st.stdev(x) if len(x)>1 else 0,len(x)) if x else '-'))
    print('%-20s'%c,*o)
