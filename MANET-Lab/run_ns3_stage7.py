import math

from collections import Counter

from simulators.ns3.simulator import (
    NS3Simulator
)

from run_ns3_adapter import (
    create_scenario
)


def fmt(value):

    if value is None:

        return "N/A"

    if isinstance(value, float):

        return f"{value:.3f}"

    return str(value)


def print_observations(observations):

    for observation in observations:

        print(
            f"\nNODE {observation.node_id}"
            f" | Destination {observation.destination_id}"
            f" | Queue {observation.queue_length}"
        )

        print("-" * 85)

        print(

            f"{'Neighbor':<12}"

            f"{'RSSI':>10}"

            f"{'SINR':>10}"

            f"{'PRR IN':>10}"

            f"{'PRR OUT':>10}"

            f"{'ETX':>10}"

            f"{'Queue':>10}"
        )

        for neighbor in observation.neighbors:

            print(

                f"N{neighbor.node_id:<11}"

                f"{fmt(neighbor.rssi_dbm):>10}"

                f"{fmt(neighbor.sinr_db):>10}"

                f"{fmt(neighbor.incoming_prr):>10}"

                f"{fmt(neighbor.outgoing_prr):>10}"

                f"{fmt(neighbor.etx):>10}"

                f"{fmt(neighbor.queue_length):>10}"
            )


def validate_observations(observations):

    measured_etx = 0

    for observation in observations:

        for neighbor in observation.neighbors:

            assert (
                neighbor.node_id
                != observation.node_id
            )

            assert neighbor.trust_score is None

            assert neighbor.distance_m is None

            assert neighbor.route_progress is None

            assert neighbor.age_s is not None

            assert neighbor.age_s <= 3.5 + 1e-9

            if neighbor.incoming_prr is not None:

                assert (

                    0 <= neighbor.incoming_prr <= 1
                )

            if neighbor.outgoing_prr is not None:

                assert (

                    0 <= neighbor.outgoing_prr <= 1
                )

            if neighbor.etx is not None:

                assert neighbor.etx >= 1

                assert neighbor.incoming_prr is not None

                assert neighbor.outgoing_prr is not None

                expected = 1 / (

                    neighbor.incoming_prr

                    *

                    neighbor.outgoing_prr
                )

                assert math.isclose(

                    expected,

                    neighbor.etx,

                    rel_tol=1e-8
                )

                measured_etx += 1

    return measured_etx


def run_experiment(protocol):

    scenario = create_scenario(
        protocol
    )

    simulator = NS3Simulator(

        communication_range_m=75,

        discovery_enabled=True
    )

    simulator.configure(scenario)

    successful = Counter()

    dropped = Counter()

    next_print_time = 5.0

    etx_seen = 0

    try:

        simulator.start()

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

            for event in snapshot.get(
                "transmissions",
                []
            ):

                key = (

                    event["source"],

                    event["target"]
                )

                if event["success"]:

                    successful[key] += 1

                else:

                    dropped[key] += 1

            observations = (

                simulator.get_local_observations()
            )

            etx_seen = max(

                etx_seen,

                validate_observations(
                    observations
                )
            )

            if (

                simulator.current_time_s + 1e-9

                >= next_print_time
            ):

                print("\n" + "=" * 85)

                print(
                    f"{protocol.upper()}"
                    f" | Time {simulator.current_time_s:.2f}"
                )

                print_observations(
                    observations
                )

                next_print_time += 5.0


        snapshot = simulator.get_snapshot()

        metrics = simulator.get_metrics()

        overhead = snapshot.get(

            "discovery_overhead",

            {}
        )

        print("\n" + "=" * 85)

        print("STAGE 7 FINAL RESULTS")

        print("=" * 85)

        print(
            "Protocol:",
            protocol.upper()
        )

        print(
            "Time:",
            metrics.simulation_time_s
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

        print(
            "MAC ACK events:",
            sum(successful.values())
        )

        print(
            "MAC DROP events:",
            sum(dropped.values())
        )

        print(
            "PHY links:",
            len(snapshot["link_quality"])
        )

        print(
            "Neighbor tables:",
            len(snapshot["neighbor_tables"])
        )

        print(
            "HELLO packets:",
            overhead.get("hello_packets_sent")
        )

        print(
            "HELLO payload bytes:",
            overhead.get("hello_payload_bytes_sent")
        )

        print(
            "Valid ETX observations:",
            etx_seen
        )

        assert metrics.packets_received > 0

        assert successful

        assert snapshot["link_quality"]

        assert snapshot["neighbor_tables"]

        assert etx_seen > 0

        print(
            "\nSTAGE 7 INTEGRATION TEST PASSED"
        )

    finally:

        simulator.stop()


def main():

    run_experiment("aodv")

    run_experiment("olsr")


if __name__ == "__main__":

    main()