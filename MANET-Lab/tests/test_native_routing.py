import pytest

from algorithms.native_routing.algorithm import (
    NativeRoutingAlgorithm
)

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from core.services.simulator_factory import (
    SimulatorFactory
)

from core.services.experiment_controller import (
    ExperimentController
)

from core.models.observation import (
    NodeObservation
)

from run_ns3_adapter import create_scenario


def test_native_algorithm():

    algorithm = NativeRoutingAlgorithm("aodv")

    assert algorithm.algorithm_id == "aodv"
    assert algorithm.is_native is True


def test_invalid_native_algorithm():

    with pytest.raises(ValueError):
        NativeRoutingAlgorithm("invalid")


def test_native_empty_actions():

    algorithm = NativeRoutingAlgorithm("olsr")

    assert algorithm.decide_batch([]) == []


def test_native_rejects_observations():

    algorithm = NativeRoutingAlgorithm("aodv")

    observation = NodeObservation(
        simulation_time_s=0,
        node_id=0,
        destination_id=1
    )

    with pytest.raises(NotImplementedError):
        algorithm.decide(observation)


def test_algorithm_factory():

    for algorithm_id in ["aodv", "olsr"]:

        algorithm = AlgorithmFactory.create(
            algorithm_id
        )

        assert algorithm.is_native is True

    for algorithm_id in [
        "random_routing",
        "etx_routing"
    ]:

        algorithm = AlgorithmFactory.create(
            algorithm_id
        )

        assert algorithm.is_native is False


def test_mock_factory():

    simulator = SimulatorFactory.create("mock")

    assert simulator.simulator_id == "mock"
    assert simulator.uses_native_routing is False


def test_ns3_factory():

    simulator = SimulatorFactory.create("ns3")

    assert simulator.simulator_id == "ns3"
    assert simulator.uses_native_routing is True


def test_supported_algorithms():

    mock_ids = {
        algorithm_id

        for name, algorithm_id

        in AlgorithmFactory.get_supported_algorithms(
            "mock"
        )
    }

    ns3_ids = {
        algorithm_id

        for name, algorithm_id

        in AlgorithmFactory.get_supported_algorithms(
            "ns3"
        )
    }

    assert mock_ids == {
        "random_routing",
        "etx_routing"
    }

    assert ns3_ids == {
        "aodv",
        "olsr",
        "random_routing",
        "etx_routing"
    }


def test_unknown_simulator():

    with pytest.raises(ValueError):

        AlgorithmFactory.get_supported_algorithms(
            "unknown"
        )


def test_incompatible_routing_mode():

    scenario = create_scenario("aodv")

    simulator = SimulatorFactory.create("ns3")

    algorithm = AlgorithmFactory.create(
        "random_routing"
    )

    controller = ExperimentController(
        simulator=simulator,
        algorithm=algorithm
    )

    with pytest.raises(ValueError):
        controller.run(scenario)


@pytest.mark.parametrize(
    "simulator_id",
    ["mock", "ns3"]
)
def test_algorithm_options_factory_compatibility(
    simulator_id
):

    options = (
        AlgorithmFactory.get_supported_algorithms(
            simulator_id
        )
    )

    for display_name, algorithm_id in options:

        algorithm = AlgorithmFactory.create(
            algorithm_id
        )

        assert algorithm.algorithm_id == algorithm_id

        assert isinstance(display_name, str)

        assert display_name