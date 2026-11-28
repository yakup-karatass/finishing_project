import json
from pathlib import Path

import numpy as np
import pytest

from algorithms.team_fmappo import (
    FuzzyMappoAlgorithm, FuzzyOnlyAlgorithm, MappoV1Algorithm, NETWORK_RULES, SECURITY_RULES, _infer,
)
from core.models.action import RoutingDecision
from core.models.observation import NeighborObservation, NodeObservation
from core.models.routing_space import RoutingActionSpace

CASES = Path(__file__).resolve().parent / "data" / "fmappo_parity_cases.json"


def obs(neighbors, node=1, dest=4):
    return NodeObservation(simulation_time_s=5, node_id=node, destination_id=dest, queue_length=3,
                           queue_capacity_packets=100, estimated_hops_to_destination=2, neighbors=neighbors)


def nb(i, trust=0.95, conf=0.9, progress=1, prr=0.95):
    return NeighborObservation(node_id=i, incoming_prr=prr, outgoing_prr=prr, etx=1 / (prr * prr), ett_ms=5,
                               trust_score=trust, trust_confidence=conf, link_stability=0.9,
                               route_progress=progress, queue_length=2)


@pytest.mark.skipif(not CASES.exists(), reason="parity cases generated from the Node.js core")
def test_python_port_matches_javascript_core():
    alg = FuzzyMappoAlgorithm(); alg.initialize({"simulator_id": "ns3"})
    for case in json.loads(CASES.read_text()):
        v = np.array(case["o"])
        for slot in range(case["c"]):
            assert np.allclose(alg.slot_logits(v, slot), case["l"][slot * 3:slot * 3 + 3], atol=1e-9)
        sec = dict(zip(("trust", "consistency", "confidence", "link"), case["sec"]))
        net = dict(zip(("link", "queue", "progress"), case["net"]))
        assert abs(_infer(sec, SECURITY_RULES, "risk") - case["secv"]) < 1e-9
        assert abs(_infer(net, NETWORK_RULES, "suitability") - case["netv"]) < 1e-9


@pytest.mark.parametrize("cls", [FuzzyOnlyAlgorithm, MappoV1Algorithm, FuzzyMappoAlgorithm])
def test_actions_are_valid_and_masked(cls):
    alg = cls(); alg.initialize({"simulator_id": "ns3"}); alg.reset()
    o = obs([nb(2), nb(3, progress=0), nb(5, progress=-1)])
    action = alg.decide(o)
    space = RoutingActionSpace.from_observation(o, "ns3", 4)
    assert action.routing.decision == RoutingDecision.FORWARD
    assert action.routing.next_hop_id in space.next_hops
    assert action.routing.next_hop_id == 2  # only neighbor with hop progress


def test_no_neighbor_drops_and_destination_is_direct():
    alg = FuzzyMappoAlgorithm(); alg.initialize({"simulator_id": "ns3"})
    assert alg.decide(obs([])).routing.decision == RoutingDecision.DROP
    assert alg.decide(obs([nb(4, progress=None), nb(2)])).routing.next_hop_id == 4


def test_fuzzy_gate_avoids_low_trust_relay():
    alg = FuzzyMappoAlgorithm(); alg.initialize({"simulator_id": "ns3"})
    o = obs([nb(2, trust=0.04, conf=0.95), nb(3, trust=0.99, conf=0.95, prr=0.85)])
    assert alg.decide(o).routing.next_hop_id == 3


def test_tx_power_resource_action_and_fallback():
    alg = FuzzyMappoAlgorithm()
    alg.initialize({"simulator_id": "ns3", "tx_power_levels_dbm": [12, 16, 20]})
    act = alg.decide(obs([nb(2)]))
    assert act.resources is not None and act.resources.tx_power_dbm in (12, 16, 20)
    alg.theta[:] = np.nan  # corrupted model -> Fuzzy-only fallback
    act = alg.decide(obs([nb(2), nb(3)]))
    assert act.routing.decision == RoutingDecision.FORWARD and alg.fallbacks == 1
