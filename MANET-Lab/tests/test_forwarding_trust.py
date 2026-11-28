import pytest

from simulators.ns3.forwarding_trust import ForwardingEvidence
from simulators.ns3.observation_builder import NS3ObservationBuilder
from tests.test_ns3_observations import create_snapshot


def evidence(**values):
    return ForwardingEvidence(**{
        "observer_id": 0, "neighbor_id": 1, "overheard": 20, "unobserved": 20,
        "pending": 0, "age_s": 0, **values,
    })


def test_beta_posterior_with_discounted_misses():
    score, confidence = evidence().estimate(0.95, 1)
    assert score == pytest.approx(21 / 27)
    assert confidence == pytest.approx(25 / 33)


@pytest.mark.parametrize("prr,age", [(None, 0), (0.8, 0), (0.95, 3)])
def test_unreliable_hearing_does_not_penalize_neighbor(prr, age):
    assert evidence(overheard=0).estimate(prr, age) == (None, 0)
    assert evidence().estimate(prr, age) == evidence(unobserved=0).estimate(prr, age)


def test_pending_and_expired_samples_do_not_produce_trust():
    assert evidence(overheard=0, unobserved=0, pending=100, age_s=None).estimate(1, 0) == (None, 0)
    assert evidence(overheard=3, unobserved=0, age_s=2).estimate(1, 0)[0] is None


def test_link_direction_and_ground_truth_isolation():
    snapshot = create_snapshot()
    row = evidence().model_dump()
    snapshot["forwarding_evidence"] = [{**row, "observer_id": 1, "neighbor_id": 0}]
    assert NS3ObservationBuilder.build(snapshot, [1])[0].neighbors[0].trust_score is None
    snapshot["forwarding_evidence"].append(row)
    before = NS3ObservationBuilder.build(snapshot, [1])
    neighbor = before[0].neighbors[0]
    assert neighbor.trust_score == pytest.approx(21 / 22)
    assert neighbor.forwarding_observation_count == 40
    snapshot["security"] = {"malicious_node_ids": [1], "dropped_packets": 999}
    assert NS3ObservationBuilder.build(snapshot, [1]) == before
