"""Rule 7 dev selection (BASARI_KURALI.md, Kural 7): fr seed against fz on 611-616, and the gate to the held-out test.

python karar_fr.py FILE [FILE ...]   (fr_dev.jsonl, fz_dev_ek.jsonl, fxk_dev.jsonl)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.yayin.karar_k6 import diff  # noqa: E402
from experiments.yayin.ozet_tum import load  # noqa: E402

T = "+s3+l20+d1000+u1+y4"
FZ = f"kurt:fz{T}"
CASES = [f"{m}_{a}" for m in ("sabit", "hareketli3") for a in ("bh", "gh25", "sh", "tm", "fl", "jm", "yok")]


def main(files):
    rows = load(files)
    rows = {k: v for k, v in rows.items() if k[0] in CASES and 611 <= k[1] <= 616}
    att = [c for c in CASES if not c.endswith("_yok")]; yok = [c for c in CASES if c.endswith("_yok")]
    best = None
    for s in (1, 2, 3):
        fr = f"kurt:fr@{s}{T}"
        if not any(k[2] == fr for k in rows):
            print(f"fr@{s}: sonuç yok"); continue
        (m, lo, hi), n = diff(rows, fr, FZ, att, "teslim")
        y = diff(rows, fr, FZ, yok, "teslim")[0][0]; fp = diff(rows, fr, FZ, CASES, "fp_rate")[0][0]
        ok = y >= -.5 and fp <= 1
        print(f"fr@{s}: saldırılı fark {m:+.2f} [{lo:+.2f}; {hi:+.2f}] (ağ {n}), saldırısız {y:+.2f}, yanlış alarm {fp:+.2f} -> {'uygun' if ok else 'elendi'}")
        if ok and (best is None or m > best[1]):
            best = (s, m)
    if best is None:
        print("KARAR: uygun tohum yok; held-out'a geçilmez"); return
    print(f"SEÇİLEN: fr@{best[0]}; " + ("held-out'a geçilir (901-918)" if best[1] >= .5 else "fark +0,5'in altında; held-out'a geçilmez"))


if __name__ == "__main__":
    main(sys.argv[1:])
