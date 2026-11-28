import pytest

from core.models.action import RoutingDecision
from core.models.observation import NeighborObservation, NodeObservation
from core.models.observation_encoding import LOCAL_FEATURES, NEIGHBOR_FEATURES, encode_observation
from core.models.routing_space import RoutingActionSpace
from core.services.experiment_controller import ExperimentController


@pytest.mark.parametrize(("simulator", "fallback"), [
    ("ns3", RoutingDecision.DROP),
    ("mock", RoutingDecision.HOLD),
])
def test_masked_actions_match_controller_contract(simulator, fallback):
    observation = NodeObservation(
        simulation_time_s=1, node_id=0, destination_id=5,
        neighbors=[NeighborObservation(node_id=3), NeighborObservation(node_id=1)],
    )
    space = RoutingActionSpace.from_observation(observation, simulator, max_neighbors=4)
    assert space.next_hops == (1, 3, None, None)
    assert space.mask == (True, True, False, False, True)
    assert space.action(1).routing.next_hop_id == 3
    assert space.action(4).routing.decision == fallback
    for index in (0, 1, 4):
        ExperimentController.validate_actions([observation], [space.action(index)])
    for index in (-1, 2, 3, 5):
        with pytest.raises(ValueError):
            space.action(index)
    with pytest.raises(ValueError, match="capacity"):
        RoutingActionSpace.from_observation(observation, simulator, max_neighbors=1)


def test_no_neighbor_still_exposes_no_route_action():
    observation = NodeObservation(simulation_time_s=1, node_id=0, destination_id=5)
    space = RoutingActionSpace.from_observation(observation, "ns3")
    assert space.mask == (True,)
    assert space.action(0).routing.decision == RoutingDecision.DROP


def test_encoding_aligns_neighbor_rows_with_actions_and_distinguishes_missing():
    observation = NodeObservation(
        simulation_time_s=1, node_id=4, destination_id=3, queue_length=200,
        neighbors=[NeighborObservation(node_id=3), NeighborObservation(node_id=1, trust_score=0)],
    )
    encoded = encode_observation(observation, "ns3", 3, queue_capacity=100)
    trust = NEIGHBOR_FEATURES.index("trust")
    direct = NEIGHBOR_FEATURES.index("is_destination")
    assert encoded.local_values[LOCAL_FEATURES.index("queue")] == 1
    assert not encoded.local_present[LOCAL_FEATURES.index("speed")]
    assert encoded.action_space.next_hops == (1, 3, None)
    assert encoded.neighbor_values[0][trust] == encoded.neighbor_values[1][trust] == 0
    assert encoded.neighbor_present[0][trust] and not encoded.neighbor_present[1][trust]
    assert encoded.neighbor_values[1][direct] == 1
    assert not any(encoded.neighbor_present[2])


def test_local_queue_uses_reported_capacity_without_changing_neighbor_scale():
    observation = NodeObservation(
        simulation_time_s=1, node_id=0, destination_id=2,
        queue_length=2, queue_capacity_packets=2,
        neighbors=[NeighborObservation(node_id=1, queue_length=2)],
    )
    local = LOCAL_FEATURES.index("queue")
    neighbor = NEIGHBOR_FEATURES.index("queue")
    automatic = encode_observation(observation, "ns3")
    assert automatic.local_values[local] == 1
    assert automatic.neighbor_values[0][neighbor] == pytest.approx(0.02)
    explicit = encode_observation(observation, "ns3", queue_capacity=10)
    assert explicit.local_values[local] == explicit.neighbor_values[0][neighbor] == pytest.approx(0.2)
