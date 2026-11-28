"""Team decision policies for MANET-Lab: Fuzzy-only, MAPPO v1 and Fuzzy-MAPPO.

Python port of the team's Node.js decision core (testbed/fuzzy-inference.js,
testbed/fmappo-core.js, testbed/mappo-inference.js). Trained model files from
the Docker prototype are loaded unchanged; the observation mapping below turns
MANET-Lab's local NodeObservation into the 29-value layout the models expect.

Each agent only reads its own local observation (no global positions, no
attack labels). Plug in with:
  --plugin algorithms.team_fmappo:FuzzyMappoAlgorithm
  --plugin algorithms.team_fmappo:FuzzyOnlyAlgorithm
  --plugin algorithms.team_fmappo:MappoV1Algorithm
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from functools import lru_cache
from pathlib import Path

import numpy as np

from core.interfaces.algorithm import BaseAlgorithm
from core.models.action import AlgorithmAction, ResourceAction, RoutingAction, RoutingDecision
from core.models.observation import NodeObservation

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FMAPPO = ROOT / "models" / "fmappo" / "fmappo_anfis_gate" / "model-fuzzy_main.json"
DEFAULT_MAPPO = ROOT / "models" / "mappo-fuzzy_main.json"

OBS, MAX_NEIGHBORS, RESOURCES, FEATURES = 29, 4, 3, 10
ACTIONS = MAX_NEIGHBORS * RESOURCES
RULES = [(r // 9, (r // 3) % 3, r % 3) for r in range(27)]
RULE_INPUTS = (4, 5, 8)  # phi indices: risk, suitability, urgency

# ---------------------------------------------------------------- Mamdani
SETS = {
    "input": {"low": (0, 0, .25, .5), "medium": (.25, .45, .55, .75), "high": (.5, .75, 1, 1)},
    "risk": {"low": (0, 0, .18, .4), "medium": (.25, .42, .58, .75), "high": (.6, .82, 1, 1)},
    "suitability": {"poor": (0, 0, .2, .42), "fair": (.28, .45, .58, .76), "good": (.6, .8, 1, 1)},
}
SECURITY_RULES = [
    ((("trust", "low"), ("confidence", "high")), "high"),
    ((("consistency", "low"), ("confidence", "medium")), "high"),
    ((("trust", "medium"), ("confidence", "high")), "medium"),
    ((("consistency", "medium"), ("confidence", "high")), "medium"),
    ((("link", "low"), ("confidence", "high")), "medium"),
    ((("trust", "high"), ("consistency", "high"), ("link", "high"), ("confidence", "medium")), "low"),
    ((("trust", "high"), ("consistency", "high"), ("link", "high"), ("confidence", "high")), "low"),
    ((("confidence", "low"),), "medium"),
]
NETWORK_RULES = [
    ((("link", "low"),), "poor"),
    ((("queue", "high"),), "poor"),
    ((("progress", "low"),), "poor"),
    ((("link", "high"), ("queue", "low"), ("progress", "high")), "good"),
    ((("link", "high"), ("queue", "medium"), ("progress", "high")), "good"),
    ((("link", "medium"), ("queue", "low"), ("progress", "high")), "fair"),
    ((("link", "medium"), ("progress", "medium")), "fair"),
    ((("link", "high"), ("progress", "medium")), "fair"),
    ((("queue", "medium"), ("progress", "low")), "poor"),
]
_X = np.linspace(0, 1, 1001)


def clamp(x, lo=0.0, hi=1.0):
    if x is None or not math.isfinite(x):
        return lo
    return max(lo, min(hi, x))


def trap(x, abcd):
    a, b, c, d = abcd
    if x < a or x > d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if x < b:
        return 1.0 if b == a else (x - a) / (b - a)
    return 1.0 if d == c else (d - x) / (d - c)


def _trap_vec(abcd):
    return np.array([trap(float(x), abcd) for x in _X])


_OUT_MF = {k: {lab: _trap_vec(v) for lab, v in sets.items()} for k, sets in SETS.items() if k != "input"}


def _infer(inputs: dict, rules, output: str) -> float:
    agg = np.zeros_like(_X)
    for antecedent, consequent in rules:
        strength = min(trap(clamp(inputs[key]), SETS["input"][label]) for key, label in antecedent)
        if strength > 0:
            agg = np.maximum(agg, np.minimum(strength, _OUT_MF[output][consequent]))
    area = agg.sum()
    return float((agg * _X).sum() / area) if area else 0.5


@lru_cache(maxsize=200_000)
def _security_q(trust, consistency, confidence, link):
    return _infer(dict(trust=trust, consistency=consistency, confidence=confidence, link=link), SECURITY_RULES, "risk")


@lru_cache(maxsize=200_000)
def _network_q(link, queue, progress):
    return _infer(dict(link=link, queue=queue, progress=progress), NETWORK_RULES, "suitability")


def q(x):
    return round(clamp(x) * 50) / 50  # 0.02 grid keeps the cache small


def security_risk(trust, consistency, confidence, link):
    return _security_q(q(trust), q(consistency), q(confidence), q(link))


def network_suitability(link, queue, progress):
    return _network_q(q(link), q(queue), q(progress))


# ------------------------------------------------------- observation mapping
def neighbor_features(obs: NodeObservation, n, queue_scale: float):
    """Map one MANET-Lab neighbor to the Docker candidate features."""
    inc, out = n.incoming_prr, n.outgoing_prr
    if inc is not None and out is not None:
        prr = math.sqrt(inc * out)
    elif n.etx:
        prr = 1.0 / n.etx
    else:
        prr = inc if inc is not None else 0.0
    rtt_ms = n.rtt_ms if n.rtt_ms is not None else (n.ett_ms if n.ett_ms is not None else 1000.0)
    queue = clamp((n.queue_length or 0) / queue_scale)
    if n.node_id == obs.destination_id:
        progress = 1.0
    elif n.route_progress is not None:
        progress = clamp(0.5 + 0.5 * n.route_progress)
    else:
        progress = 0.5
    trust = n.trust_score if n.trust_score is not None else 0.5
    confidence = n.trust_confidence or 0.0
    consistency = 1 - abs(inc - out) if inc is not None and out is not None else 0.5
    latency_quality = 1 - min(1.0, rtt_ms / 1000)
    sec_link = 0.7 * prr + 0.3 * latency_quality
    risk = security_risk(trust, consistency, confidence, sec_link)
    stability = n.link_stability if n.link_stability is not None else prr
    suit = network_suitability(0.5 * prr + 0.5 * stability, queue, progress)
    return dict(node_id=n.node_id, prr=clamp(prr), rtt=clamp(rtt_ms / 1000), queue=queue,
                risk=risk, suit=suit, progress=progress, route_progress=n.route_progress)


def select_candidates(obs: NodeObservation, feats: list[dict]) -> list[dict]:
    """Candidate filter: destination first, then neighbors that make hop
    progress toward the destination (avoids two-node ping-pong loops)."""
    direct = [f for f in feats if f["node_id"] == obs.destination_id]
    if direct:
        return direct
    forward = [f for f in feats if f["route_progress"] is not None and f["route_progress"] > 0]
    level = [f for f in feats if f["route_progress"] is not None and f["route_progress"] == 0]
    pool = forward or level or feats
    pool.sort(key=lambda f: (-(f["suit"] * (1 - f["risk"])), f["node_id"]))
    return pool[:MAX_NEIGHBORS]


def build_vector(obs: NodeObservation, cands: list[dict], urgency: float):
    v = np.zeros(OBS)
    cap = obs.queue_capacity_packets or 100
    v[0] = clamp(obs.queue_length / cap)
    v[1] = urgency
    hops = obs.estimated_hops_to_destination
    v[2] = clamp(1 - (hops - 1) / 4) if hops else 0.5
    v[3] = clamp(obs.node_id / 5)
    v[4] = len(cands) / MAX_NEIGHBORS
    for i, c in enumerate(cands):
        o = 5 + 6 * i
        v[o:o + 6] = (c["prr"], c["rtt"], c["queue"], c["risk"], c["suit"], c["progress"])
    return v


# ------------------------------------------------------------- base policy
class _TeamPolicy(BaseAlgorithm):
    algorithm_id = "team_base"
    name = "Team base"

    def __init__(self):
        self.simulator_id = "ns3"
        self.urgency = 0.5
        self.tx_levels = None
        self.stats_path = None
        self.decisions = 0
        self.decision_ns = []
        self.fallbacks = 0
        self.drops = 0

    def initialize(self, config):
        config = config or {}
        self.simulator_id = config.get("simulator_id", "ns3")
        self.urgency = float(config.get("urgency", 0.5))
        self.tx_levels = config.get("tx_power_levels_dbm")
        self.stats_path = config.get("stats_path")
        self.queue_scale = float(config.get("neighbor_queue_scale", 100))
        self.load_model(config)

    def load_model(self, config):
        pass

    def reset(self):
        self.decisions, self.decision_ns, self.fallbacks, self.drops = 0, [], 0, 0

    def _drop(self, obs):
        self.drops += 1
        decision = RoutingDecision.DROP if self.simulator_id == "ns3" else RoutingDecision.HOLD
        return AlgorithmAction(routing=RoutingAction(node_id=obs.node_id, destination_id=obs.destination_id, decision=decision))

    def _forward(self, obs, hop, level=None):
        res = None
        if self.tx_levels and level is not None:
            res = ResourceAction(node_id=obs.node_id, tx_power_dbm=float(self.tx_levels[level]))
        return AlgorithmAction(routing=RoutingAction(node_id=obs.node_id, destination_id=obs.destination_id,
                                                     decision=RoutingDecision.FORWARD, next_hop_id=hop), resources=res)

    def fuzzy_choice(self, cands):
        best = max(cands, key=lambda f: (f["suit"] * (1 - f["risk"]), -f["node_id"]))
        return best["node_id"], 1

    def policy_choice(self, obs, cands):
        return self.fuzzy_choice(cands)

    def decide(self, observation: NodeObservation) -> AlgorithmAction:
        t0 = time.perf_counter_ns()
        try:
            if not observation.neighbors:
                return self._drop(observation)
            feats = [neighbor_features(observation, n, self.queue_scale) for n in observation.neighbors]
            cands = select_candidates(observation, feats)
            try:
                hop, level = self.policy_choice(observation, cands)
            except Exception:  # model failure -> Fuzzy-only fallback (SC-08)
                self.fallbacks += 1
                hop, level = self.fuzzy_choice(cands)
            return self._forward(observation, hop, level)
        finally:
            self.decisions += 1
            self.decision_ns.append(time.perf_counter_ns() - t0)

    def close(self):
        if self.stats_path and self.decision_ns:
            arr = np.array(self.decision_ns) / 1e6
            stats = dict(algorithm=self.algorithm_id, decisions=self.decisions, drops=self.drops, fallbacks=self.fallbacks,
                         mean_ms=float(arr.mean()), p95_ms=float(np.percentile(arr, 95)), max_ms=float(arr.max()),
                         model_sha256=getattr(self, "model_sha256", None))
            path = Path(self.stats_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(stats) + "\n")


def _softmax(z):
    z = z - np.max(z[np.isfinite(z)])
    e = np.where(np.isfinite(z), np.exp(z), 0.0)
    return e / e.sum()


class FuzzyOnlyAlgorithm(_TeamPolicy):
    algorithm_id = "team_fuzzy_only"
    name = "Fuzzy-only (Mamdani)"


class MappoV1Algorithm(_TeamPolicy):
    """First method: Mamdani features -> linear MAPPO actor."""
    algorithm_id = "team_mappo_v1"
    name = "MAPPO v1 (Fuzzy -> linear MAPPO)"

    def load_model(self, config):
        p = Path(config.get("model_path", DEFAULT_MAPPO))
        raw = p.read_bytes()
        self.model_sha256 = hashlib.sha256(raw).hexdigest()
        m = json.loads(raw)
        if m["obsDim"] != OBS or m["maxNeighbors"] != MAX_NEIGHBORS:
            raise ValueError("Incompatible MAPPO model")
        self.W = np.array(m["actor"], dtype=float).reshape(ACTIONS, OBS)
        self.b = np.array(m["actorBias"], dtype=float)

    def policy_choice(self, obs, cands):
        v = build_vector(obs, cands, self.urgency)
        z = self.W @ v + self.b
        z[len(cands) * RESOURCES:] = -np.inf
        a = int(np.argmax(z))
        if not math.isfinite(z[a]):
            raise ValueError("Invalid logits")
        return cands[a // RESOURCES]["node_id"], a % RESOURCES


class FuzzyMappoAlgorithm(_TeamPolicy):
    """Selected method: ANFIS fuzzy actor + fuzzy risk gate inside MAPPO."""
    algorithm_id = "team_fmappo"
    name = "Fuzzy-MAPPO (ANFIS + fuzzy gate)"

    def load_model(self, config):
        p = Path(config.get("model_path", DEFAULT_FMAPPO))
        raw = p.read_bytes()
        self.model_sha256 = hashlib.sha256(raw).hexdigest()
        m = json.loads(raw)
        if not m["algorithm"].startswith("FMAPPO") or m["obsDim"] != OBS:
            raise ValueError("Incompatible Fuzzy-MAPPO model")
        prm = m["params"]
        self.centers = np.array(prm["centers"], dtype=float)
        self.sigmas = np.array(prm["sigmas"], dtype=float)
        self.theta = np.array(prm["theta"], dtype=float)  # 27 x 3 x 10
        self.beta = float(config.get("gate_beta", prm.get("gateBeta", 4)))

    def slot_logits(self, v, slot):
        o = 5 + 6 * slot
        phi = np.array([1, *v[o:o + 6], v[0], v[1], v[2]])
        mu = np.exp(-((phi[list(RULE_INPUTS)][:, None] - self.centers) ** 2) / (2 * self.sigmas ** 2))
        firing = np.array([mu[0, a] * mu[1, b] * mu[2, c] for a, b, c in RULES])
        wbar = firing / (firing.sum() or 1e-12)
        anfis = np.einsum("r,rsk,k->s", wbar, self.theta, phi)  # sum_r w_r * (theta_r,s . phi)
        gate = -self.beta * trap(clamp(v[o + 3]), SETS["risk"]["high"]) if self.beta else 0.0
        return anfis + gate

    def policy_choice(self, obs, cands):
        v = build_vector(obs, cands, self.urgency)
        z = np.full(ACTIONS, -np.inf)
        for s in range(len(cands)):
            z[s * RESOURCES:(s + 1) * RESOURCES] = self.slot_logits(v, s)
        if not np.isfinite(z).any():
            raise ValueError("Invalid logits")
        a = int(np.argmax(z))
        return cands[a // RESOURCES]["node_id"], a % RESOURCES

    def probabilities(self, obs, cands):  # noqa: D401 - helper for diagnostics
        v = build_vector(obs, cands, self.urgency)
        z = np.full(ACTIONS, -np.inf)
        for s in range(len(cands)):
            z[s * RESOURCES:(s + 1) * RESOURCES] = self.slot_logits(v, s)
        return _softmax(z)


class FuzzyMappoNs3Algorithm(FuzzyMappoAlgorithm):
    """Fuzzy-MAPPO fine-tuned with PPO inside ns-3 (P08 checkpoint)."""
    algorithm_id = "team_fmappo_ns3"
    name = "Fuzzy-MAPPO (ns-3 fine-tuned)"

    def load_model(self, config):
        default = ROOT / "models" / "fmappo_ns3" / "model-fuzzy_main-ns3.json"
        super().load_model({**config, "model_path": config.get("model_path", default)})


class ProgressOnlyAlgorithm(_TeamPolicy):
    """Ablation: same candidate filter as the team policies but ignores trust and
    fuzzy scores (most hop progress, lowest node ID). Shows what trust adds."""
    algorithm_id = "team_progress_only"
    name = "Progress-only (no trust, ablation)"

    def fuzzy_choice(self, cands):
        return min(cands, key=lambda f: (-f["progress"], f["node_id"]))["node_id"], 1

    def policy_choice(self, obs, cands):
        return self.fuzzy_choice(cands)
