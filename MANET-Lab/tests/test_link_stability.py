import copy

import pytest

from simulators.ns3.link_stability import estimate_link_stability
from simulators.ns3.observation_builder import NS3ObservationBuilder
from tests.test_ns3_observations import create_snapshot


HELLO = dict(incoming_prr=0.95, age_s=0.5, first_seen_s=2, received_hello=8)
SIGNAL = dict(ewma_sinr_db=22, sinr_db=21, age_s=0.2, samples=20)


def test_persistent_link_scores_above_new_or_degrading_link():
    mature = estimate_link_stability(HELLO, SIGNAL, 10)
    new = estimate_link_stability({**HELLO, "first_seen_s": 8}, SIGNAL, 10)
    fading = estimate_link_stability(HELLO, {**SIGNAL, "sinr_db": 3}, 10)
    lossy = estimate_link_stability({**HELLO, "incoming_prr": 0.2}, SIGNAL, 10)
    assert mature.score > new.score
    assert mature.score > fading.score > lossy.score
    assert 0 <= mature.confidence <= 1
    assert mature.measurement_age_s == 0.5


@pytest.mark.parametrize("changes", [
    {"received_hello": 2}, {"incoming_prr": None}, {"age_s": 3.5},
    {"age_s": -1}, {"active": False}, {"first_seen_s": 9.75},
    {"incoming_prr": float("nan")},
])
def test_missing_stale_or_inconsistent_hello_is_unknown(changes):
    assert estimate_link_stability({**HELLO, **changes}, SIGNAL, 10) is None


def test_zero_quality_distinct_from_unknown():
    reading = estimate_link_stability(
        {**HELLO, "incoming_prr": 0, "first_seen_s": 9.5}, {}, 10
    )
    assert reading.score == 0
    assert reading.confidence > 0


def test_optional_phy_and_measurement_age():
    recent = estimate_link_stability(HELLO, {**SIGNAL, "age_s": 0.9}, 10)
    hello_only = estimate_link_stability(HELLO, {}, 10)
    assert recent.measurement_age_s == 0.9
    assert recent.confidence > hello_only.confidence
    assert estimate_link_stability(HELLO, {**SIGNAL, "age_s": 4}, 10) == hello_only


def test_rediscovery_rejects_signal_from_previous_episode():
    hello = {**HELLO, "first_seen_s": 9.0}
    missing = estimate_link_stability(hello, {}, 10)
    assert estimate_link_stability(hello, {**SIGNAL, "age_s": 1.1}, 10) == missing


def test_observation_uses_only_local_direction_and_no_global_truth():
    snapshot = create_snapshot()
    entry = snapshot["neighbor_tables"][0]["neighbors"][0]
    entry.update(HELLO)
    snapshot["link_quality"][0].update(SIGNAL)
    normal = NS3ObservationBuilder.build(snapshot, [1])
    neighbor = normal[0].neighbors[0]
    assert neighbor.link_stability is not None
    assert neighbor.link_stability_age_s == 0.5
    changed = copy.deepcopy(snapshot)
    changed["nodes"][1].update(x=1000, y=1000, role="malicious")
    changed["security"] = {"dropped_packets": 400}
    assert NS3ObservationBuilder.build(changed, [1]) == normal
    changed["link_quality"][0].update(source=0, target=1)
    reverse_only = NS3ObservationBuilder.build(changed, [1])[0].neighbors[0]
    assert reverse_only.link_stability_confidence < neighbor.link_stability_confidence
