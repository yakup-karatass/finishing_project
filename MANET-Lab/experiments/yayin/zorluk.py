"""Which small networks still leave something to learn? Compares the hand-set rules with true drop rates (layouts 20000+)."""
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env  # noqa: E402
from experiments.yayin import ortam  # noqa: E402
from experiments.yayin.bellman import Bellman  # noqa: E402

BASE = dict(flows=2, rate=200, warm=7, on=10, off=22, stop=23, dur=24, hops=(3, 7))
CONF = {"25 %30 sabit": dict(n=25, frac=.3), "25 %30 hiz3": dict(n=25, frac=.3, speed=3), "25 %30 hiz8": dict(n=25, frac=.3, speed=8),
        "25 %30 seyrek": dict(n=25, frac=.3, spacing=.65), "25 %30 seyrek hiz3": dict(n=25, frac=.3, spacing=.65, speed=3),
        "25 %30 yuk400 hiz3": dict(n=25, frac=.3, rate=400, speed=3), "25 %40 hiz3": dict(n=25, frac=.4, speed=3),
        "36 %30 seyrek hiz3": dict(n=36, frac=.3, spacing=.65, speed=3)}


def run(job):
    name, kind, seed = job; o = BASE | CONF[name]
    for k in range(40):
        try:
            sc = env.scenario(topo=20000 + seed + 1000 * k, attack=["blackhole", "grayhole"][seed % 2], drop=[1, .4][seed % 2], **o); break
        except ValueError:
            sc = None
    if sc is None:
        return name, kind, seed, None, None
    p = Bellman(estimator=kind); a = sc["attack"]; p.on, p.off = a["start_time_s"], a["end_time_s"]
    p.truth = {v: a["packet_drop_probability"] for v in a["malicious_node_ids"]}
    r, _ = ortam.episode(sc, seed + 1, p)
    return name, kind, seed, r.get("apdr"), r["wall"]


if __name__ == "__main__":
    with mp.get_context("fork").Pool(10, maxtasksperchild=4) as pool:
        rows = pool.map(run, [(c, k, s) for c in CONF for s in range(8) for k in ("fuzzy", "oracle")], chunksize=1)
    for c in CONF:
        g = {k: {r[2]: r[3] for r in rows if r[0] == c and r[1] == k and r[3] is not None} for k in ("fuzzy", "oracle")}
        both = sorted(set(g["fuzzy"]) & set(g["oracle"]))
        print(f"{c:22s} n={len(both)} kural {np.mean([g['fuzzy'][s] for s in both]):5.1f} gercek {np.mean([g['oracle'][s] for s in both]):5.1f} sure {np.mean([r[4] for r in rows if r[0] == c and r[4]]):.0f}")
