"""Headroom check before any new method is designed: how much could a policy gain at most?

mask:X  policy X with perfect attacker knowledge (attackers leave the neighbour list while the attack is on)
deger   knows attackers and their drop rate; every node knows every node's value V = expected delivery of the best
        path, V(i) = max_j prr_ij * .98 * (1 - drop_j) * V(j). The ideal of a method that shares path values
yol     knows attackers and positions: follows a shortest attacker-free path (static networks only)
These use labels. They are measuring sticks, not methods. Layouts 601-620 are development layouts.

python tavan.py --models DIR --out FILE [--layouts 6] [--workers 3]
"""
import argparse
import json
import math
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P  # noqa: E402
from experiments.rl_ai.suites import STAB  # noqa: E402
from experiments.rl_ai.suites import MOVE  # noqa: E402

# Extended attacks (needs the KURT_SALDIRI=1 build): sinkhole, on-off blackhole, tampering, insider flood, jamming, mixed.
YENI = dict(sh=dict(attack="sinkhole"), oo=dict(attack="onoff"), tm=dict(attack="tamper"), fl=dict(attack="flood"),
            jm=dict(attack="jam", frac=.04), mx=dict(attack="mixed"))
STAB = {**STAB, **{f"sabit_{k}": v for k, v in YENI.items()}, **{f"hareketli3_{k}": {**MOVE["hareketli3"], **v} for k, v in YENI.items()}}
from experiments.yayin import ortam  # noqa: E402

CASES = ("sabit_bh", "sabit_gh50", "sabit_gh25", "hareketli3_bh", "hareketli3_gh25")
POLICIES = ("fz", "rl@1", "ai@1", "mask:ai@1", "mask:rl@1", "deger", "yol")


class Masked(P.Policy):
    bad, on, off = frozenset(), 0.0, 0.0

    def decide(self, observations, keep=False):
        if observations and self.on <= observations[0].simulation_time_s < self.off:
            observations = [o if o.destination_id in self.bad else o.model_copy(update=dict(neighbors=[n for n in o.neighbors if n.node_id not in self.bad])) for o in observations]
        return super().decide(observations, keep)


class Path_(P.Policy):
    """Shortest attacker-free path from true positions; falls back to the fuzzy-weighted score."""
    bad, adj = frozenset(), {}

    def decide(self, observations, keep=False):
        out, dist = super().decide(observations, keep), {}
        for (_, t), info in out.items():
            if t not in dist:
                dist[t] = env._bfs(self.adj, t, self.bad)
            near = [n for n in info["obs"].neighbors if n.node_id in dist[t] and n.node_id not in self.bad]
            if near:
                info["hop"] = min(near, key=lambda n: (dist[t][n.node_id], -(n.outgoing_prr or n.prr or 0), n.node_id)).node_id
        return out


class Value(P.Policy):
    """Best expected end-to-end delivery from measured link quality and true drop rates (positions are not used)."""
    bad, on, off, drop = frozenset(), 0.0, 0.0, 0.0

    def decide(self, observations, keep=False):
        out, now = super().decide(observations, keep), observations[0].simulation_time_s if observations else 0
        drop = self.drop if self.on <= now < self.off else 0.0
        for t in {t for _, t in out}:
            links = {a: [(n.node_id, P.T.clamp(math.sqrt((n.incoming_prr or 0) * (n.outgoing_prr or 0))) * .98) for n in i["obs"].neighbors]
                     for (a, d), i in out.items() if d == t}
            v = {t: 1.0}
            for _ in range(25):
                new = {a: max((p * (1 - drop * (b in self.bad)) * v.get(b, 0) for b, p in row), default=0) for a, row in links.items()} | {t: 1.0}
                if new == v:
                    break
                v = new
            for (a, d), info in out.items():
                if d == t and links[a]:
                    hop = max(links[a], key=lambda e: (e[1] * (1 - drop * (e[0] in self.bad)) * v.get(e[0], 0), -e[0]))[0]
                    if v.get(hop, 0) > 0:
                        info["hop"] = hop
        return out


def make(name, sc, models):
    if name.startswith("feb2"):  # feb2/p2/s1: see feb2.py; hand-set rules, fixed recovery
        from experiments.yayin.feb2 import Bellman2
        pol = Bellman2().options(name.split("/")[1:])
        pol.on, pol.off = sc["attack"]["start_time_s"], sc["attack"]["end_time_s"]
        return pol
    if name.startswith("feb"):  # feb = hand-set rules, honest adverts; febL = attackers lie; febN = values not shared; febO = true drop rates; febB = Beta estimator
        from experiments.yayin.bellman import Bellman
        flags, _, file = name[3:].partition("@")
        prior = int("".join(c for c in flags if c.isdigit()) or 10) / 100  # feb20 = untested price .20
        pol = Bellman(dict(np.load(Path(models) / file / "best.npz")) if file else None, share="N" not in flags,
                      estimator="oracle" if "O" in flags else "beta" if "B" in flags else "mlp" if "M" in flags else "fuzzy", prior=prior)
        pol.modes = (bool(file) or "C" in flags) and not set("RS") & set(flags)  # C = hand-set copy decision on; S = fixed recovery, the same as kurt:X gets
        pol.truth = {v: sc["attack"].get("packet_drop_probability", 0.0) for v in sc["attack"].get("malicious_node_ids", [])}
        pol.tries = 0 if "R" in flags else 3  # R = recovery off (evidence timers only)
        pol.liars = frozenset(sc["attack"].get("malicious_node_ids", [])) if "L" in flags else frozenset()
        pol.on, pol.off = sc["attack"]["start_time_s"], sc["attack"]["end_time_s"]
        return pol
    recover = name.startswith("kurt:"); name = name.removeprefix("kurt:")  # kurt:X = policy X with the same loss recovery
    mask = name.startswith("mask:"); name = name.removeprefix("mask:")
    kind, _, seed = name.partition("@")
    cls = Masked if mask else {"yol": Path_, "deger": Value}.get(kind, P.Policy)
    if recover:
        cls = ortam.with_recovery(cls)
    net = "fw" if kind in ("yol", "deger") else kind
    pol = cls(net, dict(np.load(Path(models) / f"{kind}_{seed}" / "best.npz")) if seed else None)
    pol.bad, pol.on, pol.off = set(sc["attack"].get("malicious_node_ids", [])), sc["attack"]["start_time_s"], sc["attack"]["end_time_s"]
    if kind == "deger":
        pol.drop = sc["attack"].get("packet_drop_probability", 0.0)
    if kind == "yol":
        pos = {v["node_id"]: (v["position"]["x"], v["position"]["y"]) for v in sc["nodes"]}
        pol.adj = {a: [b for b in pos if b != a and (pos[a][0] - pos[b][0]) ** 2 + (pos[a][1] - pos[b][1]) ** 2 <= (.9 * env.RANGE) ** 2] for a in pos}
    return pol


