from core.models.scenario import ScenarioConfig

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from core.services.simulator_factory import (
    SimulatorFactory
)

from core.services.experiment_controller import (
    ExperimentController
)

from run_ns3_custom_routing import (
    create_custom_scenario
)


ALGORITHMS = [
    "aodv",
    "olsr",
    "random_routing",
    "etx_routing"
]


def create_algorithm_scenario(algorithm_id):

    scenario = create_custom_scenario()

    data = scenario.model_dump(
        mode="json"
    )

    data["name"] = (
        f"Algorithm Test - {algorithm_id}"
    )

    data["simulation"]["algorithm_id"] = (
        algorithm_id
    )

    data["simulation"]["duration_s"] = 30

    data["simulation"]["decision_interval_s"] = 0.1

    data["simulation"]["metrics_interval_s"] = 1

    data["simulation"]["seed"] = 42

    return ScenarioConfig.model_validate(data)


def fmt(value):

    if value is None:
        return "N/A"

    if isinstance(value, float):
        return f"{value:.3f}"

    return str(value)


def run_algorithm(algorithm_id):

    scenario = create_algorithm_scenario(
        algorithm_id
    )

    simulator = SimulatorFactory.create(
        simulator_id="ns3",
        communication_range_m=80
    )

    algorithm = AlgorithmFactory.create(
        algorithm_id
    )

    controller = ExperimentController(
        simulator=simulator,
        algorithm=algorithm
    )

    last_print_time = -5.0

    print(
        "\n========================================"
        f"\nALGORITHM: {algorithm.name}"
        "\n========================================"
    )

    # IMPORTANT:
    # Callback receives the simulator.

    def on_step(active_simulator):

        nonlocal last_print_time

        metrics = active_simulator.get_metrics()

        if (
            metrics.simulation_time_s
            >= last_print_time + 5 - 1e-8
        ):

            last_print_time = (
                metrics.simulation_time_s
            )

            print(
                f"t={metrics.simulation_time_s:.2f}s"
                f" | Sent={metrics.packets_sent}"
                f" | Received={metrics.packets_received}"
                f" | PDR={fmt(metrics.pdr_percent)}"
                f" | Goodput={fmt(metrics.goodput_kbps)}"
            )

        return True

    final_metrics = controller.run(

        scenario,

        algorithm_config={
            "seed": 42
        },

        on_step=on_step
    )

    snapshot = simulator.get_snapshot()

    app_stats = (
        simulator.get_application_statistics()
    )

    print("\nFINAL RESULTS")

    print("Algorithm:", algorithm.name)

    print("Native routing:", algorithm.is_native)

    print("Time:", final_metrics.simulation_time_s)

    print("Sent:", final_metrics.packets_sent)

    print("Received:", final_metrics.packets_received)

    print("Dropped:", final_metrics.packets_dropped)

    print("PDR:", final_metrics.pdr_percent)

    print("Goodput:", final_metrics.goodput_kbps)

    print("Delay:", final_metrics.average_delay_ms)

    print(
        "Metrics samples:",
        len(controller.metrics_history)
    )

    assert abs(
        final_metrics.simulation_time_s - 30.0
    ) < 1e-6

    assert final_metrics.packets_sent > 0

    assert final_metrics.packets_received >= 0

    assert (
        final_metrics.packets_received
        <= final_metrics.packets_sent
    )

    if algorithm.is_native:

        assert not snapshot.get(
            "routing_tables",
            []
        )

        assert snapshot.get(
            "applied_actions",
            0
        ) == 0

    else:

        assert snapshot.get(
            "routing_protocol"
        ) == "custom"

        assert snapshot.get(
            "applied_actions",
            0
        ) > 0

        assert snapshot.get(
            "action_batches",
            0
        ) > 0

        assert snapshot.get(
            "routing_tables"
        )

        assert app_stats is not None

        assert (
            app_stats["attempted_packets"]
            ==
            app_stats["accepted_packets"]
            +
            app_stats["rejected_packets"]
        )

        print(
            "Applied actions:",
            snapshot["applied_actions"]
        )

        print(
            "Action batches:",
            snapshot["action_batches"]
        )

        print(
            "Application attempts:",
            app_stats["attempted_packets"]
        )

        print(
            "Rejected packets:",
            app_stats["rejected_packets"]
        )

        print("\nFINAL ROUTING TABLES")

        for table in snapshot["routing_tables"]:

            node_id = table["node_id"]

            print(
                f"N{node_id}"
                f" | Forwarded: "
                f"{table['forwarded_packets']}"
                f" | No route: "
                f"{table['no_route_packets']}"
            )

            for route in table["routes"]:

                print(
                    f"  Destination N"
                    f"{route['destination_id']}"
                    f" -> N"
                    f"{route['next_hop_id']}"
                )

    print(
        f"\n[PASS] {algorithm.name}"
        " completed successfully"
    )

    return {
        "algorithm": algorithm.name,
        "sent": final_metrics.packets_sent,
        "received": final_metrics.packets_received,
        "pdr": final_metrics.pdr_percent,
        "goodput": final_metrics.goodput_kbps,
        "delay": final_metrics.average_delay_ms
    }


def main():

    results = []

    for algorithm_id in ALGORITHMS:

        result = run_algorithm(
            algorithm_id
        )

        results.append(result)

    print(
        "\n========================================"
        "\nALGORITHM INTEGRATION SUMMARY"
        "\n========================================"
    )

    print(
        f"{'Algorithm':<23}"
        f"{'Sent':>10}"
        f"{'Received':>10}"
        f"{'PDR (%)':>12}"
        f"{'Goodput':>12}"
        f"{'Delay':>12}"
    )

    for result in results:

        print(
            f"{result['algorithm']:<23}"
            f"{result['sent']:>10}"
            f"{result['received']:>10}"
            f"{fmt(result['pdr']):>12}"
            f"{fmt(result['goodput']):>12}"
            f"{fmt(result['delay']):>12}"
        )

    print(
        "\nALL ALGORITHM "
        "INTEGRATION TESTS PASSED"
    )


if __name__ == "__main__":

    main()