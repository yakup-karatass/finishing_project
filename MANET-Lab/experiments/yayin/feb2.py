"""Second version of the fuzzy evidence routing policy: also uses link stability and hop progress.

Both inputs were already available to the earlier policies (experiments/rl_ai/policies.py), so using them keeps the comparison fair.
Name in tavan.py: feb2/p2/s1/a/f  (any subset)
  pX  weight X of hop progress in the next-hop score      sX  exponent X of link stability in the one-hop value
  a   link value after MAC retransmissions                f   only neighbours that do not move away from the destination
"""
import numpy as np

from experiments.rl_ai import policies as P
from experiments.yayin.bellman import Bellman


class Bellman2(Bellman):
    progress, stability, arq, forward = 0.0, 0.0, False, False

    def options(self, flags):
        for f in flags:
            if f[0] == "p":
                self.progress = float(f[1:])
            elif f[0] == "s":
                self.stability = float(f[1:])
            elif f == "a":
                self.arq = True
            elif f == "f":
                self.forward = True
            else:
                raise ValueError(f)
        return self

    def _scores(self, o):
        rows = super()._scores(o); near = {n.node_id: n for n in o.neighbors}; side = {}
        for r in rows:
            n = near[r[0]]; direct = r[0] == o.destination_id
            stab = n.link_stability if n.link_stability is not None else r[1]
            side[r[0]] = stab, 1.0 if direct else max(-1.0, min(1.0, n.route_progress or 0.0))
        if self.forward:
            ahead = [r for r in rows if side[r[0]][1] >= 0]
            rows = ahead or rows
        self.side = side
        return rows

    def logits(self, x, ids=(), now=0.0):
        x = x.copy(); s = np.array([self.side[i] for i in ids])
        if self.arq:
            x[:, 0] = 1 - (1 - x[:, 0] ** 2) ** 4
        x[:, 0] *= np.maximum(s[:, 0], .05) ** self.stability
        z, q, d, act = super().logits(x, ids, now)
        return z + self.progress * s[:, 1], q, d, act
