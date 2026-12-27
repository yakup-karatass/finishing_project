"""Policies compared in the RL/AI scaling experiment (numpy inference only).

fz / po / v1 / fm : existing team policies, unchanged (algorithms.team_fmappo).
fw : Fuzzy-only score on the SAME candidates rl and ai see. rl - fw is the effect
     of learning; fw - fz is the effect of the wider candidate set alone.
rl : Fuzzy-MAPPO with RL active. Mamdani risk/suitability are INPUTS; a 27-rule
     ANFIS actor trained by MAPPO in ns-3 picks among every neighbour that does
     not move away from the destination. No fuzzy pre-ranking, no fixed gate.
fx : Fuzzy-MAPPO v3. Memoryless two-stage trainable fuzzy actor. Stage 1 (16 TSK rules)
     turns trust, confidence, long-term bad evidence and decayed peak distrust into a
     learned risk; stage 2 (27 rules) scores risk x suitability x progress; a learned
     hysteresis term keeps a good current next hop. The long-term memory is a
     classical per-neighbour estimator (no neural memory), see NeighborMemory.
fr : Fuzzy-anchored residual Fuzzy-MAPPO. Score = fuzzy base + learned residual. The base is Fuzzy-only itself
     (same candidate pool, score suit * (1 - risk) / FR_TAU), so with a zero residual fr decides exactly like fz.
     The residual is an fx-style two-stage fuzzy network whose stage 1 also reads an "over-good advertisement"
     input (sinkhole cue); its consequents start at zero and training pays an L2 price for moving away from the base.
ai : "Nobetci", a light recurrent policy. A GRU keeps a memory per neighbour,
     one head estimates the attack probability, one head picks the next hop, and
     explain() turns the estimate into a Turkish sentence.
Every policy sees only the local observation of the deciding node.
"""
from __future__ import annotations

import math
import time
from collections import deque

import numpy as np

from algorithms import team_fmappo as T

