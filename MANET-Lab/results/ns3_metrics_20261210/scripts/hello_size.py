"""HELLO size model: today's JSON vs the proposed fixed-field binary layout (same information + energy)."""
import json
MTU=1472
def js(n,dest=2,path=6,en=False):
    m={"type":"HELLO","version":2,"node_id":n-1,"sequence":123,"timestamp_s":23.512345678,"queue_length":3,
       "prr_reports":[{"node_id":i,"incoming_prr":0.9090909090909091 if i%2 else 1.0} for i in range(n)],
       "destination_routes":[{"destination_id":100+d,"path":list(range(path)),"origin_time_s":22.512345678} for d in range(dest)]}
    return len(json.dumps(m,separators=(",",":")))
def bn(n,dest=2,path=6): # ver1 id2 seq2 time4 queue1 energy1 count1 | per nb id2+prr1 | per dest id2+time4+len1+2*path
    return 12+3*n+dest*(7+2*path)
for n in (3,5,10,20,30,49): print(n,js(n),bn(n))
for f,nm in ((js,'json'),(bn,'binary')):
    k=1
    while f(k)<=MTU: k+=1
    print(nm,'max neighbours in one 1472 B frame',k-1)
print('per-neighbour JSON',js(11)-js(10),'binary 3')
