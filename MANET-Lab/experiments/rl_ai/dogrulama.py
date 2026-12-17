"""Independent confirmation on fresh topologies (PLAN.md, "Değişiklik 4"). The rule was fixed before any of these runs.

python dogrulama.py run --models DIR --out FILE --until HH:MM  |  python dogrulama.py analyze FILE [--json OUT]
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

TOPOS = range(401, 425)
POLICIES = ("fz", "rl@3", "ai@1")  # the seeds that did worst in stab
CASES = ("sabit_bh", "sabit_gh50", "sabit_gh25", "hareketli1_bh", "hareketli3_bh", "hareketli5_bh", "hareketli3_gh25")


def jobs():
    from experiments.rl_ai.suites import STAB
    for t in TOPOS:
        for case in CASES:
            for p in POLICIES:
                yield dict(exp="dogrulama", case=case, n=50, attack=STAB[case]["attack"], topo=t, seed=t, policy=p,
                           opt={"energy": 2000.0, **STAB[case]}, lag=0.0)


def analyze(rows, draws=10000):
    """Topology-clustered 95% bootstrap intervals over complete topologies. Decides only when all 24 are complete."""
    cell = {(r["topo"], r["case"], r["policy"]): r["apdr"] for r in rows if "error" not in r and r.get("apdr") is not None}
    full = [t for t in TOPOS if all((t, c, p) in cell for c in CASES for p in POLICIES)]
    out = dict(yerlesim=len(full), tam=len(full) == len(TOPOS), karar="eksik")
    if not full:
        return out
    x = np.array([[[cell[t, c, p] for p in POLICIES] for c in CASES] for t in full])  # topology, case, policy
    pick = np.random.default_rng(1).integers(0, len(full), (draws, len(full)))

    def stat(v):
        lo, hi = np.percentile(v[pick].mean(1), [2.5, 97.5])
        return dict(value=float(v.mean()), low=float(lo), high=float(hi))
    fz, rl, ai = range(3)
    for name, part in [("hepsi", x.mean(1)), *[(c, x[:, i]) for i, c in enumerate(CASES)]]:
        out[name] = dict(teslim={p: stat(part[:, i]) for i, p in enumerate(POLICIES)},
                         fark={"ai-rl": stat(part[:, ai] - part[:, rl]), "ai-fz": stat(part[:, ai] - part[:, fz]),
                               "rl-fz": stat(part[:, rl] - part[:, fz])},
                         onde=int((part[:, ai] > part[:, rl]).sum()))
    if out["tam"]:
        out["karar"] = "ai" if out["hepsi"]["fark"]["ai-rl"]["low"] > 0 else "rl"
    return out


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run"); a.add_argument("--models", type=Path, required=True); a.add_argument("--out", type=Path, required=True)
    a.add_argument("--until", required=True); a.add_argument("--workers", type=int, default=11)
    b = sub.add_parser("analyze"); b.add_argument("file", type=Path); b.add_argument("--json", type=Path)
    a = ap.parse_args()
    if a.cmd == "run":
        from experiments.rl_ai.evaluate import SEC_PER_NODE, schedule
        from experiments.rl_ai.suites import run
        from experiments.rl_ai.train import deadline
        todo = [j | {"models": str(a.models)} for j in jobs()]
        schedule(run, todo, a.out, a.workers, deadline(a.until), lambda j: SEC_PER_NODE * j["n"])
        return
    text = json.dumps(analyze(map(json.loads, a.file.open(encoding="utf8"))), ensure_ascii=False, indent=1)
    print(text)
    if a.json:
        a.json.write_text(text, encoding="utf8")


if __name__ == "__main__":
    main()
