import math

from core.models.scenario import (
    ScenarioConfig
)

from core.models.action import (
    RoutingDecision,
    RoutingAction,
    AlgorithmAction
)

from simulators.ns3.simulator import (
    NS3Simulator
)

from simulators.ns3.messages import (
    IPCMessage,
    MessageType
)

from run_ns3_adapter import (
    create_scenario
)


# =================================================
# TEST SCENARIO
# =================================================

def create_custom_scenario():

    base = create_scenario("aodv")

    data = base.model_dump(
        mode="json"
    )

    data["name"] = (
        "Python Controlled Custom Routing"
    )

    data["description"] = (

        "Diamond topology with dynamic "

        "Python controlled next-hop selection"
    )

    data["nodes"] = data["nodes"][:4]

    positions = [

        (0, 50),

        (50, 100),

        (50, 0),

        (100, 50)
    ]

    for index, node in enumerate(
        data["nodes"]
    ):

        node["node_id"] = index

        node["position"] = {

            "x": positions[index][0],

            "y": positions[index][1],

            "z": 0
        }

        node["enabled"] = True

        node["speed_mps"] = 0

        if index == 0:

            node["role"] = "source"

        elif index == 3:

            node["role"] = "destination"

        else:

            node["role"] = "normal"


    # Static topology and no attacks.

    data["attack"]["attack_type"] = "none"

    data["attack"]["malicious_node_ids"] = []

    data["attack"]["start_time_s"] = 0

    data["attack"]["end_time_s"] = None

    data["mobility"]["model"] = "static"


    # Traffic begins after neighbor discovery.

    flow = data["traffic"]["flows"][0]

    flow["source_id"] = 0

    flow["destination_id"] = 3

    flow["protocol"] = "udp"

    flow["pattern"] = "cbr"

    flow["data_rate_kbps"] = 100

    flow["packet_size_bytes"] = 512

    flow["start_time_s"] = 5.0

    flow["end_time_s"] = 29.0

    data["traffic"]["flows"] = [flow]


    # Simulation

    simulation = data["simulation"]

    simulation["algorithm_id"] = "custom"

    simulation["simulator"] = "ns3"

    simulation["duration_s"] = 30.0

    simulation["decision_interval_s"] = 0.1

    simulation["seed"] = 42

    return ScenarioConfig.model_validate(
        data
    )


# =================================================
# ACTION CREATION
# =================================================

def forward(
    node_id,
    destination_id,
    next_hop_id
):

    return AlgorithmAction(

        routing=RoutingAction(

            node_id=node_id,

            destination_id=destination_id,

            decision=RoutingDecision.FORWARD,

            next_hop_id=next_hop_id
        )
    )


def drop(
    node_id,
    destination_id
):

    return AlgorithmAction(

        routing=RoutingAction(

            node_id=node_id,

            destination_id=destination_id,

            decision=RoutingDecision.DROP,

            next_hop_id=None
        )
    )


# =================================================
# ROUTE A
# =================================================

def install_route_a(simulator):

    actions = [

        forward(0, 3, 1),

        forward(1, 3, 3),

        drop(2, 3)
    ]

    simulator.apply_actions(
        actions
    )

    print(

        f"\n[t={simulator.current_time_s:.2f}] "

        "PYTHON ACTION: N0 -> N1 -> N3"
    )


# =================================================
# ROUTE B
# =================================================

def install_route_b(simulator):

    actions = [

        forward(0, 3, 2),

        drop(1, 3),

        forward(2, 3, 3)
    ]

    simulator.apply_actions(
        actions
    )

    print(

        f"\n[t={simulator.current_time_s:.2f}] "

        "PYTHON ACTION: N0 -> N2 -> N3"
    )


# =================================================
# REMOVE SOURCE ROUTE
# =================================================

def remove_source_route(simulator):

    simulator.apply_actions([

        drop(0, 3)
    ])

    print(

        f"\n[t={simulator.current_time_s:.2f}] "

        "PYTHON ACTION: SOURCE ROUTE REMOVED"
    )


# =================================================
# ADVANCE TO TARGET TIME
# =================================================

def advance_to(
    simulator,
    target_time
):

    while (

        simulator.current_time_s

        < target_time - 1e-8
    ):

        if simulator.is_finished():

            break

        remaining = (

            target_time

            - simulator.current_time_s
        )

        if remaining < 1e-6:

            break

        simulator.advance(

            min(0.1, remaining)
        )


# =================================================
# ROUTING TABLE ACCESS
# =================================================

def get_next_hop(
    simulator,
    node_id,
    destination_id
):

    for table in simulator.get_routing_tables():

        if table["node_id"] != node_id:

            continue

        for route in table["routes"]:

            if route["destination_id"] == destination_id:

                return route["next_hop_id"]

    return None


def get_forwarded(
    simulator,
    node_id
):

    for table in simulator.get_routing_tables():

        if table["node_id"] == node_id:

            return table["forwarded_packets"]

    return 0


# =================================================
# PRINT ROUTING TABLES
# =================================================

