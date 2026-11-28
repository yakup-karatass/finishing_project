from core.services.experiment_controller import (
    ExperimentController
)

from core.services.simulator_factory import (
    SimulatorFactory
)

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from run_ns3_adapter import create_scenario


def main():

    for protocol in ["aodv", "olsr"]:

        scenario = create_scenario(protocol)

        simulator = SimulatorFactory.create(
            simulator_id="ns3",
            communication_range_m=75
        )

        algorithm = AlgorithmFactory.create(
            protocol
        )

        controller = ExperimentController(
            simulator,
            algorithm
        )

        metrics = controller.run(
            scenario,
            algorithm_config={"seed": 42}
        )

        print("\n" + "=" * 45)

        print(f"Protocol: {protocol.upper()}")
        print(f"Simulator: {simulator.name}")
        print(f"Time: {metrics.simulation_time_s}")

        print(f"Sent: {metrics.packets_sent}")
        print(f"Received: {metrics.packets_received}")
        print(f"Lost: {metrics.packets_dropped}")

        print(f"PDR: {metrics.pdr_percent}")
        print(f"Goodput: {metrics.goodput_kbps}")
        print(f"Delay: {metrics.average_delay_ms}")

        print(
            f"History samples: "
            f"{len(controller.metrics_history)}"
        )


if __name__ == "__main__":

    main()