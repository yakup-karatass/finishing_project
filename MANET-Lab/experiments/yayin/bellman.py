"""Fuzzy Evidence Bellman routing (working name FEB). Candidate method of the publication study.

Every node i keeps, for each neighbour j, fast evidence about forwarding and turns it into a drop belief D_ij with
a small TSK fuzzy rule base. One-hop value q_ij = link * (1 - D_ij) * (1 - congestion). Path value
V_i(d) = q_ij* V_j(d). Each node adds V_i(d) and its current path to the 1 s HELLO. A neighbour's claim is always
multiplied by the receiver's own evidence. Nothing else is shared; attacker labels are never read by the policy.

The exchange is emulated here in Python: a message is published once per second and arrives with probability PRR.
`liars` belongs to the attack model: these nodes advertise a perfect direct path while the attack is on.
"""
from __future__ import annotations

import math
import time

import numpy as np

from experiments.rl_ai import policies as P

HELLO = 1.0  # simulator hello period
MAX_PATH = 16
GRID = [(a, b, c) for a in range(3) for b in range(3) for c in range(3)]


def initial(untested=.1):
    """Hand-set rule base. Inputs: share of missed forwardings in the last ~5 packets (sudden) and ~30 packets (persistent),
    and amount of evidence. Output: D = belief that the neighbour drops. `untested` is the price of the unknown."""
    u = untested
    table = [  # evidence little, some, much
        [[u, .03, .02], [u, .25, .25], [.2, .5, .6]],      # sudden low : persistent low / medium / high
        [[.2, .10, .06], [.3, .40, .40], [.4, .7, .7]],    # sudden medium
        [[.5, .80, .80], [.6, .90, .90], [.7, .95, .97]]]  # sudden high
    d = np.array(table).reshape(27)
    return dict(theta=np.log(d / (1 - d)), centers=np.array([[0., .4, 1.], [.02, .28, .9], [0., .55, .95]]),
                log_sigma=np.log(np.array([[.12, .15, .2], [.08, .12, .3], [.2, .2, .2]])),
                mode=modes_by_rule(), **shared())


# Second output of the rule base: what to do with the packet after choosing the next hop.
# 0 = hand it over and forget, 1 = resend elsewhere if it is not heard going on, 2 = also send a second copy at once.
def shared():
    return dict(lin=np.zeros((3, 3)), kappa=np.array(math.log(12.0)), stick=np.array(1.2), jam=np.array(-1.5))


def modes_by_rule():
    """Start: always ready to resend; a copy is considered only when the chosen neighbour is unknown or suspicious."""
    m = np.zeros((27, 3)); m[:, 1] = 2.0; m[:, 2] = -1.0
    for k, (sudden, persistent, amount) in enumerate(GRID):
        m[k, 2] += 1.0 * (amount == 0) + .5 * (sudden == 2 or persistent == 2)
    return m


def rules(w, z):
    """Normalised rule strengths. z = (sudden, persistent, amount) per neighbour."""
    mu = np.exp(-(z[:, :, None] - w["centers"]) ** 2 / (2 * np.exp(2 * w["log_sigma"])))
    idx = np.array(GRID)
    fire = mu[:, 0, idx[:, 0]] * mu[:, 1, idx[:, 1]] * mu[:, 2, idx[:, 2]]
    return fire / (fire.sum(1, keepdims=True) + 1e-12)


def estimate(w, z, kind, prior=.1):
    """(drop belief, action scores) per neighbour from the fuzzy rules, or from the two comparison estimators."""
    if kind == "mlp":  # same inputs, same outputs, same number of parameters, no rules
        out = np.tanh(z @ w["W1"] + w["b1"]) @ w["W2"] + w["b2"]
        return 1 / (1 + np.exp(-out[:, 0])), out[:, 1:]
    if kind == "beta":  # posterior mean of a Beta(a, b) prior on dropping
        n = 4 * z[:, 2] / np.maximum(1e-9, 1 - z[:, 2]); a, b = np.exp(w["ab"]) if "ab" in w else (prior * 2, 2 - prior * 2)
        d = (z[:, 1] * n + a) / (n + a + b)
        return d, np.stack([np.ones_like(d), d, z[:, 2]], 1) @ w["M"] if "M" in w else np.tile([0., 2., -1.], (len(d), 1))
    fire = rules(w, z)
    return 1 / (1 + np.exp(-(fire @ w["theta"]))), fire @ w["mode"]


def alternative(u, c):
    """Value of the best other neighbour relative to the chosen one."""
    rest = np.delete(u, c)
    return float(np.clip(rest.max() / (u[c] + 1e-9), 0, 1.5)) if len(rest) else 0.0


