import math

from simulators.ns3.simulator import NS3Simulator

from run_ns3_adapter import create_scenario


def print_link_quality(links):

    print(
        f"{'Link':<13}"
        f"{'RSSI':>11}"
        f"{'Noise':>11}"
        f"{'SINR':>11}"
        f"{'EWMA SINR':>13}"
        f"{'Samples':>10}"
        f"{'Age':>10}"
    )

    print("-" * 79)

    for link in links:

        source = link["source"]

        target = link["target"]

        name = f"N{source}->N{target}"

        print(
            f"{name:<13}"
            f"{link['rssi_dbm']:>11.2f}"
            f"{link['noise_dbm']:>11.2f}"
            f"{link['sinr_db']:>11.2f}"
            f"{link['ewma_sinr_db']:>13.2f}"
            f"{link['samples']:>10}"
            f"{link['age_s']:>10.3f}"
        )


def validate_links(
    links,
    valid_node_ids,
    current_time
):

    seen = set()

    for link in links:

        source = link["source"]

        target = link["target"]

        key = (source, target)

        assert source in valid_node_ids

        assert target in valid_node_ids

        assert source != target

        assert key not in seen

        seen.add(key)

        assert link["samples"] > 0

        assert math.isfinite(
            link["rssi_dbm"]
        )

        assert math.isfinite(
            link["noise_dbm"]
        )

        assert math.isfinite(
            link["sinr_db"]
        )

        assert math.isclose(

            link["sinr_db"],

            link["rssi_dbm"] - link["noise_dbm"],

            rel_tol=1e-9,

            abs_tol=1e-9
        )

        assert (
            link["last_seen_s"]
            <= current_time + 1e-9
        )

        assert link["age_s"] >= -1e-9


def run_experiment(protocol):

    scenario = create_scenario(protocol)

    simulator = NS3Simulator(
        communication_range_m=75
    )

    simulator.configure(scenario)

    valid_node_ids = {

        node.node_id

        for node in scenario.nodes

        if node.enabled
    }

    previous_samples = {}

    next_print_time = 5.0

    try:

        simulator.start()

        print("\n" + "=" * 79)

        print(
            f"SIGNAL QUALITY TEST — {protocol.upper()}"
        )

        print("=" * 79)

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

            links = snapshot["link_quality"]

            validate_links(

                links,

                valid_node_ids,

                simulator.current_time_s
            )

            for link in links:

                key = (

                    link["source"],

                    link["target"]
                )

                samples = link["samples"]

                previous = previous_samples.get(
                    key,
                    0
                )

                assert samples >= previous

                previous_samples[key] = samples

            if (
                simulator.current_time_s + 1e-9
                >= next_print_time
            ):

                print("\n" + "=" * 79)

                print(
                    f"Time: "
                    f"{simulator.current_time_s:.2f} s"
                )

                print(
                    f"Observed links: {len(links)}"
                )

                print_link_quality(links)

                next_print_time += 5.0


        snapshot = simulator.get_snapshot()

        links = snapshot["link_quality"]

        metrics = simulator.get_metrics()

        print("\n" + "=" * 79)

        print("FINAL SIGNAL QUALITY")

        print("=" * 79)

        print_link_quality(links)

        total_samples = sum(

            link["samples"]

            for link in links
        )

        print("\nFinal metrics")

        print(
            f"Protocol: {protocol.upper()}"
        )

        print(
            f"Observed directed links: "
            f"{len(links)}"
        )

        print(
            f"Total PHY samples: "
            f"{total_samples}"
        )

        print(
            f"Packets sent: "
            f"{metrics.packets_sent}"
        )

        print(
            f"Packets received: "
            f"{metrics.packets_received}"
        )

        print(
            f"PDR: "
            f"{metrics.pdr_percent}"
        )

        print(
            f"Goodput: "
            f"{metrics.goodput_kbps}"
        )

        assert links, (
            "No PHY link measurements detected"
        )

        assert total_samples > 0

        assert metrics.packets_received > 0

        print(
            "\nSignal quality test passed."
        )

    finally:

        simulator.stop()


def main():

    for protocol in ["aodv", "olsr"]:

        run_experiment(protocol)


if __name__ == "__main__":

    main()