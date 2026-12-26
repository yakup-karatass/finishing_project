"""Rule 6 kb inclusion (BASARI_KURALI.md, Kural 6): kurt:fx@1+T+kb against kurt:fx@1+T on dev 611-616.

python karar_kb.py ~/yayin/kb_dev.jsonl   ->   prints (a), (b), (c) and the decision.
"""
import json
import sys

import numpy as np

T = "+s3+l20+d1000+u1+y4"
A, B = f"kurt:fx@1{T}+kb", f"kurt:fx@1{T}"


def score(r):
    return r["pdr"] if r["case"].endswith("_yok") else r["apdr"]


def main(path):
    rows = [json.loads(x) for x in open(path)]
    rows = [r for r in rows if not r.get("error") and r["policy"] in (A, B)]
    get = {(r["policy"], r["case"], r["topo"]): score(r) for r in rows}
    cases = sorted({r["case"] for r in rows}); topos = sorted({r["topo"] for r in rows})
    att = [c for c in cases if not c.endswith("_yok")]; yok = [c for c in cases if c.endswith("_yok")]
    full = [t for t in topos if all((p, c, t) in get for p in (A, B) for c in cases)]
    diff = np.array([np.mean([get[(A, c, t)] - get[(B, c, t)] for c in att]) for t in full])
    rng = np.random.default_rng(1)
    boot = diff[rng.integers(0, len(diff), (10000, len(diff)))].mean(1)
    lo, hi = np.percentile(boot, [2.5, 97.5])
    a = diff.mean() >= 1 and lo > 0
    per = {c: np.mean([get[(A, c, t)] - get[(B, c, t)] for t in full]) for c in att}
    b = min(per.values()) >= -3
    yd = np.mean([get[(A, c, t)] - get[(B, c, t)] for c in yok for t in full])
    c_ = yd >= -.5
    print(f"ağ: {len(full)}  (a) saldırılı ort. fark {diff.mean():+.2f} [{lo:+.2f}; {hi:+.2f}] -> {'geçti' if a else 'kaldı'}")
    for c, v in per.items():
        print(f"     {c:16s} {v:+.2f}")
    print(f"(b) en kötü vaka {min(per.values()):+.2f} -> {'geçti' if b else 'kaldı'}")
    print(f"(c) saldırısız fark {yd:+.2f} -> {'geçti' if c_ else 'kaldı'}")
    print("KARAR:", "aday = kurt:fx@1+T+kb (fx@1+T de teste girer)" if a and b and c_ else "aday = kurt:fx@1+T (kb teste girmez)")


if __name__ == "__main__":
    main(sys.argv[1])