class Evidence:
    """Forwarded / missed packets per neighbour from the node's own recovery timers, with slow forgetting."""

    def __init__(self, slow=25.0):
        self.slow, self.last, self.t = slow, (0, 0, 0), None
        self.ok = self.fail = self.ok5 = self.fail5 = 0.0; self.new = (0.0, 0.0)

    def update(self, now, total):
        heard, missed, late = (a - b for a, b in zip(total, self.last))
        self.last = total
        new = self.new = (heard + late, missed - late)  # a late forwarding takes an earlier miss back
        dt = 0.0 if self.t is None else now - self.t
        self.t = now
        packets = heard + missed
        idle = math.exp(-dt / self.slow)  # without packets the opinion fades and the neighbour becomes "untested" again
        keep, keep5 = idle * math.exp(-packets / 30), idle * math.exp(-packets / 5)
        self.ok, self.fail = self.ok * keep + new[0], max(0.0, self.fail * keep + new[1])
        self.ok5, self.fail5 = self.ok5 * keep5 + new[0], max(0.0, self.fail5 * keep5 + new[1])

    def inputs(self):
        """(sudden, persistent, amount)"""
        n, n5 = self.ok + self.fail, self.ok5 + self.fail5
        return (self.fail5 / n5 if n5 > 1e-6 else 0.0), (self.fail / n if n > 1e-6 else 0.0), n / (n + 4)


