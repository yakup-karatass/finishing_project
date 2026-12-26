import json,os,collections,sys
rows=[]
for f in sys.argv[1].split(","):
    rows+=[json.loads(l) for l in open(os.path.expanduser("~/yayin/"+f))]
P=sys.argv[2].split(","); d=collections.defaultdict(dict)
e=[r["error"] for r in rows if "error" in r]; print("satir",len(rows),"hata",len(e),e[:2])
for r in rows:
    if "error" not in r and r["policy"] in P: d[r["case"],r["topo"]][r["policy"]]=r
print("%-18s"%"",*["%9s"%p for p in P])
allk=[]
for c in sorted({k[0] for k in d}):
    ks=[k for k in d if k[0]==c and all(p in d[k] for p in P)]; allk+=ks
    if ks: print("%-13s n=%2d "%(c,len(ks)),*["%9.1f"%(sum(d[k][p]["apdr"] for k in ks)/len(ks)) for p in P])
if allk:
  for name,g in (("ORTALAMA",lambda r:r["apdr"]),("tum PDR",lambda r:r["pdr"]),("saldirgan%",lambda r:100*(r["pick"] or 0)),("atlama",lambda r:r["path_len"] or 0),("degisim",lambda r:r["churn"]),("gecikme",lambda r:r["delay"] or 0),("yeniden",lambda r:r.get("resent") or 0),("sure",lambda r:r["wall"])):
    print("%-18s"%name,*["%9.1f"%(sum(g(d[k][p]) for k in allk)/len(allk)) for p in P])
