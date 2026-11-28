from collections import Counter

from simulators.ns3.simulator import NS3Simulator

from run_ns3_adapter import create_scenario


def main():

    scenario = create_scenario("aodv")

    simulator = NS3Simulator(
        communication_range_m=75
    )

    simulator.configure(scenario)

    successful = Counter()

    failed = Counter()

    omitted = 0

    valid_node_ids = {

        node.node_id

        for node in scenario.nodes

        if node.enabled
    }

    try:

        simulator.start()

        print("=" * 60)

        print("MANET-Lab Transmission Tracking Test")

        print("=" * 60)

        print("Protocol: AODV")

        print(f"Nodes: {scenario.node_count}")

        print("Communication range: 75 m")

        print("Simulation started\n")


        while not simulator.is_finished():

            remaining = (
                scenario.simulation.duration_s
                - simulator.current_time_s
            )

            if remaining <= 1e-9:
                break

            simulator.advance(
                min(0.1, remaining)
            )

            snapshot = simulator.get_snapshot()

            events = snapshot["transmissions"]

            omitted += snapshot.get(
                "omitted_transmission_events",
                0
            )


            for event in events:

                source = event["source"]

                target = event["target"]

                assert source in valid_node_ids

                assert target in valid_node_ids

                assert source != target

                key = (
                    source,
                    target
                )


                if event["success"]:

                    successful[key] += 1

                    status = "ACKED"

                else:

                    failed[key] += 1

                    status = "DROPPED"


                event_time = event[
                    "simulation_time_s"
                ]

                packet_size = event[
                    "packet_size_bytes"
                ]

                print(
                    f"t={event_time:8.4f}"
                    f" | N{source} -> N{target}"
                    f" | {status:<8}"
                    f" | {packet_size} bytes"
                )


        # =========================================
        # SUCCESSFUL TRANSMISSIONS
        # =========================================

        print("\n" + "=" * 60)

        print("SUCCESSFUL TRANSMISSIONS")

        print("=" * 60)


        for (source, target), count in sorted(
            successful.items()
        ):

            print(
                f"N{source} -> N{target}: "
                f"{count}"
            )


        # =========================================
        # FAILED TRANSMISSIONS
        # =========================================

        print("\n" + "=" * 60)

        print("FAILED TRANSMISSIONS")

        print("=" * 60)


        for (source, target), count in sorted(
            failed.items()
        ):

            print(
                f"N{source} -> N{target}: "
                f"{count}"
            )


        # =========================================
        # NODE TELEMETRY
        # =========================================

        snapshot = simulator.get_snapshot()

        print("\n" + "=" * 85)

        print("NODE TELEMETRY")

        print("=" * 85)


        print(
            f"{'Node':<8}"
            f"{'MAC TX':>10}"
            f"{'MAC RX':>10}"
            f"{'ACKED':>10}"
            f"{'DROPPED':>10}"
            f"{'Queue':>10}"
        )


        for node in snapshot["nodes"]:

            stats = node["telemetry"]

            print(
                f"{node['node_id']:<8}"
                f"{stats['mac_tx']:>10}"
                f"{stats['mac_rx']:>10}"
                f"{stats['acked_mpdu']:>10}"
                f"{stats['dropped_mpdu']:>10}"
                f"{str(stats['queue_length']):>10}"
            )


        # =========================================
        # FINAL METRICS
        # =========================================

        metrics = simulator.get_metrics()

        print("\n" + "=" * 60)

        print("FINAL RESULTS")

        print("=" * 60)

        print(
            "Simulation time:",
            metrics.simulation_time_s
        )

        print(
            "Total successful MAC events:",
            sum(successful.values())
        )

        print(
            "Total dropped MAC events:",
            sum(failed.values())
        )

        print(
            "Omitted visual events:",
            omitted
        )

        print(
            "Packets sent:",
            metrics.packets_sent
        )

        print(
            "Packets received:",
            metrics.packets_received
        )

        print(
            "PDR:",
            metrics.pdr_percent
        )

        print(
            "Goodput:",
            metrics.goodput_kbps
        )

        print(
            "Delay:",
            metrics.average_delay_ms
        )


        assert successful, (
            "No successful transmission detected"
        )

        assert metrics.packets_received > 0, (
            "No application packets received"
        )

        print(
            "\nTransmission tracking test passed."
        )


    finally:

        simulator.stop()


if __name__ == "__main__":

    main()