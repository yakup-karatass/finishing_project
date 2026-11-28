import pytest

from pydantic import ValidationError

from core.models.observation import (
    NodeObservation,
    NeighborObservation
)

from core.models.action import (
    RoutingAction,
    RoutingDecision
)

from core.models.metrics import SimulationMetrics

from algorithms.random_routing.algorithm import (
    RandomRoutingAlgorithm
)

from algorithms.etx_routing.algorithm import (
    ETXRoutingAlgorithm
)


def create_observation():

    return NodeObservation(

        simulation_time_s=1.0,

        node_id=0,

        destination_id=5,

        neighbors=[

            NeighborObservation(
                node_id=1,
                etx=1.8
            ),

            NeighborObservation(
                node_id=2,
                etx=1.1
            ),

            NeighborObservation(
                node_id=3,
                etx=2.4
            )
        ]
    )


def test_etx_routing():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({})

    action = algorithm.decide(
        create_observation()
    )

    assert action.routing.next_hop_id == 2


def test_random_routing():

    algorithm = RandomRoutingAlgorithm()

    algorithm.initialize({"seed": 42})

    action = algorithm.decide(
        create_observation()
    )

    assert action.routing.next_hop_id in [1, 2, 3]


def test_random_reproducibility():

    algorithm = RandomRoutingAlgorithm()

    algorithm.initialize({"seed": 42})

    observation = create_observation()

    first = algorithm.decide(observation)

    algorithm.reset()

    second = algorithm.decide(observation)

    assert first == second


def test_no_neighbors():

    algorithm = ETXRoutingAlgorithm()

    observation = NodeObservation(
        simulation_time_s=0,
        node_id=0,
        destination_id=5
    )

    action = algorithm.decide(observation)

    assert action.routing.decision == RoutingDecision.HOLD


def test_invalid_action():

    with pytest.raises(ValidationError):

        RoutingAction(

            node_id=0,

            destination_id=5,

            next_hop_id=0
        )


def test_duplicate_neighbors():

    with pytest.raises(ValidationError):

        NodeObservation(

            simulation_time_s=0,

            node_id=0,

            destination_id=5,

            neighbors=[

                NeighborObservation(node_id=1),

                NeighborObservation(node_id=1)
            ]
        )


def test_metrics():

    metrics = SimulationMetrics(

        simulation_time_s=10,

        packets_sent=100,

        packets_received=80,

        received_payload_bytes=40960
    )

    assert metrics.pdr_percent == 80

    assert metrics.goodput_kbps == pytest.approx(
        32.768
    )


def test_undefined_metrics():

    metrics = SimulationMetrics(
        simulation_time_s=0
    )

    assert metrics.pdr is None

    assert metrics.goodput_kbps is None