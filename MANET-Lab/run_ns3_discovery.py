from simulators.ns3.simulator import NS3Simulator

from run_ns3_adapter import create_scenario


def print_neighbor_tables(tables):

    print(
        f"{'Node':<8}"
        f"{'HELLO TX':>11}"
        f"{'HELLO RX':>11}"
        f"{'Neighbors':>12}"
    )

    print("-" * 65)

    for table in tables:

        neighbors = [

            f"N{neighbor['node_id']}"

            for neighbor in table["neighbors"]
        ]

        neighbor_text = (
            ", ".join(neighbors)
            if neighbors
            else "-"
        )

        print(
            f"N{table['node_id']:<7}"
            f"{table['hello_sent']:>11}"
            f"{table['hello_received']:>11}"
            f"{table['neighbor_count']:>12}"
            f"    {neighbor_text}"
        )


def print_detailed_neighbors(tables):

    for table in tables:

        node_id = table["node_id"]

        print(
            f"\nNODE {node_id} NEIGHBOR TABLE"
        )

        print("-" * 78)

        print(
            f"{'Neighbor':<12}"
            f"{'Sequence':>10}"
            f"{'Received':>10}"
            f"{'Missing':>10}"
            f"{'Age':>12}"
            f"{'Queue':>10}"
        )

        for neighbor in table["neighbors"]:

            neighbor_id = neighbor["node_id"]

            sequence = neighbor["last_sequence"]

            received = neighbor["received_hello"]

            missing = neighbor[
                "missing_hello_in_span"
            ]

            age = neighbor["age_s"]

            queue = neighbor[
                "reported_queue_length"
            ]

            print(
                f"N{neighbor_id:<11}"
                f"{sequence:>10}"
                f"{received:>10}"
                f"{missing:>10}"
                f"{age:>12.3f}"
                f"{str(queue):>10}"
            )


def validate_tables(
    tables,
    valid_node_ids,
    current_time
):

    observed_nodes = set()

    for table in tables:

        node_id = table["node_id"]

        assert node_id in valid_node_ids

        assert node_id not in observed_nodes

        observed_nodes.add(node_id)

        neighbors = table["neighbors"]

        assert table["neighbor_count"] == len(
            neighbors
        )

        seen_neighbors = set()

        for neighbor in neighbors:

            neighbor_id = neighbor["node_id"]

            assert neighbor_id in valid_node_ids

            assert neighbor_id != node_id

            assert neighbor_id not in seen_neighbors

            seen_neighbors.add(neighbor_id)

            assert neighbor["active"] is True

            assert neighbor["received_hello"] > 0

            assert neighbor["last_sequence"] >= (
                neighbor["first_sequence"]
            )

            assert neighbor["sequence_span"] >= (
                neighbor["received_hello"]
            )

            assert neighbor[
                "missing_hello_in_span"
            ] >= 0

            assert (
                neighbor["last_seen_s"]
                <= current_time + 1e-9
            )

            assert (
                -1e-9
                <= neighbor["age_s"]
                <= 3.5 + 1e-9
            )

    assert observed_nodes == valid_node_ids


def get_expected_neighbors(node_ids):

    expected = {}

    for index, node_id in enumerate(node_ids):

        neighbors = set()

        if index > 0:

            neighbors.add(
                node_ids[index - 1]
            )

        if index < len(node_ids) - 1:

            neighbors.add(
                node_ids[index + 1]
            )

        expected[node_id] = neighbors

    return expected


def run_experiment(protocol):

    scenario = create_scenario(protocol)

    simulator = NS3Simulator(
        communication_range_m=75
    )

    simulator.configure(scenario)

    enabled_nodes = [

        node

        for node in scenario.nodes

        if node.enabled
    ]

    valid_node_ids = {

        node.node_id

        for node in enabled_nodes
    }

    ordered_node_ids = [

        node.node_id

        for node in sorted(

            enabled_nodes,

            key=lambda node: node.position.x
        )
    ]

    expected_neighbors = get_expected_neighbors(
        ordered_node_ids
    )

    next_print_time = 1.0

    ever_seen = {

        node_id: set()

        for node_id in valid_node_ids
    }

    try:

        simulator.start()

        print("\n" + "=" * 75)

        print(
            f"NEIGHBOR DISCOVERY — "
            f"{protocol.upper()}"
        )

        print("=" * 75)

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

            tables = snapshot[
                "neighbor_tables"
            ]

            validate_tables(

                tables,

                valid_node_ids,

                simulator.current_time_s
            )

            for table in tables:

                node_id = table["node_id"]

                actual = {

                    neighbor["node_id"]

                    for neighbor in table[
                        "neighbors"
                    ]
                }

                ever_seen[node_id].update(actual)

                unexpected = (

                    actual

                    - expected_neighbors[node_id]
                )

                assert not unexpected, (

                    f"N{node_id} discovered "
                    f"unexpected neighbors: "
                    f"{unexpected}"
                )


            if (
                simulator.current_time_s + 1e-9
                >= next_print_time
            ):

                print("\n" + "=" * 75)

                print(
                    f"Time: "
                    f"{simulator.current_time_s:.2f} s"
                )

                print_neighbor_tables(tables)

                next_print_time += 5.0


        snapshot = simulator.get_snapshot()

        tables = snapshot["neighbor_tables"]

        metrics = simulator.get_metrics()

        print("\n" + "=" * 75)

        print("FINAL NEIGHBOR TABLES")

        print("=" * 75)

        print_neighbor_tables(tables)

        print_detailed_neighbors(tables)


        total_hello_sent = sum(

            table["hello_sent"]

            for table in tables
        )

        total_hello_received = sum(

            table["hello_received"]

            for table in tables
        )

        total_send_errors = sum(

            table["hello_send_errors"]

            for table in tables
        )

        print("\n" + "=" * 75)

        print("FINAL RESULTS")

        print("=" * 75)

        print(
            "Protocol:",
            protocol.upper()
        )

        print(
            "Total HELLO sent:",
            total_hello_sent
        )

        print(
            "Total HELLO received:",
            total_hello_received
        )

        print(
            "HELLO send errors:",
            total_send_errors
        )

        print(
            "Application packets sent:",
            metrics.packets_sent
        )

        print(
            "Application packets received:",
            metrics.packets_received
        )

        print(
            "Application PDR:",
            metrics.pdr_percent
        )

        print(
            "Application goodput:",
            metrics.goodput_kbps
        )


        assert total_hello_sent > 0

        assert total_hello_received > 0

        assert total_send_errors == 0

        assert metrics.packets_received > 0


        # All expected chain neighbors must have
        # been discovered during the experiment.

        for node_id in ordered_node_ids:

            assert ever_seen[node_id] == (
                expected_neighbors[node_id]
            ), (

                f"N{node_id}: expected "

                f"{expected_neighbors[node_id]}, "

                f"observed {ever_seen[node_id]}"
            )


        print(
            "\nNeighbor discovery test passed."
        )


    finally:

        simulator.stop()


def main():

    for protocol in [
        "aodv",
        "olsr"
    ]:

        run_experiment(protocol)


if __name__ == "__main__":

    main()