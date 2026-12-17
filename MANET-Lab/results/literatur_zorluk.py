"""Shortest-path delivery with no defence: an attacker relay drops everything; unconnected pairs lose all."""
import sys,random,json,statistics as s
sys.path.insert(0,'.')
from experiments.rl_ai import env
def adjm(pos,R): return {a:[b for b in pos if b!=a and (pos[a][0]-pos[b][0])**2+(pos[a][1]-pos[b][1])**2<=R*R] for a in pos}
def paper(n,L,R,tr=60):
    h=[];no=0
    for q in range(tr):
        r=random.Random(q);pos={i:(r.random()*L,r.random()*L) for i in range(n)};A=adjm(pos,R)
        for a in pos:
            D=env._bfs(A,a)
            for b in pos:
                if b>a: h.append(D.get(b))
    c=[x for x in h if x]; return c,len(c)/len(h)
def out(name,c,conn):
    print(name,'mean hop',round(s.mean(c),2),'connected %',round(100*conn),'| no-defence delivery % (connected pairs) at f=5/10/20/30:',[round(100*s.mean((1-f)**(x-1) for x in c)) for f in (.05,.1,.2,.3)])
ours=[]
for t in list(range(201,213)):
    d=env.scenario(50,t,attack='blackhole'); pos={v['node_id']:(v['position']['x'],v['position']['y']) for v in d['nodes']}
    for R in (77.6,):
        A=adjm(pos,R)
        ours+=[env._bfs(A,f['source_id'])[f['destination_id']] for f in d['traffic']['flows']]
out('ours',ours,1)
for a in [(50,1000,250),(100,1000,250),(50,1000,200),(120,2000,250),(30,1000,150),(30,1000,200),(50,1000,200)]: out(a,*paper(*a))
R=[json.loads(l) for l in open('results/stabilite_20261217/stab.jsonl',encoding='utf-8')]
print('measured path_len',round(s.mean(r['path_len'] for r in R if r.get('path_len')),2))
