"""Stability suites of PLAN.md. python suites.py stab --models DIR --out FILE --until HH:MM [--topos 20]

Policy names: fz, fm, aodv, rl@S / ai@S / ainf@S = training seed S, rl0@S = untrained.
All policies of one (condition, topology) share topology, attackers, flows and ns-3 seed.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P  # noqa: E402
from experiments.rl_ai.evaluate import KEYS, SEC_PER_NODE, schedule  # noqa: E402
from experiments.rl_ai.train import deadline  # noqa: E402

BH, GH, G25 = dict(attack="blackhole"), dict(attack="grayhole", drop=.5), dict(attack="grayhole", drop=.25)
MOVE = {f"hareketli{v}": dict(speed=float(v)) for v in (1, 3, 5)}
STAB = {"sabit_bh": BH, "sabit_gh50": GH, "sabit_gh25": G25, "sabit_yok": {},
        **{f"{k}_bh": {**m, **BH} for k, m in MOVE.items()},
        "hareketli3_gh25": {**MOVE["hareketli3"], **G25}, "hareketli3_yok": MOVE["hareketli3"]}
LONG = dict(corner=True, flows=2, warm=26, on=32, off=48, stop=52, dur=54)
SEEDS = (1, 2, 3)
ALL = ["fz", "fm"] + [f"{k}@{s}" for s in SEEDS for k in ("rl", "ai")]


def suite(name, topos, pick):
    """Yield jobs, one topology block after another. `pick` = validation-chosen seed per model."""
    best = ["fz", "fm", f"rl@{pick['rl']}", f"ai@{pick['ai']}"]
    for t in range(201, 201 + topos):
        def job(case, n, p, opt, lag=0.0):
            return dict(exp=name, case=case, n=n, attack=opt.get("attack", "none"), topo=t, seed=t, policy=p, opt={"energy": 2000.0, **opt}, lag=lag)
        if name == "stab":
            for case, opt in STAB.items():
                extra = ["aodv"] if opt.get("attack") is None else ["rl0@1"]
                for p in ALL + extra:
                    yield job(case, 50, p, opt)
        elif name == "olcek":
            for n, cases in ((100, ("sabit_bh", "sabit_gh25", "hareketli3_bh", "hareketli3_gh25")), (200, ("hareketli3_bh", "hareketli3_gh25"))):
                for case in cases:
                    for p in best:
                        yield job(case, n, p, STAB[case])
        elif name == "uzun":
            for case, opt in {"uzun_bh": BH, "uzun_gh25": G25, "uzun_yok": {}}.items():
                for p in best + (["aodv"] if not opt else []):
                    yield job(case, 100, p, {**opt, **LONG})
        elif name == "bulanik":  # fuzzy ablation, paired with the stab rows; only when time is left
            for case in ("sabit_bh", "sabit_gh25", "hareketli3_bh", "hareketli3_gh25"):
                yield job(case, 50, "ainf@1", STAB[case]) | {"exp": "stab"}
        elif name == "gecikme":
            for lag in (0, 1, 2, 4):
                for p in ("fz", best[2], best[3]):
                    yield job(f"gecikme{lag}", 50, p, BH, float(lag))


def run(job):
    row, log = {k: job[k] for k in KEYS}, []
    try:
        kind, _, seed = job["policy"].partition("@")
        sc = env.scenario(job["n"], job["topo"], **job["opt"])
        if kind == "aodv":
            policy = None
        elif kind in ("fz", "fm"):
            policy = P.Policy(kind)
        else:
            net = {"rl": "rl", "rl0": "rl", "ai": "ai", "ainf": "ai", "fx": "fx", "fx0": "fx", "af": "rl", "ca": "rl", "ov": "rl"}[kind]
            w = P.init_params(net, int(seed)) if kind in ("rl0", "fx0") else dict(np.load(Path(job["models"]) / f"{kind if kind not in ('af', 'ca', 'ov') else 'rl'}_{seed}" / "best.npz"))
            policy = P.Policy(kind if kind in ("af", "ca", "ov") else net, w, blind=kind == "ainf")
        r, _ = env.episode(sc, job["seed"], policy, log=log, lag=job["lag"])
    except Exception as e:
        r = dict(error=repr(e)[:300])
    return row | r, log


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("suite", choices=("stab", "olcek", "uzun", "gecikme", "bulanik")); ap.add_argument("--models", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True); ap.add_argument("--until", required=True); ap.add_argument("--topos", type=int, default=20)
    ap.add_argument("--workers", type=int, default=11); ap.add_argument("--only", help="keep cases containing this text"); ap.add_argument("--policies")
    a = ap.parse_args(); pick = {}
    for k in ("rl", "ai"):  # the seed shown in the large runs is chosen on validation topologies, never on test results
        val = {s: max(json.loads(x).get("val", -1) for x in (a.models / f"{k}_{s}" / "train.jsonl").open()) for s in SEEDS if (a.models / f"{k}_{s}" / "DONE").exists()}
        pick[k] = max(val, key=val.get) if val else 1
    todo = [j | {"models": str(a.models)} for j in suite(a.suite, a.topos, pick)
            if (not a.only or a.only in j["case"]) and (not a.policies or j["policy"] in a.policies.split(","))]
    print(a.suite, "validation pick", pick, flush=True)
    schedule(run, todo, a.out, a.workers, deadline(a.until), lambda j: SEC_PER_NODE * j["n"] * j["opt"].get("dur", 40) / 40)


if __name__ == "__main__":
    main()