class Bellman(P.Policy):
    def __init__(self, weights=None, sample_seed=None, share=True, seed=0, estimator="fuzzy", prior=.1):
        super().__init__("fw", None, sample_seed)
        self.kind, self.w, self.share = "feb", weights or initial(prior), share
        self.prior = prior; self.net = np.random.default_rng(seed)
        self.counts, self.tries, self.copies, self.timer, self.budget = {}, 3, 1, .04, 4
        self.ev, self.pub, self.inbox, self.hellos, self.triggered = {}, {}, {}, 0, 0
        self.liars, self.on, self.off = frozenset(), 0.0, 0.0
        self.trace, self.estimator, self.truth, self.modes, self.extra = None, estimator, {}, False, []

    def _scores(self, o):
        """Candidate ids, one-hop beliefs and path values. Uses only node o's observation, evidence and received HELLOs."""
        rows = []
        now = o.simulation_time_s
        for n in o.neighbors:
            link = P.T.clamp(math.sqrt((n.incoming_prr or 0) * (n.outgoing_prr or 0)))
            if n.node_id == o.destination_id:
                value, path = 1.0, (n.node_id,)
            else:
                msg = self.inbox.get((o.node_id, n.node_id, o.destination_id))
                if not msg or now - msg[0] > 4 * HELLO or o.node_id in msg[2]:
                    continue
                value, path = msg[1], msg[2]
            sudden, f, amount = self.ev[o.node_id, n.node_id].inputs()
            rows.append((n.node_id, link, sudden, f, amount, min(1.0, (n.queue_length or 0) / 100), value,
                         float(o.previous_next_hop == n.node_id), path))
        return rows

    def decide(self, observations, keep=False):
        out = {}
        if not observations:
            return out
        now, seen = observations[0].simulation_time_s, set(); self.clock = round(now, 6)
        for o in observations:
            if o.node_id in seen:
                continue
            seen.add(o.node_id)
            for n in o.neighbors:
                self.ev.setdefault((o.node_id, n.node_id), Evidence()).update(now, self.counts.get((o.node_id, n.node_id), (0, 0, 0)))
        best = {}
        for o in observations:
            rows = self._scores(o); info = dict(obs=o, ids=[r[0] for r in rows], feats=[], hop=None, attack=None, logp=0.0, choice=0, x=np.zeros((0, 8), np.float32))
            out[o.node_id, o.destination_id] = info
            if not rows:
                continue
            x = np.array([r[1:8] for r in rows], float)
            z, q, d, act = self.logits(x, [r[0] for r in rows], now)
            info.update(attack=d)
            info["feats"] = [dict(node_id=r[0], suit=float(v), risk=0.0, route_progress=1.0) for r, v in zip(rows, q * x[:, 5])]
            if o.destination_id in info["ids"]:
                info["choice"] = info["ids"].index(o.destination_id); info["forced"] = True
            elif self.rng is not None:
                p = np.exp(z - z.max()); p /= p.sum()
                info["choice"] = int(self.rng.choice(len(p), p=p)); info["p"] = p; info["logp"] = float(np.log(p[info["choice"]] + 1e-12))
            else:
                info["choice"] = int(np.argmax(z))
            c = info["choice"]; u = q * x[:, 5]; info["mode"] = 1
            if self.modes and not info.get("forced"):
                g = act[c] + self.w["lin"] @ np.array([x[c, 4], x[c, 5], alternative(u, c)])
                info["mode"] = int(np.argmax(g))
                if self.rng is not None:
                    p = np.exp(g - g.max()); p /= p.sum(); info["mode"] = int(self.rng.choice(3, p=p)); info["logp"] += float(np.log(p[info["mode"]] + 1e-12))
            info["x"] = np.concatenate([x, np.full((len(x), 1), info["mode"])], 1).astype(np.float32)
            info["order"] = [info["ids"][k] for k in np.argsort(-z, kind="stable")]
            info["hop"] = info["ids"][c]
            best[o.node_id, o.destination_id] = (float(q[c] * x[c, 5]), (o.node_id, *rows[c][8]))
        self._publish(now, observations, best)
        if self.trace is not None:
            self.trace(now, out, self)
        return out

    def _publish(self, now, observations, best):
        """HELLO once per second per node; a changed next hop or a clear value loss triggers one at once (at most every 0.3 s)."""
        near = {}
        for o in observations:
            for n in o.neighbors:
                near.setdefault((n.node_id, o.destination_id), []).append((o.node_id, n.incoming_prr or 0.0))
        send = set()
        for o in observations:
            a = o.node_id; last = self.pub.get(a)
            if a in send:
                continue
            if last is None or now >= last[0] + HELLO - 1e-9:
                send.add(a); continue
            old, new = last[1].get(o.destination_id), best.get((a, o.destination_id))
            if now >= last[0] + .3 - 1e-9 and ((old is None) != (new is None) or old and (old[1][:2] != new[1][:2] or new[0] < .8 * old[0])):
                send.add(a); self.triggered += 1
        self.hellos += len(send)
        mine = {a: {} for a in send}
        for (a, t), v in best.items():
            if a in send:
                mine[a][t] = v
        for a in send:
            # phase spread: the first regular HELLOs of the nodes are not simultaneous
            self.pub[a] = (now - (0 if a in self.pub else self.net.integers(0, 10) / 10), mine[a])
        lying = self.on <= now < self.off
        heard = {}
        for (a, t), ears in near.items():
            if a not in send:
                continue
            if a in self.liars and lying:
                msg = (now, 1.0, (a, t))
            else:
                v = mine[a].get(t)
                msg = (now, v[0] if self.share else 1.0, v[1]) if v and len(v[1]) < MAX_PATH else None
            for i, p in ears:
                if (a, i) not in heard:
                    heard[a, i] = self.net.random() <= p
                if heard[a, i]:
                    if msg:
                        self.inbox[i, a, t] = msg
                    else:
                        self.inbox.pop((i, a, t), None)

    def plans(self, out):
        """Recovery plan per (node, destination): neighbours in the order of the policy's own score."""
        return [dict(node_id=a, destination_id=t, order=i["order"][:6], timer_s=self.timer, budget=self.budget, tries=self.tries if i["mode"] else 0, copies=2 if i["mode"] == 2 else 1)
                for (a, t), i in out.items() if i.get("order")]

    def heard(self, report):
        self.report = report
        self.extra.append((self.clock, report["extra"]))
        self.counts = {(a, b): (h, m, l) for a, b, h, m, l in report["evidence"]}

    def logits(self, x, ids=(), now=0.0):
        link, sudden, f, amount, queue, value, prev = x.T
        if self.estimator == "oracle":  # true drop rates; measuring stick only
            d, act = np.array([self.truth.get(i, 0.0) if self.on <= now < self.off else 0.0 for i in ids]), np.tile([0., 2., -1.], (len(ids), 1))
        else:
            d, act = estimate(self.w, np.stack([sudden, f, amount], 1), self.estimator, self.prior)
        q = np.clip(link * .98, 1e-4, 1) * (1 - d) * np.exp(-np.log1p(np.exp(self.w["jam"])) * queue)
        return np.exp(self.w["kappa"]) * np.log(q * value + 1e-6) + self.w["stick"] * prev, q, d, act

    def suspicion(self, info):
        return info["attack"] >= .5 if info["attack"] is not None else np.zeros(0, bool)

    def latency_ms(self, o):
        t = time.perf_counter_ns(); rows = self._scores(o)
        if rows:
            self.logits(np.array([r[1:8] for r in rows], float), [r[0] for r in rows], o.simulation_time_s)
        return (time.perf_counter_ns() - t) / 1e6
