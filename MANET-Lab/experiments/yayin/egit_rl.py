"""Recovery-aware Fuzzy-MAPPO: fine-tunes the trained ANFIS actor (rl@3) with loss recovery inside the training loop.

rl@3 was trained without recovery. With recovery on, a good next hop is a different thing: a backup neighbour can take a lost
packet, and each extra transmission costs air time. Here the same 27-rule ANFIS actor and MAPPO trainer (experiments/rl_ai/train.py)
learn with the recovery simulator, on the hard 25-node scenes of egit.py, with a price per extra transmission.
Backups follow the order of the actor's own scores, so the actor decides both the next hop and the recovery order.

python egit_rl.py --out DIR --until HH:MM [--start ~/stab/models/rl_3] [--no-recovery] [--delay 0.2] [--max-iters 60] [--workers 4] [--seed 1]
                  [--kind fx] [--genis] [--kb]
--kind fx: fine-tunes the two-stage fx actor instead (give --start, e.g. a fx_N model folder).
--kind fr: fuzzy-anchored residual actor, starts as Fuzzy-only (zero residual); train.py --res-l2 sets the price of leaving it.
--genis: scenes also carry sinkhole, tamper, insider flood, jamming and on-off attacks (needs the KURT_SALDIRI=1 build);
  validation rotates over all of them, so best.npz is chosen across attacks. Same seeds as egit.scene.
--kb: the fuzzy channel-or-attacker layer (kanal.py) runs inside training, so the actor learns with its distrust and rates.
--delay L: per step, minus L * (delivered / expected) * min(4, mean delay of the step's deliveries / 25 ms). At most 0.8 per
delivered packet, below the 1 a lost packet costs, so dropping a slow packet never pays.
--no-recovery: identical fine-tuning without recovery; separates "trained with recovery" from "trained longer".
Seeds: 10000+ training, 5000+ validation (egit.scene). Layouts 601+ and 701+ are never used here.
"""
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P, train as T  # noqa: E402
from experiments.yayin import egit, ortam  # noqa: E402
from experiments.yayin.kanal import KanalBulanik  # noqa: E402

COST = egit.COST
OPT = dict(start=None, recovery=True, delay=0.0, kind="rl", genis=False, kb=False)
GENIS = (("none", .08, {}), ("blackhole", .2, {}), ("grayhole", .2, {}), ("sinkhole", .12, {}), ("tamper", .1, {}),
         ("flood", .12, dict(frac=(.08, .16))), ("jam", .1, dict(frac=(.04, .04))), ("onoff", .08, {}))


def scene_genis(seed, collect):
    """egit.scene with the extended attacks. Training draws an attack by weight; validation cycles through all but none."""
    r = random.Random(seed if collect else 777 + seed)
    if collect:
        name, _, extra = r.choices(GENIS, [g[1] for g in GENIS])[0]
    else:
        name, _, extra = [g for g in GENIS if g[0] != "none"][seed % (len(GENIS) - 1)]
    on = r.uniform(9, 11); lo, hi = extra.get("frac", (.2, .36))
    sc = env.scenario(25, (10000 if collect else 5000) + seed, attack=name, drop=r.uniform(.25, .8), frac=r.uniform(lo, hi), flows=2,
                      rate=r.choice([100, 200, 200, 300]), speed=r.choice([0, 2, 3, 3, 5]), spacing=r.choice([.5, .5, .6]), hops=(3, 7),
                      warm=7, on=on, off=on + 11, stop=on + 12, dur=on + 13)
    return sc, False


class Recovering(ortam.with_recovery(P.Policy)):
    """Old policy class with recovery; remembers the extra-transmission counter before each step."""
    clock = 0.0

    def decide(self, observations, keep=False):
        if observations:
            self.clock = round(observations[0].simulation_time_s, 6)
        return super().decide(observations, keep)

    def heard(self, report):
        super().heard(report)
        self.__dict__.setdefault("extra", []).append((self.clock, report["extra"]))


def rollout(job):
    kind, w, seed, collect, _ = job
    for k in range(50):
        try:
            sc, _ = (scene_genis if OPT["genis"] else egit.scene)(seed + k * (1_000_003 if collect else 100), collect); break
        except ValueError:
            continue
    pol = (Recovering if OPT["recovery"] else P.Policy)(kind, w, sample_seed=seed if collect else None)
    if OPT["delay"] and OPT["recovery"]:
        pol.metrics_log = []
    if OPT["kb"] and OPT["recovery"]:
        pol.kanal = KanalBulanik()
    r, traj = ortam.episode(sc, 1 + seed % 100000, pol, collect=collect)
    if traj and OPT["recovery"]:
        fl = sc["traffic"]["flows"]; per = fl[0]["data_rate_kbps"] * 1000 * .1 / 8 / 512 * len(fl)
        seen = [(t, n) for t, n in getattr(pol, "extra", []) if t >= fl[0]["start_time_s"]]
        extra = [b[1] - a[1] for a, b in zip(seen, seen[1:])][:len(traj)]
        extra += [0] * (len(traj) - len(extra))
        for s, e in zip(traj, extra):
            s["r"] -= COST * min(20.0, float(e) / per)
        if OPT["delay"]:
            log = [x for x in pol.metrics_log if x[0] >= fl[0]["start_time_s"]]
            pen = []
            for (_, n0, d0), (_, n1, d1) in zip(log, log[1:]):
                got = n1 - n0
                step = (d1 * n1 - d0 * n0) / got if got > 0 else 0.0  # mean delay of this step's deliveries
                pen.append(OPT["delay"] * min(2.0, got / per) * min(4.0, max(0.0, step) / 25))
            pen = (pen + [0.0] * len(traj))[:len(traj)]
            for s, p in zip(traj, pen):
                s["r"] -= p
    r.pop("series", None); r.pop("react", None)
    return r, traj


INIT = P.init_params  # the original; main() replaces P.init_params with start()


def start(kind, seed):
    return dict(np.load(Path(OPT["start"]).expanduser() / "best.npz")) if OPT["start"] else INIT(kind, seed)


def main():
    args = sys.argv[1:]
    OPT["recovery"] = "--no-recovery" not in args; args = [a for a in args if a != "--no-recovery"]
    for flag in ("genis", "kb"):
        OPT[flag] = f"--{flag}" in args; args = [a for a in args if a != f"--{flag}"]
    if "--kind" in args:
        i = args.index("--kind"); OPT["kind"] = args[i + 1]; del args[i:i + 2]
    if "--delay" in args:
        i = args.index("--delay"); OPT["delay"] = float(args[i + 1]); del args[i:i + 2]
    if "--start" in args:
        i = args.index("--start"); OPT["start"] = args[i + 1]; del args[i:i + 2]
    elif OPT["kind"] == "rl":
        OPT["start"] = "~/stab/models/rl_3"
    elif OPT["kind"] == "fr":
        OPT["start"] = None  # fr starts from its zero residual, i.e. from Fuzzy-only
    else:
        sys.exit("--kind fx needs --start (a fx model folder with best.npz)")
    T.rollout, P.init_params = rollout, start  # the pool forks after this, so workers see the new rollout
    sys.argv = [sys.argv[0], OPT["kind"], *args]
    T.main()


if __name__ == "__main__":
    main()
