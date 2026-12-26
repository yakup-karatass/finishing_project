"""Delay summary per policy: mean, median, p95, on-time delivery; paired differences against a reference policy.

Usage: python ozet_gecikme.py REF file.jsonl [file.jsonl ...]
"""
import json
import random
import sys
from collections import defaultdict

ALAN = ("apdr", "delay", "d50", "d95", "ot100", "ot150", "extra")


def main():
    ref, yollar = sys.argv[1], sys.argv[2:]
    satir = {}
    for yol in yollar:
        for s in open(yol, encoding="utf-8"):
            if s.strip():
                r = json.loads(s)
                if not r.get("error"):
                    satir[(r["case"], r["topo"], r["policy"])] = r
    pol = sorted({p for _, _, p in satir})
    for grup, sec in (("hepsi", lambda c: True), ("sabit", lambda c: c.startswith("sabit")), ("hareketli", lambda c: c.startswith("hareketli"))):
        print(f"\n[{grup}] " + " ".join(f"{a:>7s}" for a in ALAN) + "     n")
        for p in pol:
            rs = [r for (c, _, q), r in satir.items() if q == p and sec(c)]
            if rs:
                print(f"{p:26s}" + " ".join(f"{sum((r.get(a) or 0) for r in rs) / len(rs):7.1f}" for a in ALAN) + f" {len(rs):5d}")
    print(f"\nEslesik fark (politika - {ref}), [95% GA]")
    for p in pol:
        if p == ref:
            continue
        for a in ("apdr", "ot100", "delay", "d95"):
            f = [(r.get(a) or 0) - (satir[(c, t, ref)].get(a) or 0) for (c, t, q), r in satir.items() if q == p and (c, t, ref) in satir]
            if not f:
                continue
            rng = random.Random(7); m = sorted(sum(rng.choice(f) for _ in f) / len(f) for _ in range(3000))
            print(f"  {p:26s} {a:6s} {sum(f) / len(f):+7.2f} [{m[75]:+.2f}, {m[2924]:+.2f}] n={len(f)}")


if __name__ == "__main__":
    main()
