"""Applies BASARI_KURALI.md to the held-out results. python3 sonuc.py son.jsonl OURS --old a,b --hand X --other Y,Z"""
import argparse
import collections
import json
import random

ATTACK = ("sabit_bh", "sabit_gh25", "hareketli3_bh", "hareketli3_gh25"); CLEAN = ("sabit_yok", "hareketli3_yok")


def load(path):
    good, bad = {}, collections.Counter()
    for r in map(json.loads, open(path)):
        key = r["case"], r["topo"], r["policy"]
        if "error" in r:
            bad[key] += 1
        else:
            good[key] = r
    return good, [k for k in bad if k not in good]


def per_layout(good, policy, cases, field):
    """Mean over the cases for each layout that has all of them."""
    out = {}
    for t in {k[1] for k in good}:
        v = [good.get((c, t, policy)) for c in cases]
        if all(v):
            out[t] = sum(r[field] for r in v) / len(v)
    return out


def paired(a, b, n=10000):
    """Mean paired difference with a 95 % bootstrap interval over layouts."""
    d = [a[t] - b[t] for t in sorted(set(a) & set(b))]
    if not d:
        return None
    r = random.Random(1); m = sorted(sum(r.choices(d, k=len(d))) / len(d) for _ in range(n))
    return sum(d) / len(d), m[int(.025 * n)], m[int(.975 * n)], len(d)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("file"); ap.add_argument("ours"); ap.add_argument("--old", default=""); ap.add_argument("--hand", default=""); ap.add_argument("--other", default="")
    a = ap.parse_args(); good, failed = load(a.file); pols = sorted({k[2] for k in good})
    print("failed for good:", len(failed), failed[:5])
    print(f"{'':16s}" + "".join(f"{c[:15]:>17s}" for c in ATTACK + CLEAN) + "   attack mean | extra tx  delay ms  hello")
    for p in pols:
        row = [[r for (c, t, q), r in good.items() if q == p and c == case] for case in ATTACK + CLEAN]
        mean = lambda rs, f: sum((r.get(f) or 0) for r in rs) / max(1, len(rs)); hit = [r for rs in row[:4] for r in rs]
        ap_ = per_layout(good, p, ATTACK, "apdr").values()
        print(f"{p:16s}" + "".join(f"{mean(rs, 'apdr' if i < 4 else 'pdr'):12.1f} ({len(rs):2d})" for i, rs in enumerate(row)) +
              f"   {sum(ap_) / max(1, len(ap_)):8.1f}    | {mean(hit, 'extra'):7.0f} {mean(hit, 'delay'):8.1f} {mean(hit, 'hellos'):7.0f}")
    ours = per_layout(good, a.ours, ATTACK, "apdr"); print()
    for label, names, need in (("1 old methods + recovery", a.old, 3), ("2 RL contribution", a.hand, 1), ("3 without fuzzy", a.other, 1)):
        for p in filter(None, names.split(",")):
            r = paired(ours, per_layout(good, p, ATTACK, "apdr"))
            if r:
                print(f"rule {label:26s} vs {p:12s} {r[0]:+6.2f} [{r[1]:+.2f}, {r[2]:+.2f}] n={r[3]}  {'PASS' if r[0] >= need and r[1] > 0 else 'FAIL'}")
    clean = per_layout(good, a.ours, CLEAN, "pdr")
    for p in filter(None, a.old.split(",")):
        r = paired(clean, per_layout(good, p, CLEAN, "pdr"))
        if r:
            print(f"rule 4 no attack                vs {p:12s} {r[0]:+6.2f} [{r[1]:+.2f}, {r[2]:+.2f}] n={r[3]}  {'PASS' if r[0] >= -1 else 'FAIL'}")


if __name__ == "__main__":
    main()
