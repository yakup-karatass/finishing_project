"""Yeni saldiri olcumlerinin ozeti: savunmasiz ve savunmali tablolar, eslesik farklar.

Kullanim: python ozet_saldiri.py saldiri.jsonl savunmali_rl.jsonl savunmali.jsonl [son.jsonl]
"""
import json
import random
import sys
from collections import defaultdict

METRIK = ("apdr", "delay", "extra")


def oku(yollar):
    satir = {}
    for yol in yollar:
        with open(yol, encoding="utf-8") as f:
            for s in f:
                s = s.strip()
                if not s:
                    continue
                r = json.loads(s)
                if r.get("error") or not 701 <= r["topo"] <= 706:
                    continue
                satir[(r["case"], r["topo"], r["policy"])] = r
    return satir


def deger(r, m):
    if m == "apdr" and r.get("apdr") is None:
        return r.get("pdr")
    v = r.get(m)
    return 0.0 if v is None else float(v)


def ortalama(x):
    return sum(x) / len(x) if x else float("nan")


def ci(farklar, n=4000, tohum=7):
    rng = random.Random(tohum)
    ort = []
    for _ in range(n):
        ornek = [rng.choice(farklar) for _ in farklar]
        ort.append(ortalama(ornek))
    ort.sort()
    return ort[int(.025 * n)], ort[int(.975 * n)]


def esle(satir, a, b, vakalar, m="apdr"):
    farklar = []
    for (c, t, p), r in satir.items():
        if p != a or c not in vakalar:
            continue
        o = satir.get((c, t, b))
        if o:
            farklar.append(deger(r, m) - deger(o, m))
    if not farklar:
        return None
    lo, hi = ci(farklar)
    return ortalama(farklar), lo, hi, len(farklar)


def main():
    satir = oku(sys.argv[1:])
    vakalar = sorted({c for c, _, _ in satir})
    politikalar = sorted({p for _, _, p in satir})
    tablo = defaultdict(list)
    for (c, t, p), r in satir.items():
        tablo[(c, p)].append(r)

    print("vaka".ljust(15) + "".join(p[:22].rjust(24) for p in politikalar))
    for c in vakalar:
        hucre = []
        for p in politikalar:
            rs = tablo.get((c, p))
            if not rs:
                hucre.append("-".rjust(24))
                continue
            a = ortalama([deger(r, "apdr") for r in rs])
            d = ortalama([deger(r, "delay") for r in rs])
            hucre.append(f"{a:5.1f}/{d:6.0f}ms n{len(rs)}".rjust(24))
        print(c.ljust(15) + "".join(hucre))

    saldiri = [c for c in vakalar if not c.endswith("_yok")]
    temiz = [c for c in vakalar if c.endswith("_yok")]
    print("\nGenel (saldiri vakalari): apdr / gecikme / ekstra")
    for p in politikalar:
        rs = [r for (c, _, q), r in satir.items() if q == p and c in saldiri]
        if rs:
            print(f"  {p:26s} {ortalama([deger(r,'apdr') for r in rs]):6.1f}"
                  f" {ortalama([deger(r,'delay') for r in rs]):7.0f}ms"
                  f" {ortalama([deger(r,'extra') for r in rs]):7.0f}  n={len(rs)}")

    print("\nEslesik apdr farklari (ortalama [95% GA], n)")
    ciftler = [
        ("kurt:rl@3+s3+l20", "kurt:ai@1+s3+l20", saldiri),
        ("kurt:rl@3+s3+l20", "kurt:fz+s3+l20", saldiri),
        ("kurt:rl@3+s3+l20", "kurt:rl@3", saldiri),
        ("kurt:ai@1+s3+l20", "kurt:ai@1", saldiri),
        ("kurt:fz+s3+l20", "kurt:fz", saldiri),
        ("kurt:rl@3+s3+l20", "rl@3", saldiri),
        ("kurt:rl@3+s3+l20", "ai@1", saldiri),
        ("kurt:rl@3+s3+l20", "fz", saldiri),
        ("kurt:rl@3+s3+l20", "kurt:ai@1+s3+l20", temiz),
        ("kurt:rl@3+s3+l20", "kurt:rl@3", temiz),
    ]
    for a, b, v in ciftler:
        e = esle(satir, a, b, v)
        etiket = "temiz" if v is temiz else "saldiri"
        if e:
            print(f"  {a} - {b} [{etiket}]: {e[0]:+.2f} [{e[1]:+.2f}, {e[2]:+.2f}] n={e[3]}")

    print("\nVaka bazinda savunma etkisi (kurt:rl@3+s3+l20 - kurt:rl@3, apdr)")
    for c in saldiri:
        e = esle(satir, "kurt:rl@3+s3+l20", "kurt:rl@3", [c])
        if e:
            print(f"  {c:15s} {e[0]:+6.1f} [{e[1]:+.1f}, {e[2]:+.1f}]")


if __name__ == "__main__":
    main()
