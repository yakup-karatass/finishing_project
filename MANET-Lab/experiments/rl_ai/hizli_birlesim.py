"""Quick training-free fusion check for the advisor meeting (17 Dec 2026). Unchanged Ubuntu rl weights (seed 3, the
seed used in the 17 Dec confirmation). Fresh topologies 601-606, never used before. Small: read as a pilot, not a selection test.

python hizli_birlesim.py run --models DIR --out FILE [--workers 4] | python hizli_birlesim.py analyze FILE
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
TOPOS = range(601, 607)
CASES = ("sabit_bh", "hareketli3_bh", "sabit_gh50", "hareketli3_gh25")
POLICIES = ("fz", "rl@3", "af@3", "ca@3", "ov@3")


def jobs():
    from experiments.rl_ai.suites import STAB
    for t in TOPOS:
        for c in CASES:
            for p in POLICIES:
                yield dict(exp="birlesim", case=c, n=50, attack=STAB[c]["attack"], topo=t, seed=t, policy=p, opt={"energy": 2000.0, **STAB[c]}, lag=0.0)


def analyze(rows, draws=10000):
    rows = [r for r in rows if "error" not in r and r.get("apdr") is not None]
    v = {(r["topo"], r["case"], r["policy"]): r for r in rows}
    full = [(t, c) for t in TOPOS for c in CASES if all((t, c, p) in v for p in POLICIES)]
    print(f"tamamlanan yerleşim x koşul: {len(full)} / {len(TOPOS) * len(CASES)}")
    if not full:
        return
    tops = sorted({t for t, _ in full})
    pick = np.random.default_rng(1).integers(0, len(tops), (draws, len(tops)))

    def per_topo(p, cases=CASES):
        return np.array([np.mean([v[t, c, p]["apdr"] for c in cases if (t, c) in full]) for t in tops])
    print(f"{'yöntem':8s} {'APDR':>6s} {'fuzzy ile aynı karar':>21s} {'değişim/akış/s':>15s}  fark-fz [%95]          fark-rl [%95]")
    for p in POLICIES:
        a = per_topo(p); agree = sum(v[k + (p,)]["agree"] for k in full) / max(1, sum(v[k + (p,)]["contested"] for k in full))
        ch = np.mean([v[k + (p,)]["churn"] for k in full])
        line = f"{p:8s} {a.mean():6.1f} {100 * agree:20.0f}% {ch:15.2f}"
        for ref in ("fz", "rl@3"):
            d = a - per_topo(ref); lo, hi = np.percentile(d[pick].mean(1), [2.5, 97.5])
            line += f"  {d.mean():+5.1f} [{lo:+5.1f},{hi:+5.1f}]"
        print(line)
    print("koşul bazında APDR:")
    for c in CASES:
        print(f"  {c:16s}", "  ".join(f"{p}={np.mean([v[t, c, p]['apdr'] for t, cc in full if cc == c]):5.1f}" for p in POLICIES))


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run"); a.add_argument("--models", type=Path, required=True); a.add_argument("--out", type=Path, required=True); a.add_argument("--workers", type=int, default=4)
    b = sub.add_parser("analyze"); b.add_argument("file", type=Path)
    a = ap.parse_args()
    if a.cmd == "run":
        from experiments.rl_ai.evaluate import SEC_PER_NODE, schedule
        from experiments.rl_ai.suites import run
        from experiments.rl_ai.train import deadline
        schedule(run, [j | {"models": str(a.models)} for j in jobs()], a.out, a.workers, deadline("23:30"), lambda j: SEC_PER_NODE * j["n"])
        return
    analyze([json.loads(x) for x in a.file.open(encoding="utf8")])


if __name__ == "__main__":
    main()
