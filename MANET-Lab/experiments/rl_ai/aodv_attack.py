"""Reference only (not a selection candidate): native AODV on the attack cases of `stab`.

Same topologies, attackers, flows and seeds as the stab rows, so results are paired with them.
Attackers silently drop data packets; they do not send false route replies (same as for the other methods).
python aodv_attack.py run --out FILE --until HH:MM [--topos 12]  |  python aodv_attack.py compare STAB AODV
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

FIRST = 201


def jobs(topos):
    from experiments.rl_ai.suites import STAB
    for t in range(FIRST, FIRST + topos):
        for case, opt in STAB.items():
            if opt.get("attack"):
                yield dict(exp="aodv_saldiri", case=case, n=50, attack=opt["attack"], topo=t, seed=t, policy="aodv",
                           opt={"energy": 2000.0, **opt}, lag=0.0)


def run(job):
    from experiments.rl_ai import env
    from experiments.rl_ai.evaluate import KEYS
    seen = {}

    class AodvSimulator(env.NS3Simulator):
        def configure(self, scenario):
            """The base class rejects attacks on native routing; only the separate AODV program supports them."""
            clean = scenario.model_copy(deep=True); clean.attack.attack_type = env.AttackType.NONE
            super().configure(clean); self.scenario = scenario.model_copy(deep=True)

        def stop(self):
            if self.state is not None and "security" in self.state.snapshot:
                seen.update(self.state.snapshot["security"])
            super().stop()

    env.NS3Simulator, env.EXE = AodvSimulator, Path.home() / "tools/manetaodv/ns3.47-manet-ipc-default"
    row = {k: job[k] for k in KEYS}
    r, _ = env.episode(env.scenario(job["n"], job["topo"], **job["opt"]), job["seed"], None)
    r["react"] = None  # AODV exposes no per-neighbour decisions, so reaction time is undefined, not zero
    r["attack_dropped"], r["attack_seen"] = seen.get("dropped_packets"), seen.get("eligible_packets")
    return row | r, []


def rows(path):
    return [r for r in map(json.loads, Path(path).open(encoding="utf8")) if "error" not in r and r.get("apdr") is not None]


def compare(stab, aodv, draws=10000):
    """Mean attack-window delivery and AODV difference; topology-clustered 95% bootstrap interval.
    rl/ai are averaged over their training seeds before pairing."""
    base = {(r["case"], r["topo"]): r["apdr"] for r in aodv}
    cell = defaultdict(list)
    for r in stab:
        if (r["case"], r["topo"]) in base:
            cell[r["policy"].partition("@")[0], r["case"], r["topo"]].append(r["apdr"])
    rng, out = np.random.default_rng(1), {}
    for m in sorted({k[0] for k in cell}):
        for case in ["hepsi", *sorted({k[1] for k in cell})]:
            topo = defaultdict(list)
            for (mm, c, t), v in cell.items():
                if mm == m and case in ("hepsi", c):
                    topo[t].append((np.mean(v), base[c, t]))
            per = np.array([np.mean(v, 0) for v in topo.values()]); d = per[:, 0] - per[:, 1]
            lo, hi = np.percentile(d[rng.integers(0, len(d), (draws, len(d)))].mean(1), [2.5, 97.5])
            out[m, case] = dict(n=len(d), method=per[:, 0].mean(), aodv=per[:, 1].mean(), diff=d.mean(), lo=lo, hi=hi)
    return out


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run"); a.add_argument("--out", type=Path, required=True); a.add_argument("--until", required=True)
    a.add_argument("--topos", type=int, default=12); a.add_argument("--workers", type=int, default=11); a.add_argument("--only")
    b = sub.add_parser("compare"); b.add_argument("stab"); b.add_argument("aodv")
    a = ap.parse_args()
    if a.cmd == "run":
        from experiments.rl_ai.evaluate import SEC_PER_NODE, schedule
        from experiments.rl_ai.train import deadline
        todo = [j for j in jobs(a.topos) if not a.only or a.only == j["case"]]
        schedule(run, todo, a.out, a.workers, deadline(a.until), lambda j: SEC_PER_NODE * j["n"])
        return
    print("| Yöntem | Koşul | Yerleşim | Yöntem % | AODV % | Fark [%95 GA] |\n|---|---|---|---|---|---|")
    for (m, case), v in compare(rows(a.stab), rows(a.aodv)).items():
        print(f"| {m} | {case} | {v['n']} | {v['method']:.1f} | {v['aodv']:.1f} | {v['diff']:+.1f} [{v['lo']:+.1f}, {v['hi']:+.1f}] |")


if __name__ == "__main__":
    main()
