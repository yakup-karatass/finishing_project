"""The numpy policy used in ns-3 must equal the torch model that is trained."""
import numpy as np
import pytest

from core.models.observation import NeighborObservation, NodeObservation
from experiments.rl_ai import policies as P

torch = pytest.importorskip("torch")
from experiments.rl_ai.train import forward  # noqa: E402


def obs(t=0.0, trust=.9, dest=9, ids=(2, 3, 4)):
    nb = [NeighborObservation(node_id=i, incoming_prr=.95, outgoing_prr=.9, trust_score=trust if i == 2 else .9, trust_confidence=.8,
                              link_stability=.9, route_progress=1 if i != 4 else 0, advertised_hops=2, queue_length=1,
                              forwarding_observation_age_s=.1, forwarding_observation_count=20) for i in ids]
    return NodeObservation(simulation_time_s=t, node_id=1, destination_id=dest, queue_capacity_packets=100, estimated_hops_to_destination=3, neighbors=nb)


@pytest.mark.parametrize("kind", ["rl", "ai", "fx"])
def test_numpy_matches_torch_over_time(kind):
    w = P.init_params(kind, 3)
    w = {k: v + np.random.default_rng(1).normal(0, .1, np.shape(v)) for k, v in w.items()}
    p = P.Policy(kind, w, sample_seed=1)
    for i in range(60):
        info = p.decide([obs(i * .1, trust=.9 - .01 * i)], keep=True)[(1, 9)]
    b = dict(x=torch.tensor(info["x"])[None], mask=torch.ones(1, 3, dtype=bool))
    if kind == "ai":
        hist, cnt, h0 = p.history(info)
        b.update(hist=torch.tensor(hist)[None], cnt=torch.tensor(cnt)[None], h0=torch.tensor(h0)[None])
    lp, attack = forward({k: torch.tensor(v, dtype=torch.float32) for k, v in w.items()}, b, kind, torch)
    assert float(lp[0, info["choice"]]) == pytest.approx(info["logp"], abs=1e-4)
    if kind == "ai":
        assert np.allclose(torch.sigmoid(attack[0]).numpy(), info["attack"], atol=1e-4)


@pytest.mark.parametrize("kind", ["rl", "ai", "fx"])
def test_backward_neighbours_are_masked_and_destination_is_forced(kind):
    p = P.Policy(kind, P.init_params(kind, 0))
    o = obs(); o.neighbors[0].route_progress = -1
    assert 2 not in p.decide([o])[(1, 9)]["ids"]
    assert p.decide([obs(dest=3)])[(1, 3)]["hop"] == 3


def test_broken_weights_fall_back_to_fuzzy():
    w = P.init_params("ai", 0); w["skip"][:] = np.nan
    p = P.Policy("ai", w); info = p.decide([obs()])[(1, 9)]
    assert p.fallbacks == 1 and info["hop"] == P.fuzzy_hop(info["obs"], info["feats"])


def test_wide_fuzzy_uses_fuzzy_score_on_the_learner_candidates():
    p = P.Policy("fw"); info = p.decide([obs(trust=.05)])[(1, 9)]
    assert info["ids"] == [2, 3, 4] and info["hop"] == 3


def test_fx_memory_keeps_distrust_after_evidence_expires():
    """A neighbour that showed low trust stays suspicious after the trust engine forgets it."""
    p = P.Policy("fx", P.init_params("fx", 0))
    for i in range(20):  # 2 s of bad, fresh evidence about neighbour 2
        info = p.decide([obs(i * .1, trust=.05)])[(1, 9)]
    o = obs(3.0); o.neighbors[0].trust_score = None; o.neighbors[0].forwarding_observation_age_s = None
    info = p.decide([o])[(1, 9)]
    bad, amount, dis = info["x"][0, P.F:]
    assert bad > .3 and dis > .5  # the untrained actor may still pick it: learning is measured against fx0
    assert (info["x"][1:, P.F] < .1).all()
    assert P.fx_risk(p.w, info["x"])[0] > P.RISK_FLAG > P.fx_risk(p.w, info["x"])[1]