def print_routing_tables(simulator):

    print(

        f"\nROUTING TABLES "

        f"t={simulator.current_time_s:.2f}"
    )

    for table in simulator.get_routing_tables():

        node_id = table["node_id"]

        print(

            f"\nNode {node_id}"

            f" | Forwarded: "

            f"{table['forwarded_packets']}"

            f" | No route: "

            f"{table['no_route_packets']}"
        )

        for route in table["routes"]:

            print(

                f"  Destination N"

                f"{route['destination_id']}"

                f" -> Next hop N"

                f"{route['next_hop_id']}"
            )


# =================================================
# NEIGHBOR DISCOVERY TEST
# =================================================

def validate_discovery(simulator):

    expected = {

        0: {1, 2},

        1: {0, 3},

        2: {0, 3},

        3: {1, 2}
    }

    tables = simulator.get_snapshot()[
        "neighbor_tables"
    ]

    actual = {}

    for table in tables:

        actual[table["node_id"]] = {

            neighbor["node_id"]

            for neighbor in table["neighbors"]

            if neighbor["active"]
        }

    print("\nNEIGHBOR DISCOVERY")

    for node_id, neighbors in sorted(
        actual.items()
    ):

        print(

            f"N{node_id}: "

            f"{sorted(neighbors)}"
        )

    assert actual == expected, (

        f"Unexpected neighbors: {actual}"
    )

    print(
        "[PASS] Diamond topology discovered"
    )


# =================================================
# ACTION VALIDATION TEST
# =================================================

def validate_invalid_actions(simulator):

    initial_time = (
        simulator.current_time_s
    )


    # N0 and N3 are not direct neighbors.

    try:

        simulator.apply_actions([

            forward(0, 3, 3)
        ])

    except ValueError:

        print(

            "[PASS] Python rejected "

            "non-neighbor next hop"
        )

    else:

        raise AssertionError(

            "Python accepted an invalid next hop"
        )

    assert get_next_hop(

        simulator,

        0,

        3

    ) == 1


    # Bypass Python validation and check C++.
    #
    # First command is valid.
    # Second command is invalid.
    #
    # Neither should be applied.

    message = IPCMessage(

        type=MessageType.ACTION,

        payload={

            "actions": [

                {

                    "node_id": 0,

                    "destination_id": 3,

                    "decision": "forward",

                    "next_hop_id": 2
                },

                {

                    "node_id": 1,

                    "destination_id": 3,

                    "decision": "forward",

                    "next_hop_id": 2
                }
            ]
        }
    )

    rejected = False

    try:

        response = simulator.bridge.request(
            message
        )

        rejected = (

            response.type == MessageType.ERROR
        )

    except Exception as error:

        if simulator.process.poll() is not None:

            raise AssertionError(

                "Invalid action terminated "

                "the C++ process"

            ) from error

        if "neighbor" not in str(error).lower():

            raise

        rejected = True

    assert rejected, (

        "C++ accepted an invalid action batch"
    )

    print(

        "[PASS] C++ rejected invalid action batch"
    )


    # Fetch a new state to verify the real C++
    # routing table rather than Python's cache.

    simulator.advance(0.1)

    assert get_next_hop(

        simulator,

        0,

        3

    ) == 1, (

        "Invalid batch partially changed routes"
    )

    assert get_next_hop(

        simulator,

        1,

        3

    ) == 3

    assert math.isclose(

        simulator.current_time_s,

        initial_time + 0.1,

        abs_tol=1e-8,

        rel_tol=0
    )

    print(

        "[PASS] Invalid batch made no partial updates"
    )

    print(

        "[PASS] Simulation continued after invalid action"
    )


# =================================================
# PREVIOUS NEXT-HOP OBSERVATION
# =================================================

def validate_previous_next_hop(simulator):

    observation = next(

        observation

        for observation in simulator.get_observations()

        if observation.node_id == 0

        and observation.destination_id == 3
    )

    assert observation.previous_next_hop == 1

    print(

        "[PASS] Previous next-hop available "

        "in NodeObservation"
    )


# =================================================
# MAIN TEST
# =================================================

