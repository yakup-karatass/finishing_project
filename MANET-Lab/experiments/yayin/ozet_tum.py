"""Full-metric summary of tavan.py runs (measurement build): every network metric per policy and case group, plus
paired differences against a reference policy with layout-clustered 95 % bootstrap intervals.

python3 ozet_tum.py REFERENCE FILE [FILE ...] [--groups]
Delivery: apdr in attack cases, pdr in `_yok` cases (column `teslim`).
"""
import json
import sys
from collections import defaultdict

import numpy as np

# (column, field, how to aggregate, label) ; "teslim" is derived
COLS = [("teslim", None, "Teslim %"), ("delay", "delay", "Ort. gecikme ms"), ("d95", "d95", "p95 ms"), ("d99", "d99", "p99 ms"),
        ("jitter", "jitter", "Jitter ms"), ("ot100", "ot100", "100 ms içinde %"), ("goodput", "goodput", "Goodput kbit/s"),
        ("chan_mean", "chan_mean", "Kanal ort. %"), ("chan_max", "chan_max", "Kanal en meşgul %"), ("tx_kbps", "tx_kbps", "Havadaki trafik kbit/s"),
        ("ctrl_kbps", "ctrl_kbps", "Kontrol yükü kbit/s"), ("nrl", "nrl", "Kontrol çerçevesi/teslim"), ("app_tx", "app_tx", "İletim/teslim"),
        ("extra", "extra", "Kurtarma ek gönderim"), ("mac_retries", "mac_retries", "MAC tekrar"), ("mac_drops", "mac_drops", "MAC düşürme"),
        ("jain", "jain", "Jain adalet"), ("flow_pdr_min", "flow_pdr_min", "En kötü akış %"), ("outage_s", "outage_s", "Kesinti s"),
        ("energy", "energy", "Enerji J"), ("churn", "churn", "Rota değişimi/s"), ("pick", "pick", "Saldırgana karar payı"),
        ("det_found", "det_found", "Saldırgan işaretlenen %"), ("det_s", "det_s", "Tespit süresi s"), ("fp_rate", None, "Yanlış alarm %")]
GROUPS = {"saldirili_sabit": lambda c: c.startswith("sabit") and not c.endswith("_yok"),
          "saldirili_hareketli": lambda c: c.startswith("hareketli") and not c.endswith("_yok"),
          "saldirisiz": lambda c: c.endswith("_yok")}


def value(r, col, field):
    if col == "teslim":
        return r.get("pdr") if r["case"].endswith("_yok") else r.get("apdr")
    if col == "fp_rate":
        d = r.get("det") or {}
        n = d.get("fp", 0) + d.get("tn", 0)
        return 100 * d["fp"] / n if n else None
    if col == "pick" and r.get("pick") is not None:
        return 100 * r["pick"]
    return r.get(field)


def load(files):
    rows = {}
    for f in files:
        for line in open(f):
            r = json.loads(line)
            if "error" not in r:
                rows[(r["case"], r["topo"], r["policy"])] = r
    return rows


def boot(diffs_by_topo, draws=10000):
    tops = sorted(diffs_by_topo)
    per = np.array([np.mean(diffs_by_topo[t]) for t in tops])
    pick = np.random.default_rng(1).integers(0, len(tops), (draws, len(tops)))
    b = per[pick].mean(1)
    return per.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ref, files = args[0], args[1:]
    rows = load(files)
    pols = sorted({p for _, _, p in rows}, key=lambda p: (p != ref, p))
    for g, test in GROUPS.items():
        keys = [k for k in rows if test(k[0])]
        if not keys:
            continue
        print(f"\n=== {g} ({len({k[0] for k in keys})} vaka) ===")
        print(f"{'ölçüt':26s}" + "".join(f"{p[:24]:>26s}" for p in pols))
        for col, field, label in COLS:
            vals = []
            for p in pols:
                v = [value(rows[k], col, field) for k in keys if k[2] == p]
                v = [x for x in v if x is not None]
                vals.append(f"{np.mean(v):10.2f} (n={len(v):3d})" if v else f"{'-':>16s}")
            print(f"{label:26s}" + "".join(f"{s:>26s}" for s in vals))
        print(f"-- fark (yöntem - {ref}), yerleşim kümeli %95 GA --")
        for col, field, label in COLS[:8] + [COLS[10], COLS[13], COLS[16], COLS[22], COLS[24]]:
            for p in pols[1:]:
                d = defaultdict(list)
                for (c, t, q), r in rows.items():
                    if q != p or not test(c) or (c, t, ref) not in rows:
                        continue
                    a, b = value(r, col, field), value(rows[(c, t, ref)], col, field)
                    if a is not None and b is not None:
                        d[t].append(a - b)
                if len(d) >= 2:
                    m, lo, hi = boot(d)
                    star = " *" if lo > 0 or hi < 0 else ""
                    print(f"  {label:24s} {p[:40]:40s} {m:+8.2f} [{lo:+8.2f}, {hi:+8.2f}]{star}")


if __name__ == "__main__":
    main()
