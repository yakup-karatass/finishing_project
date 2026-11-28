from scenarios.create_demo import create_demo

from simulators.mock.simulator import MockSimulator

from algorithms.random_routing.algorithm import (
    RandomRoutingAlgorithm
)

from algorithms.etx_routing.algorithm import (
    ETXRoutingAlgorithm
)

from core.services.experiment_controller import (
    ExperimentController
)


def run(algorithm):

    scenario = create_demo()

    scenario.simulation.algorithm_id = (
        algorithm.algorithm_id
    )

    simulator = MockSimulator()

    controller = ExperimentController(
        simulator,
        algorithm
    )

    metrics = controller.run(
        scenario,
        {"seed": scenario.simulation.seed}
    )

    snapshot = simulator.get_snapshot()

    print("\n" + "=" * 40)
    print("Algorithm:", algorithm.name)
    print("=" * 40)

    print("Time:", metrics.simulation_time_s)
    print("Sent:", metrics.packets_sent)
    print("Received:", metrics.packets_received)
    print("Dropped:", metrics.packets_dropped)
    print("Pending:", snapshot["packets_pending"])
    print("PDR (%):", metrics.pdr_percent)
    print("Goodput:", metrics.goodput_kbps)
    print("Delay (ms):", metrics.average_delay_ms)

    assert metrics.packets_sent == (
        metrics.packets_received
        + metrics.packets_dropped
        + snapshot["packets_pending"]
    )

    print("Packet accounting: OK")


if __name__ == "__main__":

    run(RandomRoutingAlgorithm())

    run(ETXRoutingAlgorithm())