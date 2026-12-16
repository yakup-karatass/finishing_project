"""Planned contrasts with topology-cluster bootstrap: python contrasts.py runs.jsonl [max_topo]"""
import collections
import json
import sys

import numpy as np

PAIRS = [("fm", "fz"), ("fw", "fz"), ("rl", "fw"), ("rl", "fz"), ("rl0", "fw"), ("rl", "rl0"), ("ai", "rl0"), ("ai", "fz"), ("ai", "fw"), ("ai", "rl")]
R = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
R = [r for r in R if "error" not in r and r["topo"] <= int(sys.argv[2] if len(sys.argv) > 2 else 99)]
D = {(r["exp"], r["case"], r["n"], r["attack"], r["topo"], r["policy"]): r for r in R}


def diff(a, b, keep, metric):
    by = collections.defaultdict(list)
    for k, r in D.items():
        o = D.get(k[:5] + (b,))
        if k[5] == a and keep(k) and o and r[metric] is not None and o[metric] is not None:
            by[k[4]].append(r[metric] - o[metric])
    if not by:
        return None
    m = np.array([np.mean(v) for v in by.values()]); rng = np.random.default_rng(1)
    s = m[rng.integers(len(m), size=(10000, len(m)))].mean(1)
    flips = (rng.choice([-1, 1], size=(20000, len(m))) * m).mean(1)
    return m.mean(), *np.percentile(s, [2.5, 97.5]), (np.sum(abs(flips) >= abs(m.mean()) - 1e-12) + 1) / 20001, len(m), int(sum(m > .5)), int(sum(m < -.5))


groups = {"TUM saldiri (scale)": lambda k: k[0] == "scale" and k[3] != "none"}
for n in sorted({k[2] for k in D}):
    groups[f"saldiri n={n}"] = lambda k, n=n: k[0] == "scale" and k[3] != "none" and k[2] == n
for a in ("blackhole", "grayhole"):
    groups[f"{a} (scale)"] = lambda k, a=a: k[0] == "scale" and k[3] == a
for c in sorted({k[1] for k in D if k[0] == "robust"}):
    groups[f"robust {c}"] = lambda k, c=c: k[1] == c
for name, keep in groups.items():
    means = {p: np.mean([r["apdr"] for k, r in D.items() if keep(k) and k[5] == p]) for p in ("fz", "fw", "fm", "rl0", "rl", "ai") if any(keep(k) and k[5] == p for k in D)}
    print(f"\n{name}: apdr " + " ".join(f"{p}={v:.1f}" for p, v in means.items()))
    for a, b in PAIRS:
        d = diff(a, b, keep, "apdr")
        if d is None:
            continue
        print(f"  {a}-{b}: {d[0]:+.1f} [{d[1]:+.1f}, {d[2]:+.1f}] p={d[3]:.4f} topo={d[4]} +{d[5]}/-{d[6]}")
print("\nsaldirisiz pdr"); 
for a, b in PAIRS:
    d = diff(a, b, lambda k: k[3] == "none", "pdr")
    if d:
        print(f"  {a}-{b}: {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}] topo={d[4]}")
print("\npolitika: saldirisiz pdr, uyum, pick, gecikme ms, karar ms, tespit kesinlik/duyarlilik/FPR")
for p in ("fz", "fw", "fm", "rl", "ai"):
    q = [r for r in R if r["policy"] == p and r["exp"] == "scale"]; att = [r for r in q if r["attack"] != "none"]
    t = {k: sum(r["det"][k] for r in q) for k in ("tp", "fp", "fn", "tn")}
    print(p, round(np.mean([r["pdr"] for r in q if r["attack"] == "none"]), 2), *[round(sum(r["agree"] for r in q if r["n"] == n) / sum(r["contested"] for r in q if r["n"] == n), 3) for n in (50, 100, 200, 400)],
          "pick", round(np.mean([r["pick"] for r in att if r["pick"] is not None]), 3), "delay", round(np.mean([r["delay"] for r in q if r["delay"]]), 1), "ms", round(np.mean([r["infer_ms"] for r in q]), 2),
          "det", round(t["tp"] / max(1, t["tp"] + t["fp"]), 3), round(t["tp"] / max(1, t["tp"] + t["fn"]), 3), round(t["fp"] / max(1, t["fp"] + t["tn"]), 4))
