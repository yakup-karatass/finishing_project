"""Runs one episode with the loss-recovery simulator. Old policies can use the same recovery, so comparisons stay fair."""
import os
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.rl_ai import env, policies as P  # noqa: E402

EXE = Path(os.environ.get("KURT_EXE", Path.home() / "tools/manetkurtarma/ns3.47-manet-ipc-default"))
if os.environ.get("BASE_EXE"):  # policies without recovery on another build too (extended attacks)
    env.EXE = Path(os.environ["BASE_EXE"])
Base = env.NS3Simulator


def simulator(policy):
    class Sim(Base):
        def apply_actions(self, actions):
            ask = self.bridge.request

            def request(message):
                message.payload["recovery"] = policy.plans(policy.out)
                answer = ask(message)
                policy.heard(answer.payload["recovery"])
                return answer
            self.bridge.request = request
            try:
                return super().apply_actions(actions)
            finally:
                self.bridge.request = ask

        def get_metrics(self):
            m = super().get_metrics()
            log = getattr(policy, "metrics_log", None)
            if log is not None:  # (decision clock, packets received, mean delay of all received so far)
                log.append((getattr(policy, "clock", 0.0), m.packets_received, m.average_delay_ms or 0.0))
            return m
    return Sim


def episode(sc, seed, policy, **kw):
    if not hasattr(policy, "plans"):
        return env.episode(sc, seed, policy, **kw)
    decide = policy.decide

    def remember(*a, **k):
        policy.out = decide(*a, **k)
        return policy.out
    policy.decide = remember
    old = env.EXE, env.NS3Simulator
    env.EXE, env.NS3Simulator = EXE, simulator(policy)
    try:
        r, traj = env.episode(sc, seed, policy, **kw)
        rep = getattr(policy, "report", {})
        r.update({k: rep.get(k) for k in ("extra", "resent", "copies", "returned", "gave_up", "expired", "late", "late_wait_s", "link_loss", "purged")})
        return r, traj
    finally:
        env.EXE, env.NS3Simulator = old; policy.decide = decide


def with_recovery(cls):
    """Give an existing policy class the same recovery; backups follow the order of its own scores."""
    class Recovering(cls):
        tries, timer, copies, budget, report = 3, .04, 1, 4, {}
        deadline, first, cap, k = 0, .06, .3, 4  # deadline 0: off; the defaults give the old behaviour
        gate = None  # risk of the chosen hop at or above gate: send `copies` at once (proactive duplicate)
        defend, rate = 0, 0  # defences, see manet-recovery.h (bit 1 watchdog, bit 2 advertisement filter; rate = extra sends/s/node)
        prefer, aged = 0, 1  # see manet-recovery.h Plan
        purge = 0  # 1: on a MAC link break, take the frames still queued for that neighbour out and recover them at once
        peer = 0  # > 0: per-neighbour adaptive wait from samples younger than peer seconds
        tos = 0  # IP TOS of recovered packets; needs the QoS build (0xe0 = voice class, 0xa0 = video class)

        def decide(self, observations, keep=False):
            kept = []
            names = dict(ai="ai_heads", rl="anfis_logits", fx="fx_logits", fr="fr_logits")  # backups follow the actor's own scores
            old = getattr(P, names[self.kind]) if self.kind in names else None
            if old:
                def spy(*a):
                    z = old(*a); kept.append(z[0] if isinstance(z, tuple) else z)
                    return z
                setattr(P, names[self.kind], spy)
            try:
                out = super().decide(observations, keep)
            finally:
                if old:
                    setattr(P, names[self.kind], old)
            at = 0
            for info in out.values():
                k = len(info["ids"])
                if not k:
                    continue
                z = kept[0][at:at + k] if kept else np.array([f["suit"] * (1 - f["risk"]) for f in info["feats"]]); at += k
                order = [info["ids"][i] for i in np.argsort(-z, kind="stable")]
                info["order"] = [info["hop"]] + [n for n in order if n != info["hop"]] if info["hop"] is not None else order
            if getattr(self, "kanal", None) is not None:  # +kb: fuzzy channel-or-attacker layer (kanal.py)
                self.kanal.gate(out, self.report)
            return out

        def plans(self, out):
            extra = {}
            if self.deadline or self.first != .06 or self.cap != .3 or self.k != 4:
                extra = dict(deadline_s=self.deadline, first_s=self.first, cap_s=self.cap, k=self.k)
            if self.tos:
                extra["tos"] = self.tos
            if self.defend:
                extra["defend"] = self.defend
            if self.rate:
                extra["rate_pps"] = self.rate
            if self.peer:
                extra["peer_age_s"] = self.peer
            if self.prefer:
                extra["prefer_s"] = self.prefer
            if self.aged != 1:
                extra["aged"] = self.aged
            if self.purge:
                extra["purge"] = 1
            rows = [dict(node_id=a, destination_id=t, order=i["order"][:6], timer_s=self.timer, budget=self.budget, tries=self.tries,
                         copies=self.copies_for(i), **extra)
                    for (a, t), i in out.items() if i.get("order")]
            return [self.kanal.plan(r) for r in rows] if getattr(self, "kanal", None) is not None else rows

        def copies_for(self, info):
            if self.gate is None:
                return self.copies
            risk = next((f["risk"] for f, n in zip(info["feats"], info["ids"]) if n == info["hop"]), 0.0)
            return 2 if risk >= self.gate else 1

        def heard(self, report):
            self.report = report
    return Recovering