def main():

    scenario = create_custom_scenario()

    simulator = NS3Simulator(

        communication_range_m=80,

        discovery_enabled=True
    )

    simulator.configure(scenario)

    assert not simulator.uses_native_routing

    try:

        simulator.start()

        print(

            "\n========================================"

            "\nPYTHON CUSTOM ROUTING INTEGRATION TEST"

            "\n========================================"
        )


        # =========================================
        # PHASE 1: NEIGHBOR DISCOVERY
        # =========================================

        advance_to(
            simulator,
            4.0
        )

        validate_discovery(simulator)

        observations = simulator.get_observations()

        assert len(observations) == 3

        print(

            "[PASS] Python observations available"
        )


        # =========================================
        # PHASE 2: ROUTE A
        # =========================================

        action_time = simulator.current_time_s

        install_route_a(simulator)

        assert math.isclose(

            action_time,

            simulator.current_time_s,

            rel_tol=0,

            abs_tol=1e-9
        )

        assert simulator.last_action_ack.applied_count == 3

        print(

            "[PASS] ACTION_ACK received"

            " without advancing time"
        )

        assert get_next_hop(

            simulator,
            0,
            3

        ) == 1

        assert get_next_hop(

            simulator,
            1,
            3

        ) == 3

        validate_previous_next_hop(
            simulator
        )

        validate_invalid_actions(
            simulator
        )

        advance_to(
            simulator,
            10.0
        )

        metrics_a = simulator.get_metrics()

        forwarded_n1_a = get_forwarded(

            simulator,

            1
        )

        forwarded_n2_a = get_forwarded(

            simulator,

            2
        )

        assert metrics_a.packets_received > 0

        assert forwarded_n1_a > 0

        assert forwarded_n2_a == 0

        print(

            f"\n[PASS] Route A delivered "

            f"{metrics_a.packets_received} packets"
        )

        print_routing_tables(simulator)


        # =========================================
        # PHASE 3: ROUTE B
        # =========================================

        install_route_b(simulator)

        assert get_next_hop(

            simulator,

            0,

            3

        ) == 2

        advance_to(

            simulator,

            20.0
        )

        metrics_b = simulator.get_metrics()

        forwarded_n2_b = get_forwarded(

            simulator,

            2
        )

        assert (

            metrics_b.packets_received

            > metrics_a.packets_received
        )

        assert (

            forwarded_n2_b

            > forwarded_n2_a
        )

        print(

            f"\n[PASS] Route B delivered "

            f"{metrics_b.packets_received - metrics_a.packets_received}"

            " additional packets"
        )

        print_routing_tables(simulator)


        # =========================================
        # PHASE 4: REMOVE ROUTE
        # =========================================

        app_before = (

            simulator.get_application_statistics()
        )

        remove_source_route(simulator)

        assert get_next_hop(

            simulator,

            0,

            3

        ) is None

        advance_to(

            simulator,

            25.0
        )

        metrics_drop = simulator.get_metrics()

        app_after = (

            simulator.get_application_statistics()
        )

        assert (

            metrics_drop.packets_received

            - metrics_b.packets_received

            <= 2
        )

        assert (

            app_after["rejected_packets"]

            > app_before["rejected_packets"]
        )

        assert (

            metrics_drop.packets_sent

            > metrics_b.packets_sent
        )

        print(

            "\n[PASS] DROP removed the route"
        )

        print(

            "[PASS] No-route packets included "

            "in application accounting"
        )

        print_routing_tables(simulator)


        # =========================================
        # PHASE 5: RESTORE ROUTE A
        # =========================================

        forwarded_n1_before_restore = get_forwarded(

            simulator,

            1
        )

        install_route_a(simulator)

        advance_to(

            simulator,

            30.0
        )

        final_metrics = simulator.get_metrics()

        final_app = (

            simulator.get_application_statistics()
        )

        assert (

            final_metrics.packets_received

            > metrics_drop.packets_received
        )

        assert (

            get_forwarded(simulator, 1)

            > forwarded_n1_before_restore
        )

        assert (

            final_app["attempted_packets"]

            ==

            final_app["accepted_packets"]

            +

            final_app["rejected_packets"]
        )

        assert (

            final_metrics.packets_sent

            ==

            final_app["attempted_packets"]
        )

        assert (

            final_metrics.packets_received

            <=

            final_app["accepted_packets"]
        )

        print(

            "\n[PASS] Restored route resumed delivery"
        )

        print(

            "[PASS] Application accounting correct"
        )


        # =========================================
        # FINAL RESULTS
        # =========================================

        print_routing_tables(simulator)

        snapshot = simulator.get_snapshot()

        print(

            "\n========================================"

            "\nFINAL INTEGRATION RESULTS"

            "\n========================================"
        )

        print(

            "Simulation time:",

            final_metrics.simulation_time_s
        )

        print(

            "Application attempts:",

            final_app["attempted_packets"]
        )

        print(

            "Socket accepted:",

            final_app["accepted_packets"]
        )

        print(

            "Socket rejected:",

            final_app["rejected_packets"]
        )

        print(

            "Packets received:",

            final_metrics.packets_received
        )

        print(

            "Packets dropped:",

            final_metrics.packets_dropped
        )

        print(

            "PDR:",

            final_metrics.pdr_percent
        )

        print(

            "Goodput:",

            final_metrics.goodput_kbps
        )

        print(

            "Average delay:",

            final_metrics.average_delay_ms
        )

        print(

            "Applied actions:",

            snapshot["applied_actions"]
        )

        print(

            "Action batches:",

            snapshot["action_batches"]
        )

        assert snapshot["action_batches"] == 4

        assert snapshot["applied_actions"] == 10

        print(

            "\nPYTHON CUSTOM ROUTING "

            "INTEGRATION TEST PASSED"
        )

    finally:

        simulator.stop()


if __name__ == "__main__":

    main()