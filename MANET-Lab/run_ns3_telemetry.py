from simulators.ns3.simulator import NS3Simulator

from run_ns3_adapter import create_scenario


def main():

    scenario = create_scenario("aodv")

    simulator = NS3Simulator(
        communication_range_m=75
    )

    simulator.configure(scenario)

    try:

        simulator.start()

        while not simulator.is_finished():

            simulator.advance(1.0)

            snapshot = simulator.get_snapshot()

            print("\n" + "=" * 75)

            print(
                f"Time: "
                f"{simulator.current_time_s:.2f} s"
            )

            print(
                f"{'Node':<8}"
                f"{'MAC TX':>10}"
                f"{'MAC RX':>10}"
                f"{'TX Drop':>12}"
                f"{'RX Drop':>12}"
                f"{'Queue':>10}"
            )

            for node in snapshot["nodes"]:

                stats = node["telemetry"]

                print(
                    f"{node['node_id']:<8}"
                    f"{stats['mac_tx']:>10}"
                    f"{stats['mac_rx']:>10}"
                    f"{stats['mac_tx_drop']:>12}"
                    f"{stats['mac_rx_drop']:>12}"
                    f"{str(stats['queue_length']):>10}"
                )

        metrics = simulator.get_metrics()

        print("\nFinal PDR:", metrics.pdr_percent)

    finally:

        simulator.stop()


if __name__ == "__main__":

    main()