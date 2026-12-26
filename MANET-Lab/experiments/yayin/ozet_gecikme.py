"""Delay summary per policy: delivery, mean, median, p95, on-time delivery; paired differences against a reference policy.

Usage: python ozet_gecikme.py REF file.jsonl [file.jsonl ...]

teslim: apdr (delivery inside the attack window) in attack cases, pdr in cases without an attack ("_yok"),
where the attack window is empty and apdr is 0. ot50/ot100: % of sent packets delivered within 50/100 ms.
rec_ms: mean delay of the packets that needed recovery (only with the manetkurtarma12+ builds).
"""
import json
import random
import sys

ALAN = ("teslim", "delay", "d50", "d95", "ot50", "ot100", "rec_ms", "extra")
GRUP = (("hepsi", lambda c: True),
        ("saldirisiz sabit", lambda c: c == "sabit_yok"), ("saldirisiz hareketli", lambda c: c == "hareketli3_yok"),
        ("saldirili sabit", lambda c: c.startswith("sabit") and c != "sabit_yok"),
        ("saldirili hareketli", lambda c: c.startswith("hareketli") and c != "hareketli3_yok"))


def deger(r, a):
    if a == "teslim":
        a = "pdr" if r["case"].endswith("_yok") else "apdr"
    return float(r.get(a) or 0)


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
    for grup, sec in GRUP:
        print(f"\n[{grup}]".ljust(29) + " ".join(f"{a:>7s}" for a in ALAN) + "     n")
        for p in pol:
            rs = [r for (c, _, q), r in satir.items() if q == p and sec(c)]
            if rs:
                print(f"{p:28s}" + " ".join(f"{sum(deger(r, a) for r in rs) / len(rs):7.1f}" for a in ALAN) + f" {len(rs):5d}")
    for grup, sec in GRUP:
        print(f"\nEslesik fark (politika - {ref}), {grup}, [95% GA]")
        for p in pol:
            if p == ref:
                continue
            for a in ("teslim", "delay", "d95", "ot50"):
                f = [deger(r, a) - deger(satir[(c, t, ref)], a) for (c, t, q), r in satir.items()
                     if q == p and sec(c) and (c, t, ref) in satir]
                if not f:
                    continue
                rng = random.Random(7); m = sorted(sum(rng.choice(f) for _ in f) / len(f) for _ in range(3000))
                print(f"  {p:28s} {a:6s} {sum(f) / len(f):+7.2f} [{m[75]:+.2f}, {m[2924]:+.2f}] n={len(f)}")


if __name__ == "__main__":
    main()
