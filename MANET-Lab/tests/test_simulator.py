import pytest

from scenarios.create_demo import create_demo

from simulators.mock.topology import TopologyEngine
from simulators.mock.simulator import MockSimulator

from algorithms.random_routing.algorithm import (
    RandomRoutingAlgorithm
)

from core.services.experiment_controller import (
    ExperimentController
)


def test_topology():

    scenario = create_demo()

    topology = TopologyEngine(scenario.nodes)

    assert topology.get_neighbors(0) == [1, 2]


def test_observations():

    simulator = MockSimulator()

    simulator.configure(create_demo())

    observations = simulator.get_observations()

    assert len(observations) == 5


def run_simulation():

    simulator = MockSimulator()

    algorithm = RandomRoutingAlgorithm()

    controller = ExperimentController(
        simulator,
        algorithm
    )

    metrics = controller.run(
        create_demo(),
        {"seed": 42}
    )

    return metrics, simulator.get_snapshot()


def test_simulation():

    metrics, snapshot = run_simulation()

    assert metrics.packets_sent > 0

    assert metrics.simulation_time_s == pytest.approx(
        120
    )

    assert 0 <= metrics.pdr_percent <= 100


def test_packet_accounting():

    metrics, snapshot = run_simulation()

    assert metrics.packets_sent == (
        metrics.packets_received
        + metrics.packets_dropped
        + snapshot["packets_pending"]
    )


def test_reproducibility():

    first, _ = run_simulation()

    second, _ = run_simulation()

    assert first == second
    
def test_successful_packet_delivery():

    metrics, snapshot = run_simulation()

    assert metrics.packets_received > 0

    assert metrics.pdr_percent > 0

    assert metrics.average_delay_ms is not None