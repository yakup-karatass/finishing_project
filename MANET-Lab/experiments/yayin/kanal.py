"""Fuzzy "channel or attacker?" layer for the recovering policies (policy option +kb).

The fixed defence rule (manet-recovery.h Suspect: at least 3 missed forwardings and more missed than made) cannot tell a
dropping neighbour from a bad channel: under jamming or flooding every neighbour misses overheard forwardings, honest
ones get suspected and recovery turns into a storm. This layer looks at the same local evidence the node already has,
but compares a neighbour with the node's OTHER neighbours:

  miss      share of the neighbour's handovers that were never overheard (decayed, Laplace prior)
  contrast  how much worse this neighbour is than the median of the node's other neighbours
  amount    how much evidence there is
  channel   the node's own view of the medium: widespread misses, its queue, poor link delivery to its neighbours

Two zero-order TSK rule bases (product t-norm, weighted mean) turn these into
  attack risk  ->  distrusted neighbours (advertisement filter, last place in the recovery order, routing gate);
                   the fixed count rule still runs, except for neighbours cleared while several neighbours show congestion
  congestion   ->  fewer recovery tries and a lower per-node extra-send rate when the medium is the problem

Only local information is used (own handovers, own overhearing, own queue, own link estimates); no attacker labels.
All numbers live in PARAMS so a learning step can tune them later.
"""
from __future__ import annotations

import math

import numpy as np

PARAMS = dict(
    half_life_s=4.0,      # evidence decay
    miss_c=.35, miss_s=.08,      # "miss high" sigmoid centre and width
    con_c=.25, con_s=.07,        # "contrast high"
    amt_c=.45, amt_s=.08,        # "amount many"
    wide_c=.30, wide_s=.08,      # "widespread misses high"
    queue_c=.50, queue_s=.10,    # "own queue high"
    link_c=.45, link_s=.08,      # "poor link delivery high" (1 - mean outgoing PRR)
    # attack rules: (miss, contrast, amount, congestion) high/low -> consequent
    att=((1, 1, 1, None, .95), (1, 1, 0, None, .55), (1, 0, None, 1, .10), (1, 0, None, 0, .60), (0, None, None, None, .03)),
    # congestion rules: (widespread, queue, link) high/low -> consequent
    cong=((1, None, None, .85), (None, 1, None, .80), (None, None, 1, .75), (0, 0, 0, .05)),
    distrust_at=.5, trust_below=.3, trust_cong=.6, tries=(3, 2, 1), rate_hi=20.0, rate_lo=5.0,
)


def _hi(x, c, s):
    return 1.0 / (1.0 + math.exp(-(x - c) / s))


def _tsk(mu_hi, rules):
    """mu_hi: membership in 'high' per input; rule entries 1 = high, 0 = low, None = any."""
    num = den = 0.0
    for r in rules:
        w = 1.0
        for m, want in zip(mu_hi, r[:-1]):
            if want is not None:
                w *= m if want else 1.0 - m
        num += w * r[-1]; den += w
    return num / den if den else 0.0


class KanalBulanik:
    def __init__(self, params=None):
        self.p = dict(PARAMS, **(params or {}))
        self.last, self.good, self.bad, self.t = {}, {}, {}, {}
        self.risk, self.cong, self.known = {}, {}, {}
        self.flags = 0

    def update(self, report, now):
        """Fold the cumulative evidence rows [observer, neighbour, heard, missed, missed-but-heard-late] into decayed counts."""
        for a, n, h, m, late in (report or {}).get("evidence", []):
            key = (a, n)
            h0, m0, l0 = self.last.get(key, (0, 0, 0))
            self.last[key] = (h, m, late)
            dt = max(0.0, now - self.t.get(key, now)); self.t[key] = now
            f = 2 ** (-dt / self.p["half_life_s"])
            dl = late - l0
            self.good[key] = self.good.get(key, 0.0) * f + (h - h0) + dl     # late forwarding: honest, only slow
            self.bad[key] = self.bad.get(key, 0.0) * f + max(0, (m - m0) - dl)

    def judge(self, node, obs):
        """Attack risk per neighbour with evidence, and the node's congestion."""
        p = self.p
        nbs = [n for (a, n) in self.good if a == node]
        miss = {n: self.bad[(node, n)] / (self.good[(node, n)] + self.bad[(node, n)] + 1.0) for n in nbs}
        amt = {n: (self.good[(node, n)] + self.bad[(node, n)]) / (self.good[(node, n)] + self.bad[(node, n)] + 3.0) for n in nbs}
        known = [n for n in nbs if amt[n] > .2]
        # misses on ONE neighbour say nothing about the medium (a sinkhole draws all traffic to itself): need two or more
        wide = float(np.median([miss[n] for n in known])) if len(known) >= 2 else 0.0
        queue = min(1.0, (obs.queue_length or 0) / (obs.queue_capacity_packets or 100)) if obs is not None else 0.0
        prr = [x.outgoing_prr for x in (obs.neighbors if obs is not None else []) if x.outgoing_prr is not None]
        link = 1.0 - float(np.mean(prr)) if prr else 0.0
        cong = _tsk((_hi(wide, p["wide_c"], p["wide_s"]), _hi(queue, p["queue_c"], p["queue_s"]), _hi(link, p["link_c"], p["link_s"])), p["cong"])
        risk = {}
        for n in nbs:
            others = [miss[k] for k in known if k != n]
            con = max(0.0, miss[n] - float(np.median(others))) if others else .5 * miss[n]
            risk[n] = _tsk((_hi(miss[n], p["miss_c"], p["miss_s"]), _hi(con, p["con_c"], p["con_s"]),
                            _hi(amt[n], p["amt_c"], p["amt_s"]), cong), p["att"])
        self.risk[node], self.cong[node], self.known[node] = risk, cong, len(known)
        return risk, cong

    def distrusted(self, node):
        return {n for n, r in self.risk.get(node, {}).items() if r >= self.p["distrust_at"]}

    def trusted(self, node):
        """Neighbours cleared of the fixed count rule: low risk while several neighbours show a congested medium."""
        if self.cong.get(node, 0.0) < self.p["trust_cong"] or self.known.get(node, 0) < 2:
            return set()
        return {n for n, r in self.risk.get(node, {}).items() if r < self.p["trust_below"]}

    def gate(self, out, report):
        """In decide: refresh the judgement, and move a node off a distrusted next hop when its own order has another."""
        now = next((i["obs"].simulation_time_s for i in out.values() if i.get("obs") is not None), 0.0)
        self.update(report, now)
        for (a, _), info in out.items():
            self.judge(a, info.get("obs"))
            bad = self.distrusted(a)
            if info.get("hop") in bad and info.get("order"):
                alt = [n for n in info["order"] if n not in bad]
                if alt:
                    info["hop"] = alt[0]; self.flags += 1
            if info.get("order"):
                info["order"] = [n for n in info["order"] if n not in bad] + [n for n in info["order"] if n in bad]

    def plan(self, row):
        """Per-plan fields for manet-recovery.h: distrust list, recovery tries and per-node extra-send rate."""
        a, p = row["node_id"], self.p
        c = self.cong.get(a, 0.0)
        row["distrust"] = sorted(self.distrusted(a))
        row["trust"] = sorted(self.trusted(a))
        row["tries"] = min(row["tries"], p["tries"][0] if c < .4 else p["tries"][1] if c < .7 else p["tries"][2])
        row["node_rate"] = p["rate_hi"] * (1 - c) + p["rate_lo"] * c
        return row
