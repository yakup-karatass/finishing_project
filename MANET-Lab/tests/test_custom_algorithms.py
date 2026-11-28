import pytest

from core.models.observation import (

    NodeObservation,

    NeighborObservation
)

from core.models.action import (

    RoutingDecision,

    RoutingAction,

    AlgorithmAction
)

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from core.services.experiment_controller import (
    ExperimentController
)

from algorithms.random_routing.algorithm import (
    RandomRoutingAlgorithm
)

from algorithms.etx_routing.algorithm import (
    ETXRoutingAlgorithm
)


def make_observation(

    neighbors=None,

    node_id=0,

    destination_id=5
):

    return NodeObservation(

        simulation_time_s=10,

        node_id=node_id,

        destination_id=destination_id,

        queue_length=0,

        neighbors=neighbors or []
    )


def test_random_ns3_no_neighbors():

    algorithm = RandomRoutingAlgorithm()

    algorithm.initialize({

        "seed": 42,

        "simulator_id": "ns3"
    })

    observation = make_observation()

    action = algorithm.decide(observation)

    assert action.routing.decision == (
        RoutingDecision.DROP
    )


def test_etx_ns3_no_neighbors():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3"
    })

    action = algorithm.decide(
        make_observation()
    )

    assert action.routing.decision == (
        RoutingDecision.DROP
    )


def test_random_mock_no_neighbors():

    algorithm = RandomRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "mock"
    })

    action = algorithm.decide(
        make_observation()
    )

    assert action.routing.decision == (
        RoutingDecision.HOLD
    )


def test_etx_mock_no_neighbors():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "mock"
    })

    action = algorithm.decide(
        make_observation()
    )

    assert action.routing.decision == (
        RoutingDecision.HOLD
    )


@pytest.mark.parametrize(

    "algorithm_id",

    [
        "random_routing",
        "etx_routing"
    ]
)
def test_direct_destination_priority(
    algorithm_id
):

    algorithm = AlgorithmFactory.create(
        algorithm_id
    )

    algorithm.initialize({

        "simulator_id": "ns3",

        "seed": 42
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(

                node_id=1,

                etx=1
            ),

            NeighborObservation(

                node_id=5,

                etx=2
            )
        ]
    )

    action = algorithm.decide(observation)

    assert action.routing.next_hop_id == 5


def test_etx_minimum_selection():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3"
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(
                node_id=1,
                etx=1.5
            ),

            NeighborObservation(
                node_id=2,
                etx=1.1
            ),

            NeighborObservation(
                node_id=3,
                etx=1.8
            )
        ]
    )

    action = algorithm.decide(observation)

    assert action.routing.next_hop_id == 2


def test_etx_unknown_links():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3"
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(
                node_id=1,
                etx=None
            ),

            NeighborObservation(
                node_id=2,
                etx=1.5
            )
        ]
    )

    action = algorithm.decide(observation)

    assert action.routing.next_hop_id == 2


def test_etx_all_unknown_links():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3"
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(
                node_id=1,
                etx=None
            )
        ]
    )

    action = algorithm.decide(observation)

    assert action.routing.decision == (
        RoutingDecision.DROP
    )


def test_etx_tie_breaking():

    algorithm = ETXRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3"
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(
                node_id=3,
                etx=1.0
            ),

            NeighborObservation(
                node_id=1,
                etx=1.0
            )
        ]
    )

    action = algorithm.decide(observation)

    assert action.routing.next_hop_id == 1


def test_random_reproducibility_ns3():

    algorithm = RandomRoutingAlgorithm()

    algorithm.initialize({

        "simulator_id": "ns3",

        "seed": 42
    })

    observation = make_observation(

        neighbors=[

            NeighborObservation(node_id=1),

            NeighborObservation(node_id=2),

            NeighborObservation(node_id=3)
        ]
    )

    first_sequence = [

        algorithm.decide(
            observation
        ).routing.next_hop_id

        for _ in range(20)
    ]

    algorithm.reset()

    second_sequence = [

        algorithm.decide(
            observation
        ).routing.next_hop_id

        for _ in range(20)
    ]

    assert first_sequence == second_sequence


def test_validate_correct_action():

    observation = make_observation(

        neighbors=[

            NeighborObservation(node_id=1)
        ]
    )

    action = AlgorithmAction(

        routing=RoutingAction(

            node_id=0,

            destination_id=5,

            decision=RoutingDecision.FORWARD,

            next_hop_id=1
        )
    )

    ExperimentController.validate_actions(

        [observation],

        [action]
    )


def test_validate_invalid_next_hop():

    observation = make_observation(

        neighbors=[

            NeighborObservation(node_id=1)
        ]
    )

    action = AlgorithmAction(

        routing=RoutingAction(

            node_id=0,

            destination_id=5,

            decision=RoutingDecision.FORWARD,

            next_hop_id=2
        )
    )

    with pytest.raises(ValueError):

        ExperimentController.validate_actions(

            [observation],

            [action]
        )


def test_validate_missing_action():

    observation = make_observation()

    with pytest.raises(ValueError):

        ExperimentController.validate_actions(

            [observation],

            []
        )


def test_validate_duplicate_action():

    observation = make_observation()

    action = AlgorithmAction(

        routing=RoutingAction(

            node_id=0,

            destination_id=5,

            decision=RoutingDecision.DROP
        )
    )

    with pytest.raises(ValueError):

        ExperimentController.validate_actions(

            [observation],

            [action, action]
        )