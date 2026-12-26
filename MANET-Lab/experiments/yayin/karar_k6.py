"""Rule 6 (BASARI_KURALI.md, Kural 6) K1-K6 on the held-out run 801-818.

python karar_k6.py ~/yayin/kural6_801.jsonl [CANDIDATE]
Point estimates where the rule names no interval (K3, K4, K5). Layouts missing any run of the compared pair are left out and counted.
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.yayin.ozet_tum import boot, load, value  # noqa: E402

T = "+s3+l20+d1000+u1+y4"
REF, FZ, AI = f"kurt:rl@3{T}", f"kurt:fz{T}", f"kurt:ai@1{T}"


def per_topo(rows, pol, cases, col, field=None):
    """{topo: [value per case]} for layouts where every case has a value."""
    out = {}
    for t in sorted({k[1] for k in rows}):
        v = [value(rows[(c, t, pol)], col, field or col) if (c, t, pol) in rows else None for c in cases]
        if all(x is not None for x in v):
            out[t] = v
    return out


def diff(rows, a, b, cases, col):
    A, B = per_topo(rows, a, cases, col), per_topo(rows, b, cases, col)
    common = sorted(set(A) & set(B))
    return boot({t: [x - y for x, y in zip(A[t], B[t])] for t in common}), len(common)


def mean(rows, pol, cases, col):
    v = per_topo(rows, pol, cases, col)
    return float(np.mean([np.mean(x) for x in v.values()])) if v else float("nan")


def main():
    rows = load([sys.argv[1]]); cand = sys.argv[2] if len(sys.argv) > 2 else f"kurt:fx@1{T}"
    cases = sorted({k[0] for k in rows}); att = [c for c in cases if not c.endswith("_yok")]; yok = [c for c in cases if c.endswith("_yok")]
    print(f"aday {cand}  referans {REF}  vaka {len(cases)} (saldırılı {len(att)})  ağ {len({k[1] for k in rows})}")
    ok = {}
    (m, lo, hi), n = diff(rows, cand, REF, att, "teslim")
    ok["K1"] = m >= 1 and lo > 0; print(f"K1 teslim farkı {m:+.2f} [{lo:+.2f}; {hi:+.2f}] (ağ {n})")
    p95 = {c: mean(rows, cand, [c], "d95") for c in yok}
    (m, lo, hi), n = diff(rows, cand, REF, att, "d95")
    ok["K2"] = all(v <= 50 for v in p95.values()) and hi <= 10
    print("K2 saldırısız p95 " + ", ".join(f"{c} {v:.1f} ms" for c, v in p95.items()) + f"; saldırılı p95 farkı {m:+.1f} [{lo:+.1f}; {hi:+.1f}]")
    r = {col: mean(rows, cand, cases, col) / mean(rows, REF, cases, col) for col in ("chan_mean", "tx_kbps", "extra")}
    ok["K3"] = r["chan_mean"] <= 1.1 and r["tx_kbps"] <= 1.1 and r["extra"] <= 1.5
    print("K3 oranlar " + ", ".join(f"{k} {v:.3f}" for k, v in r.items()))
    fp = diff(rows, cand, REF, cases, "fp_rate")[0][0]; worst = diff(rows, cand, REF, cases, "flow_pdr_min")[0][0]
    out = diff(rows, cand, REF, cases, "outage_s")[0][0]
    ok["K4"] = fp <= 1 and worst >= -1 and out <= .5
    print(f"K4 yanlış alarm {fp:+.2f} puan, en kötü akış {worst:+.2f} puan, kesinti {out:+.2f} s")
    (m, lo, hi), n = diff(rows, cand, REF, yok, "teslim")
    ok["K5"] = m >= -1; print(f"K5 saldırısız teslim farkı {m:+.2f} [{lo:+.2f}; {hi:+.2f}]")
    k6 = []
    for other in (FZ, AI):
        (m, lo, hi), n = diff(rows, cand, other, att, "teslim"); k6.append(m >= 1 and lo > 0)
        print(f"K6 aday - {other}: {m:+.2f} [{lo:+.2f}; {hi:+.2f}]")
    ok["K6"] = all(k6)
    print("SONUÇ " + "  ".join(f"{k}:{'geçti' if v else 'kaldı'}" for k, v in ok.items()))
    print("KARAR:", "aday ekibe yeni ana algoritma olarak önerilir" if ok["K1"] and ok["K2"] and ok["K5"] else "kurt:rl@3+T ana aday olarak kalır")


if __name__ == "__main__":
    main()