F = 14          # features per candidate
H = 16          # GRU memory per neighbour
HIST = 12       # memory ticks replayed in training
TICK_S = 0.5    # memory update period
RULES = np.array([(r // 9, (r // 3) % 3, r % 3) for r in range(27)])
RULE_IN = (5, 6, 7)  # risk, suitability, progress
RISK_FLAG = 0.60
FX = F + 3      # fx adds: long-term bad-evidence share, evidence amount, decayed peak distrust
REP_HALF_S = 20.0   # reputation half-life (trust engine itself forgets after ~2 s)
DIS_HALF_S = 15.0   # peak-distrust half-life
FRESH_S = 1.0       # trust evidence younger than this updates the memory
RULES16 = np.array([(r >> 3 & 1, r >> 2 & 1, r >> 1 & 1, r & 1) for r in range(16)])  # trust, conf, bad, dis: 0=low 1=high
FR = FX + 1         # fr adds: over-good advertisement (how many hops better than the other candidates claim, / 10)
RULES32 = np.array([(r >> 4 & 1, r >> 3 & 1, r >> 2 & 1, r >> 1 & 1, r & 1) for r in range(32)])  # trust, conf, bad, dis, adv
FR_TAU, FR_POOL = 0.05, 25.0  # base temperature; pool bonus above the whole score range (1 / FR_TAU), so the pool always wins


class NeighborMemory:
    """Classical per-(node, neighbour) evidence memory, independent of destination.

    bad: share of discounted bad evidence, b / (g + b + 2), from fresh trust samples with a
         20 s half-life. 0 without evidence, small for honest relays, large for droppers; it
         survives the trust engine's 5 s window and the attacker's silence after an escape.
    amount: (g + b) / (g + b + 2), how much evidence the memory holds.
    dis: largest confidence-weighted distrust seen recently, decaying with a 15 s half-life.
    Neither uses labels; both are local to the deciding node.
    """

    def __init__(self):
        self.s, self.t = {}, {}

    def update(self, now, node, n):
        key = (node, n.node_id)
        g, b, d = self.s.get(key, (0.0, 0.0, 0.0))
        dt = max(0.0, now - self.t.get(key, now)); self.t[key] = now
        g, b = g * 2 ** (-dt / REP_HALF_S), b * 2 ** (-dt / REP_HALF_S)
        d *= 2 ** (-dt / DIS_HALF_S)
        age = n.forwarding_observation_age_s
        if n.trust_score is not None and age is not None and age <= FRESH_S and dt > 0:
            w = (n.trust_confidence or 0.0) * min(dt, 1.0)
            g += w * n.trust_score; b += w * (1 - n.trust_score)
            d = max(d, (n.trust_confidence or 0.0) * (1 - n.trust_score))
        self.s[key] = (g, b, d)

    def features(self, node, nid):
        g, b, d = self.s.get((node, nid), (0.0, 0.0, 0.0))
        return b / (g + b + 2.0), (g + b) / (g + b + 2.0), d


def candidates(o):
    """Return (node ids, feature matrix, team features) of the usable neighbours."""
    ids, rows, feats = [], [], []
    own_q = T.clamp(o.queue_length / (o.queue_capacity_packets or 100))
    own_h = min(1.0, (o.estimated_hops_to_destination or 10) / 10)
    for n in o.neighbors:
        direct = n.node_id == o.destination_id
        if not direct and (n.route_progress is None or n.route_progress < 0):
            continue
        f = T.neighbor_features(o, n, 100)
        age = n.forwarding_observation_age_s
        stab = n.link_stability if n.link_stability is not None else f["prr"]
        hops = 0 if direct else (n.advertised_hops or 0)
        ids.append(n.node_id)
        feats.append(f)
        rows.append((f["prr"], stab, f["queue"],
                     n.trust_score if n.trust_score is not None else .5, n.trust_confidence or 0.0,
                     f["risk"], f["suit"], 1.0 if direct else min(1.0, n.route_progress), min(1.0, hops / 10),
                     float(o.previous_next_hop == n.node_id), 2 ** (-age / 2) if age is not None else 0.0,
                     min(1.0, n.forwarding_observation_count / 150), own_q, own_h))
    return ids, np.array(rows, dtype=np.float32).reshape(-1, F), feats


def fuzzy_hop(o, feats):
    """What Fuzzy-only would choose for the same observation."""
    return max(T.select_candidates(o, list(feats)), key=lambda f: (f["suit"] * (1 - f["risk"]), -f["node_id"]))["node_id"]


def advert_gap(x):
    """Over-good advertisement per candidate: (median of the OTHER candidates' advertised hops - own) / 10, at least 0.
    Uses column 8 (advertised hops / 10). A sinkhole claims a much shorter path than its neighbours can offer."""
    h = x[:, 8]
    if len(h) < 2:
        return np.zeros(len(h), np.float32)
    return np.array([max(0.0, float(np.median(np.delete(h, i))) - h[i]) for i in range(len(h))], np.float32)


def fr_base(x):
    """Fuzzy-only as logits on the same candidates: score / tau plus a bonus for its pool (forward neighbours, else level).
    The destination itself is forced in Policy.decide, as in select_candidates."""
    fwd = x[:, 7] > 0
    return x[:, 6] * (1 - x[:, 5]) / FR_TAU + FR_POOL * (fwd if fwd.any() else np.ones(len(x), bool))


def init_params(kind, seed):
    """Initial weights: prefer hop progress, know nothing about trust or attacks."""
    r = np.random.default_rng(seed)
    if kind == "fr":  # residual starts at exactly zero: fr == Fuzzy-only before training
        risk = np.array([.9 if (t == 0 and c == 1) or bd == 1 or ds == 1 else .1 for t, c, bd, ds, _ in RULES32])
        return dict(c1=np.array([.80, .30, .20, .15, .15]), s1=np.full(5, math.log(.06)), q1=np.log(risk / (1 - risk)),
                    centers=np.tile([.15, .5, .85], (3, 1)), log_sigma=np.full((3, 3), math.log(.2)), theta=np.zeros((27, FR + 1)),
                    stick=np.array(0.0))
    if kind == "fx":
        theta = r.normal(0, .02, (27, FX + 1))
        theta[:, 1 + 7] += 2.0
        # stage 1 expert start: risky if (low trust AND confident) OR much bad evidence OR high distrust
        risk = np.array([.9 if (t == 0 and c == 1) or bd == 1 or ds == 1 else .1 for t, c, bd, ds in RULES16])
        return dict(c1=np.array([.80, .30, .20, .15]), s1=np.full(4, math.log(.06)), q1=np.log(risk / (1 - risk)),
                    centers=np.tile([.15, .5, .85], (3, 1)), log_sigma=np.full((3, 3), math.log(.2)), theta=theta,
                    stick=np.array(1.0))
    if kind == "rl":
        theta = r.normal(0, .02, (27, F + 1))
        theta[:, 1 + 7] += 2.0
        return dict(centers=np.tile([.15, .5, .85], (3, 1)), log_sigma=np.full((3, 3), math.log(.2)), theta=theta)
    g = lambda *s: r.normal(0, 1 / math.sqrt(s[-1]), s)
    w = dict(Wx=g(3, H, F), Wh=g(3, H, H), bh=np.zeros((3, H)), A=g(H + F), a0=np.array(-2.0),
             P1=g(16, H + F), p1=np.zeros(16), P2=r.normal(0, .02, 16), skip=np.zeros(F))
    w["skip"][7] = 2.0
    return w


def anfis_logits(w, x):
    phi = np.concatenate([np.ones((len(x), 1)), x], axis=1)
    mu = np.exp(-(x[:, RULE_IN][:, :, None] - w["centers"]) ** 2 / (2 * np.exp(2 * w["log_sigma"])))
    fire = mu[:, 0, RULES[:, 0]] * mu[:, 1, RULES[:, 1]] * mu[:, 2, RULES[:, 2]]
    fire = fire / (fire.sum(1, keepdims=True) + 1e-9)
    return ((fire @ w["theta"]) * phi).sum(1)


def fx_risk(w, x):
    """Stage 1: 16-rule TSK risk from trust, confidence, bad evidence, distrust (columns 3, 4, F, F+2)."""
    u = x[:, [3, 4, F, F + 2]]
    hi = _sig((u - w["c1"]) / np.exp(w["s1"]))
    mu = np.stack([1 - hi, hi], axis=2)                       # (n, 4, 2)
    fire = np.prod(mu[:, np.arange(4), RULES16], axis=2)      # (n, 16)
    fire = fire / (fire.sum(1, keepdims=True) + 1e-9)
    return fire @ _sig(w["q1"])


def fx_logits(w, x):
    """Stage 2: 27-rule ANFIS on (learned risk, suitability, progress) plus learned hysteresis."""
    risk = fx_risk(w, x)
    a = np.stack([risk, x[:, 6], x[:, 7]], axis=1)
    phi = np.concatenate([np.ones((len(x), 1)), x], axis=1)
    mu = np.exp(-(a[:, :, None] - w["centers"]) ** 2 / (2 * np.exp(2 * w["log_sigma"])))
    fire = mu[:, 0, RULES[:, 0]] * mu[:, 1, RULES[:, 1]] * mu[:, 2, RULES[:, 2]]
    fire = fire / (fire.sum(1, keepdims=True) + 1e-9)
    return ((fire @ w["theta"]) * phi).sum(1) + w["stick"] * x[:, 9]


FUSE_ALPHA, FUSE_TAU, OVERRIDE_MARGIN = 0.5, 0.1, 0.2


def fuse(kind, logits, x):
    """Training-free fusion of the fuzzy score F = suit * (1 - risk) with the unchanged rl actor (one candidate set).

    af: S = a F + (1 - a) M, M = rl probability / its maximum, a = 0.5.
    ca: pi = a pi_F + (1 - a) pi_rl, pi_F = softmax(F / tau); a = C_F / (C_F + C_M), C_F = mean(confidence * freshness),
        C_M = 1 - H(pi_rl) / log |A|.
    ov: fuzzy proposes argmax F; rl overrides only when its probability for its own pick exceeds the fuzzy pick's by 0.2.
    Returns final scores (argmax = decision) and the weight given to fuzzy.
    """
    f = x[:, 6] * (1 - x[:, 5])
    p = np.exp(logits - logits.max()); p /= p.sum()
    if kind == "af":
        return FUSE_ALPHA * f + (1 - FUSE_ALPHA) * p / p.max(), FUSE_ALPHA
    if kind == "ca":
        pf = np.exp((f - f.max()) / FUSE_TAU); pf /= pf.sum()
        cf = float(np.mean(x[:, 4] * x[:, 10]))
        cm = 1 - float(-(p * np.log(p + 1e-12)).sum() / math.log(len(p))) if len(p) > 1 else 1.0
        a = cf / (cf + cm + 1e-6)
        return a * pf + (1 - a) * p, a
    fz, rl = int(np.argmax(f)), int(np.argmax(p))
    out = np.zeros(len(p)); out[rl if p[rl] - p[fz] >= OVERRIDE_MARGIN else fz] = 1.0
    return out, float(rl != fz and p[rl] - p[fz] < OVERRIDE_MARGIN)


def fr_risk(w, x):
    """fr stage 1: 32-rule TSK risk from trust, confidence, bad evidence, distrust, over-good advertisement."""
    u = x[:, [3, 4, F, F + 2, F + 3]]
    hi = _sig((u - w["c1"]) / np.exp(w["s1"]))
    mu = np.stack([1 - hi, hi], axis=2)                       # (n, 5, 2)
    fire = np.prod(mu[:, np.arange(5), RULES32], axis=2)      # (n, 32)
    fire = fire / (fire.sum(1, keepdims=True) + 1e-9)
    return fire @ _sig(w["q1"])


def fr_residual(w, x):
    """fr stage 2: 27-rule ANFIS on (learned risk, suitability, progress) plus hysteresis; zero at the start."""
    a = np.stack([fr_risk(w, x), x[:, 6], x[:, 7]], axis=1)
    phi = np.concatenate([np.ones((len(x), 1)), x], axis=1)
    mu = np.exp(-(a[:, :, None] - w["centers"]) ** 2 / (2 * np.exp(2 * w["log_sigma"])))
    fire = mu[:, 0, RULES[:, 0]] * mu[:, 1, RULES[:, 1]] * mu[:, 2, RULES[:, 2]]
    fire = fire / (fire.sum(1, keepdims=True) + 1e-9)
    return ((fire @ w["theta"]) * phi).sum(1) + w["stick"] * x[:, 9]


def fr_logits(w, x, sizes):
    """Fuzzy base per decision (its own candidate pool) plus the learned residual. sizes: candidates per decision."""
    base = np.concatenate([fr_base(x[a:a + k]) for a, k in zip(np.cumsum([0, *sizes[:-1]]), sizes)]) if len(x) else np.zeros(0)
    return base + fr_residual(w, x)


def _sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def gru(w, x, h):
    z = _sig(x @ w["Wx"][0].T + h @ w["Wh"][0].T + w["bh"][0])
    r = _sig(x @ w["Wx"][1].T + h @ w["Wh"][1].T + w["bh"][1])
    c = np.tanh(x @ w["Wx"][2].T + (r * h) @ w["Wh"][2].T + w["bh"][2])
    return (1 - z) * h + z * c


def ai_heads(w, x, h):
    """Return (next-hop logits, attack logits)."""
    u = np.concatenate([h, x], axis=1)
    attack = u @ w["A"] + w["a0"]
    return np.tanh(u @ w["P1"].T + w["p1"]) @ w["P2"] + x @ w["skip"], attack


def n_params(w):
    return int(sum(np.size(v) for v in w.values()))


class Policy:
    """Decides for all (node, destination) agents of one simulation step."""

    def __init__(self, kind, weights=None, sample_seed=None, blind=False):
        self.kind, self.w, self.blind = kind, weights, blind  # blind: hide the Mamdani scores (ablation)
        self.rng = np.random.default_rng(sample_seed) if sample_seed is not None else None
        self.team = None
        if kind in ("fz", "po", "v1", "fm"):
            cls = dict(fz=T.FuzzyOnlyAlgorithm, po=T.ProgressOnlyAlgorithm, v1=T.MappoV1Algorithm, fm=T.FuzzyMappoAlgorithm)[kind]
            self.team = cls(); self.team.initialize({"simulator_id": "ns3"}); self.team.reset()
        self.mem, self.hist, self.next_tick, self.fallbacks = {}, {}, 0.0, 0
        self.nmem = NeighborMemory() if kind in ("fx", "fr") else None
        if kind == "fr" and weights is None:
            self.w = init_params("fr", 0)  # untrained fr: the fuzzy base alone

    def decide(self, observations, keep=False):
        """Return {agent: info}. info: hop, ids, x, and for learners logp/attack/h0/hist."""
        out = {}
        rows = []
        if self.nmem is not None and observations:
            now = observations[0].simulation_time_s
            for o in {o.node_id: o for o in observations}.values():
                for n in o.neighbors:
                    self.nmem.update(now, o.node_id, n)
        for o in observations:
            ids, x, feats = candidates(o)
            if self.nmem is not None:
                extra = np.array([self.nmem.features(o.node_id, n) for n in ids], dtype=np.float32).reshape(-1, 3)
                x = np.concatenate([x, extra], axis=1)
                if self.kind == "fr":
                    x = np.concatenate([x, advert_gap(x)[:, None]], axis=1)
            if self.blind:
                x[:, 5:7] = .5
            info = dict(obs=o, ids=ids, x=x, feats=feats, hop=None, attack=None, logp=0.0, choice=0)
            out[(o.node_id, o.destination_id)] = info
            if ids:
                rows.append(info)
        if self.team is not None:
            for info in out.values():
                info["hop"] = self.team.decide(info["obs"]).routing.next_hop_id
            self.fallbacks = self.team.fallbacks
            return out
        if not rows:
            return out
        X = np.concatenate([i["x"] for i in rows])
        if self.kind == "fw":
            logits, attack = X[:, 6] * (1 - X[:, 5]), None
        elif self.kind in ("rl", "af", "ca", "ov"):
            logits, attack = anfis_logits(self.w, X), None
        elif self.kind == "fx":
            logits, attack = fx_logits(self.w, X), None
        elif self.kind == "fr":
            logits, attack = fr_logits(self.w, X, [len(i["ids"]) for i in rows]), None
        else:
            keys = [(i["obs"].node_id, i["obs"].destination_id, n) for i in rows for n in i["ids"]]
            zero = np.zeros(H, dtype=np.float32)
            h = np.stack([self.mem.get(k, zero) for k in keys])
            if observations[0].simulation_time_s >= self.next_tick - 1e-9:
                self.next_tick = observations[0].simulation_time_s + TICK_S
                new = gru(self.w, X, h).astype(np.float32)
                for k, x, old, hn in zip(keys, X, h, new):
                    self.mem[k] = hn
                    if keep:
                        self.hist.setdefault(k, deque(maxlen=HIST)).append((x, old))
                h = new
            logits, attack = ai_heads(self.w, X, h)
        at = 0
        for info in rows:
            k = len(info["ids"]); z = logits[at:at + k]; o = info["obs"]
            if attack is not None:
                info["attack"] = _sig(attack[at:at + k])
            at += k
            if self.kind in ("af", "ca", "ov") and np.isfinite(z).all():
                z, info["fuzzy_weight"] = fuse(self.kind, z, info["x"])
            if not np.isfinite(z).all():
                self.fallbacks += 1
                info["hop"] = fuzzy_hop(o, info["feats"])
                continue
            if o.destination_id in info["ids"]:
                info["choice"] = info["ids"].index(o.destination_id); info["forced"] = True
            elif self.rng is not None:
                p = np.exp(z - z.max()); p /= p.sum()
                info["choice"] = int(self.rng.choice(k, p=p)); info["p"] = p; info["logp"] = float(np.log(p[info["choice"]] + 1e-12))
            else:
                info["choice"] = int(np.argmax(z))
            info["hop"] = info["ids"][info["choice"]]
        return out

    def history(self, info):
        """(candidate x HIST x F inputs, tick counts, candidate x H start memory) for truncated BPTT."""
        o = info["obs"]; k = len(info["ids"])
        xs, cnt, h0 = np.zeros((k, HIST, F), np.float32), np.zeros(k, np.int64), np.zeros((k, H), np.float32)
        for i, n in enumerate(info["ids"]):
            d = self.hist.get((o.node_id, o.destination_id, n))
            if d:
                cnt[i] = len(d); h0[i] = d[0][1]
                xs[i, :len(d)] = [e[0] for e in d]
        return xs, cnt, h0

    def suspicion(self, info):
        """Per-candidate attacker flag used for detection scoring."""
        if info["attack"] is not None:
            return info["attack"] >= .5
        if self.kind == "fx" and len(info["x"]):
            return fx_risk(self.w, info["x"]) >= RISK_FLAG
        if self.kind == "fr" and len(info["x"]):
            return fr_risk(self.w, info["x"]) >= RISK_FLAG
        return info["x"][:, 5] >= RISK_FLAG

    def latency_ms(self, o):
        """Wall time of one complete single-agent decision (features included)."""
        t = time.perf_counter_ns()
        if self.team is not None:
            self.team.decide(o)
        else:
            ids, x, _ = candidates(o)
            if ids and self.kind != "fw":
                if self.kind in ("rl", "af", "ca", "ov"):
                    z = anfis_logits(self.w, x)
                    if self.kind != "rl":
                        fuse(self.kind, z, x)
                elif self.kind in ("fx", "fr"):
                    x = np.concatenate([x, np.array([self.nmem.features(o.node_id, n) for n in ids], np.float32).reshape(-1, 3)], 1)
                    if self.kind == "fr":
                        fr_logits(self.w, np.concatenate([x, advert_gap(x)[:, None]], 1), [len(ids)])
                    else:
                        fx_logits(self.w, x)
                else:
                    h = np.zeros((len(ids), H), np.float32)
                    ai_heads(self.w, x, gru(self.w, x, h))
        return (time.perf_counter_ns() - t) / 1e6


def explain(info, hop_before=None):
    """One Turkish sentence about the current decision, built from the model's own outputs."""
    o, hop = info["obs"], info["hop"]
    if hop is None or info["attack"] is None:
        return f"t={o.simulation_time_s:.1f}s dugum {o.node_id}: kullanilabilir komsu yok."
    worst = int(np.argmax(info["attack"])); p, x = info["attack"][worst], info["x"][worst]
    text = f"t={o.simulation_time_s:.1f}s dugum {o.node_id} -> {hop} (hedef {o.destination_id})."
    if p >= .5:
        why = (f"iletim guveni {x[3]:.2f} (kanit {x[4]:.2f})" if x[4] >= .3 else "taze kanit yok, supheyi hafizasi tasiyor")
        text += f" Komsu {info['ids'][worst]} icin saldiri olasiligi %{100 * p:.0f}: {why}."
        text += " Trafik ondan uzaklastirildi." if info["ids"][worst] != hop else " Baska uygun komsu secilmedi."
    if hop_before is not None and hop_before != hop:
        text += f" Onceki sonraki-atlama {hop_before} idi."
    return text