def run(job):
    row = dict(job); models = row.pop("models")
    try:
        sc = env.scenario(50, job["topo"], energy=2000.0, **STAB[job["case"]])
        # X+8 = X with a recovery budget of 8 per packet; X+t20+r1+d100+f30 = timer 20 ms, 1 retry, deadline 100 ms, wait ceiling 30 ms
        name, *opts = job["policy"].split("+")
        pol = make(name, sc, models)
        for o in opts:
            if o.isdigit():
                pol.budget = int(o)
            elif o[0] == "b":
                pol.budget = int(o[1:])
            elif o[0] == "t":
                pol.timer = int(o[1:]) / 1000
            elif o[0] == "r":
                pol.tries = int(o[1:])
            elif o[0] == "d":  # d100 = recovered packets older than 100 ms are dropped
                pol.deadline = int(o[1:]) / 1000
            elif o[0] == "f":  # f20 = first wait 20 ms, also the ceiling of the adaptive wait
                pol.first = pol.cap = int(o[1:]) / 1000
            elif o == "kb":  # kb = fuzzy channel-or-attacker layer (kanal.py); use with s3
                from experiments.yayin.kanal import KanalBulanik
                pol.kanal = KanalBulanik()
            elif o[0] == "k":  # k2 = adaptive wait mean + 2 deviations (default 4)
                pol.k = int(o[1:])
            elif o[0] == "c":  # c2 = always 2 copies at once
                pol.copies = int(o[1:])
            elif o[0] == "g":  # g40 = 2 copies at once only when the fuzzy risk of the chosen hop >= 0.40
                pol.gate = int(o[1:]) / 100
            elif o[0] == "s":  # s3 = defences: 1 watchdog, 2 advertisement filter, 3 both
                pol.defend = int(o[1:])
            elif o[0] == "l":  # l10 = at most 10 extra sends per second per node
                pol.rate = int(o[1:])
            elif o[0] == "a":  # a1000 = per-neighbour wait from samples younger than 1000 ms
                pol.peer = int(o[1:]) / 1000
            elif o[0] == "m":  # m150 = ceiling of the adaptive wait 150 ms (first wait unchanged)
                pol.cap = int(o[1:]) / 1000
            elif o[0] == "q":  # q20 = MAC queue of 20 packets instead of 100 (less waiting in full queues)
                sc["network"]["max_queue_packets"] = int(o[1:])
            elif o[0] == "o":  # o1000 = backups heard forwarding in the last 1000 ms go first
                pol.prefer = int(o[1:]) / 1000
            elif o[0] == "h":  # h50 = packets 100 ms old wait 50 % of the normal time
                pol.aged = int(o[1:]) / 100
            elif o[0] == "y":  # y3 = MAC gives up a frame after 3 attempts instead of 7 (link breaks found sooner)
                sc["network"]["mac_retry"] = int(o[1:])
            elif o[0] == "u":  # u1 = after a link break, frames queued for the same neighbour go to recovery at once
                pol.purge = int(o[1:])
            elif o[0] == "p":  # p7 = recovered packets sent with 802.11e user priority 7 (voice); QoS build only
                pol.tos = int(o[1:]) << 5
        r, _ = ortam.episode(sc, job["topo"], pol)
        r["hellos"], r["triggered"] = getattr(pol, "hellos", None), getattr(pol, "triggered", None)
    except Exception as e:
        r = dict(error=repr(e)[:300])
    r.pop("series", None); r.pop("react", None)
    return row | r


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--models", required=True); ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--policies", default=",".join(POLICIES)); ap.add_argument("--cases", default=",".join(CASES)); ap.add_argument("--first", type=int, default=601)
    ap.add_argument("--layouts", type=int, default=6); ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args(); done = set()
    if a.out.exists():
        done = {(r["case"], r["topo"], r["policy"]) for r in map(json.loads, a.out.open()) if "error" not in r}
    todo = [dict(case=c, topo=t, policy=p, models=a.models) for t in range(a.first, a.first + a.layouts) for c in a.cases.split(",") for p in a.policies.split(",")
            if not (p == "yol" and c.startswith("hareketli")) and (c, t, p) not in done]
    with mp.get_context("fork").Pool(a.workers, maxtasksperchild=1) as pool, a.out.open("a", buffering=1) as f:
        for row in pool.imap(run, todo, chunksize=1):
            f.write(json.dumps(row) + "\n")


if __name__ == "__main__":
    main()
