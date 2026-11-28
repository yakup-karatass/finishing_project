import math
import argparse

from core.models.scenario import ScenarioConfig

from core.services.algorithm_factory import (
    AlgorithmFactory
)

from core.services.experiment_controller import (
    ExperimentController
)

from simulators.ns3.simulator import NS3Simulator

from run_ns3_custom_routing import (
    create_custom_scenario,
    forward
)


MOBILITY_MODELS = [

    "static",

    "random_waypoint",

    "random_walk",

    "gauss_markov"
]

ALGORITHMS = [

    "aodv",

    "olsr",

    "random_routing",

    "etx_routing"
]


def create_mobility_scenario(
    model,
    algorithm_id,
    duration=60.0
):

    base = create_custom_scenario()

    data = base.model_dump(
        mode="json"
    )

    data["name"] = (
        f"Mobility - {model} - {algorithm_id}"
    )

    positions = [

        (50, 100),

        (100, 150),

        (100, 50),

        (150, 100)
    ]

    for node, position in zip(
        data["nodes"],
        positions
    ):

        node["position"] = {

            "x": position[0],

            "y": position[1],

            "z": 0.0
        }

    data["mobility"].update({

        "model": model,

        "area_width_m": 200.0,

        "area_height_m": 200.0,

        "min_speed_mps": 3.0,

        "max_speed_mps": 8.0,

        "pause_time_s": 1.0
    })

    data["simulation"].update({

        "algorithm_id": algorithm_id,

        "duration_s": duration,

        "decision_interval_s": 0.1,

        "metrics_interval_s": 1.0,

        "seed": 42
    })

    for flow in data["traffic"]["flows"]:

        flow["start_time_s"] = 5.0

        flow["end_time_s"] = (
            duration - 1.0
        )

    return ScenarioConfig.model_validate(data)


# =============================================
# MOBILITY TRACKER
# =============================================

class MobilityTracker:

    def __init__(self, scenario):

        self.model = (
            scenario.mobility.model.value
        )

        self.width = (
            scenario.mobility.area_width_m
        )

        self.height = (
            scenario.mobility.area_height_m
        )

        self.max_speed = (
            scenario.mobility.max_speed_mps
        )

        self.initial_positions = {

            node.node_id: (

                node.position.x,

                node.position.y,

                node.position.z
            )

            for node in scenario.nodes

            if node.enabled
        }

        self.previous_positions = dict(
            self.initial_positions
        )

        self.distances = {

            node_id: 0.0

            for node_id in self.initial_positions
        }

        self.previous_neighbors = None

        self.neighbor_changes = 0

        self.neighbors_added = 0

        self.neighbors_removed = 0

        self.max_observed_speed = 0.0

        self.samples = 0

        self.last_print_time = -10.0

        self.observation_samples = 0

        self.signal_samples = 0

        self.etx_samples = 0
        self.stability_samples = 0

        self.stale_route_samples = 0

    @staticmethod
    def get_active_neighbor_links(snapshot):

        return {

            (

                table["node_id"],

                neighbor["node_id"]
            )

            for table in snapshot.get(
                "neighbor_tables",
                []
            )

            for neighbor in table.get(
                "neighbors",
                []
            )

            if neighbor["active"]
        }

    def update(self, simulator):

        snapshot = simulator.get_snapshot()

        metrics = simulator.get_metrics()

        self.samples += 1

        now = metrics.simulation_time_s

        node_map = {

            node["node_id"]: node

            for node in snapshot["nodes"]
        }

        for node_id, node in node_map.items():

            position = (

                node["x"],

                node["y"],

                node.get("z", 0.0)
            )

            speed = node["speed_mps"]

            velocity = (

                node["velocity_x"],

                node["velocity_y"],

                node["velocity_z"]
            )

            assert all(

                math.isfinite(value)

                for value in position + velocity
            )

            assert (

                -1e-5 <= position[0]

                <= self.width + 1e-5
            )

            assert (

                -1e-5 <= position[1]

                <= self.height + 1e-5
            )

            assert abs(position[2]) <= 1e-5

            assert math.isfinite(speed)

            assert speed >= 0

            assert speed <= self.max_speed + 1e-5

            assert math.isclose(

                speed,

                math.sqrt(

                    sum(value ** 2 for value in velocity)
                ),

                abs_tol=1e-5
            )

            self.max_observed_speed = max(

                self.max_observed_speed,

                speed
            )

            previous = (
                self.previous_positions[node_id]
            )

            self.distances[node_id] += math.dist(

                previous,

                position
            )

            self.previous_positions[node_id] = (
                position
            )

        # Track directed HELLO neighbor links.

        neighbors = self.get_active_neighbor_links(
            snapshot
        )

        if self.previous_neighbors is not None:

            if neighbors != self.previous_neighbors:

                self.neighbor_changes += 1

                self.neighbors_added += len(

                    neighbors

                    - self.previous_neighbors
                )

                self.neighbors_removed += len(

                    self.previous_neighbors

                    - neighbors
                )

        self.previous_neighbors = neighbors

        # A route can be briefly stale between
        # maintenance events.

        for table in simulator.get_routing_tables():

            for route in table["routes"]:

                link = (

                    table["node_id"],

                    route["next_hop_id"]
                )

                if link not in neighbors:

                    self.stale_route_samples += 1

        # Validate local observations.

        forwarding_evidence = {
            (row["observer_id"], row["neighbor_id"]): row
            for row in snapshot.get("forwarding_evidence", [])
        }
        observations = (
            simulator.get_local_observations()
        )

        self.observation_samples += len(
            observations
        )

        for observation in observations:

            node = node_map[observation.node_id]

            assert math.isclose(

                observation.speed_mps,

                node["speed_mps"],

                abs_tol=1e-5
            )

            for neighbor in observation.neighbors:

                assert (

                    observation.node_id,

                    neighbor.node_id

                ) in neighbors

                if neighbor.rssi_dbm is not None:

                    assert math.isfinite(
                        neighbor.rssi_dbm
                    )

                    self.signal_samples += 1

                if neighbor.etx is not None:

                    assert neighbor.etx >= 1.0

                    self.etx_samples += 1

                # Prevent simulator ground truth
                # from entering local observations.

                assert neighbor.distance_m is None

                if neighbor.link_stability is None:
                    assert neighbor.link_stability_confidence is None
                    assert neighbor.link_stability_age_s is None
                else:
                    assert neighbor.incoming_prr is not None
                    assert 0 <= neighbor.link_stability <= 1
                    assert 0 < neighbor.link_stability_confidence <= 1
                    assert neighbor.age_s <= neighbor.link_stability_age_s < 3.5
                    self.stability_samples += 1

                evidence = forwarding_evidence.get((observation.node_id, neighbor.node_id))
                if evidence is None:
                    assert neighbor.trust_score is None
                    assert neighbor.trust_confidence is None
                    assert neighbor.forwarding_observation_count == 0
                    assert neighbor.forwarding_observation_age_s is None
                else:
                    completed = evidence["overheard"] + evidence["unobserved"]
                    assert neighbor.forwarding_observation_count == completed
                    assert neighbor.forwarding_observation_age_s == evidence["age_s"]
                    assert 0 <= neighbor.trust_confidence <= 1
                    if neighbor.trust_score is not None:
                        assert completed >= 3
                        assert 0 <= neighbor.trust_score <= 1

        # Periodic console output.

        if now >= self.last_print_time + 10.0 - 1e-8:

            self.last_print_time = now

            topology = (
                simulator.get_topology_statistics()
            )

            print(

                f"\nt={now:.1f}s"

                f" | Geometric links: "

                f"{topology['geometric_link_count']}"

                f" | HELLO links: {len(neighbors)}"

                f" | Expired routes: "

                f"{topology['expired_routes']}"
            )

            for node_id, node in sorted(
                node_map.items()
            ):

                print(

                    f"  N{node_id}: "

                    f"x={node['x']:.2f}, "

                    f"y={node['y']:.2f}, "

                    f"v={node['speed_mps']:.2f} m/s"
                )

            print(

                f"  Sent: {metrics.packets_sent}"

                f" | Received: {metrics.packets_received}"
            )

        return True


# =============================================
# SINGLE EXPERIMENT
# =============================================

def run_experiment(
    model,
    algorithm_id
):

    scenario = create_mobility_scenario(

        model,

        algorithm_id
    )

    simulator = NS3Simulator(

        communication_range_m=80.0,

        discovery_enabled=True
    )

    algorithm = AlgorithmFactory.create(
        algorithm_id
    )

    controller = ExperimentController(

        simulator=simulator,

        algorithm=algorithm
    )

    tracker = MobilityTracker(scenario)

    print(

        "\n========================================"

        f"\nMOBILITY: {model}"

        f"\nALGORITHM: {algorithm.name}"

        "\n========================================"
    )

    final_metrics = controller.run(

        scenario,

        algorithm_config={

            "seed": 42
        },

        on_step=tracker.update
    )

    topology = simulator.get_topology_statistics()

    mobility = simulator.get_mobility_configuration()

    assert mobility["model"] == model

    assert abs(

        final_metrics.simulation_time_s

        - scenario.simulation.duration_s

    ) < 1e-6

    assert final_metrics.packets_sent > 0

    assert (

        0 <= final_metrics.packets_received

        <= final_metrics.packets_sent
    )

    assert tracker.observation_samples > 0

    if model == "static":
        assert tracker.stability_samples > 0, "Static link provided no stability estimates"

        assert all(

            distance <= 1e-5

            for distance in tracker.distances.values()
        )

        assert topology["topology_changes"] == 0

        print(
            "[PASS] Static nodes remained stationary"
        )

    else:

        assert all(

            distance > 1e-5

            for distance in tracker.distances.values()
        )

        assert tracker.max_observed_speed > 0

        print(
            "[PASS] All dynamic nodes moved"
        )

    print(f"Valid link stability samples: {tracker.stability_samples}")

    if not algorithm.is_native:

        snapshot = simulator.get_snapshot()

        assert snapshot["applied_actions"] > 0

        assert snapshot["action_batches"] > 0

        app_stats = (
            simulator.get_application_statistics()
        )

        assert (

            app_stats["attempted_packets"]

            ==

            app_stats["accepted_packets"]

            +

            app_stats["rejected_packets"]
        )

        print(
            "[PASS] External routing actions applied"
        )

    print(
        "[PASS] Local observations are consistent"
    )

    print(
        "[PASS] Position, velocity and area validation"
    )

    print("\nFINAL MOBILITY RESULTS")

    for node_id, distance in sorted(
        tracker.distances.items()
    ):

        print(

            f"N{node_id} sampled distance: "

            f"{distance:.2f} m"
        )

    print(

        "Maximum speed:",

        tracker.max_observed_speed
    )

    print(

        "Geometric topology changes:",

        topology["topology_changes"]
    )

    print(

        "Geometric links added:",

        topology["links_added"]
    )

    print(

        "Geometric links removed:",

        topology["links_removed"]
    )

    print(

        "HELLO neighbor changes:",

        tracker.neighbor_changes
    )

    print(

        "HELLO directed links added:",

        tracker.neighbors_added
    )

    print(

        "HELLO directed links removed:",

        tracker.neighbors_removed
    )

    print(

        "Expired routes:",

        topology["expired_routes"]
    )

    print(

        "Sampled stale route entries:",

        tracker.stale_route_samples
    )

    print(

        "Valid RSSI observation samples:",

        tracker.signal_samples
    )

    print(

        "Valid ETX observation samples:",

        tracker.etx_samples
    )

    print("Sent:", final_metrics.packets_sent)

    print("Received:", final_metrics.packets_received)

    print("Dropped:", final_metrics.packets_dropped)

    print("PDR:", final_metrics.pdr_percent)

    print("Goodput:", final_metrics.goodput_kbps)

    print("Delay:", final_metrics.average_delay_ms)

    print(

        f"\n[PASS] {model} / {algorithm_id}"
    )

    return {

        "model": model,

        "algorithm": algorithm_id,

        "distance": sum(
            tracker.distances.values()
        ),

        "topology_changes":

            topology["topology_changes"],

        "neighbor_changes":

            tracker.neighbor_changes,

        "expired_routes":

            topology["expired_routes"],

        "pdr":

            final_metrics.pdr_percent
    }


# =============================================
# ROUTE EXPIRATION INTEGRATION TEST
# =============================================

def test_route_expiration():

    scenario = create_mobility_scenario(

        model="random_waypoint",

        algorithm_id="custom",

        duration=120.0
    )

    simulator = NS3Simulator(

        communication_range_m=80.0,

        discovery_enabled=True
    )

    simulator.configure(scenario)

    installed_routes = 0

    try:

        simulator.start()

        print(

            "\n========================================"

            "\nROUTE EXPIRATION TEST"

            "\n========================================"
        )

        while not simulator.is_finished():

            snapshot = simulator.get_snapshot()

            routes = {

                (

                    table["node_id"],

                    route["destination_id"]
                )

                for table in simulator.get_routing_tables()

                for route in table["routes"]
            }

            topology = (
                simulator.get_topology_statistics()
            )

            if topology["expired_routes"] > 0:

                print(

                    "[PASS] Inactive neighbor route "

                    "automatically removed"
                )

                print(

                    "Time:",

                    simulator.current_time_s
                )

                print(

                    "Installed routes:",

                    installed_routes
                )

                print(

                    "Expired routes:",

                    topology["expired_routes"]
                )

                return True

            actions = []

            # Install routes only when absent.
            # Existing routes are deliberately not refreshed
            # or replaced by an algorithm.

            for observation in simulator.get_observations():

                key = (

                    observation.node_id,

                    observation.destination_id
                )

                if key in routes:

                    continue

                if not observation.neighbors:

                    continue

                neighbor = min(

                    observation.neighbors,

                    key=lambda item: item.node_id
                )

                actions.append(

                    forward(

                        observation.node_id,

                        observation.destination_id,

                        neighbor.node_id
                    )
                )

            if actions:

                simulator.apply_actions(
                    actions
                )

                installed_routes += len(actions)

            remaining = (

                scenario.simulation.duration_s

                - simulator.current_time_s
            )

            if remaining < 1e-6:

                break

            simulator.advance(

                min(0.2, remaining)
            )

        # Check final snapshot as well.

        if (
            simulator.get_topology_statistics()[
                "expired_routes"
            ] > 0
        ):

            print(
                "[PASS] Route expiration observed"
            )

            return True

        print(

            "[INCONCLUSIVE] No installed route "

            "expired during this mobility run"
        )

        return False

    finally:

        simulator.stop()


# =============================================
# MAIN
# =============================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--model",

        choices=["all"] + MOBILITY_MODELS,

        default="all"
    )

    parser.add_argument(

        "--algorithm",

        choices=["all"] + ALGORITHMS,

        default="random_routing"
    )

    parser.add_argument(

        "--skip-expiration",

        action="store_true"
    )

    args = parser.parse_args()

    models = (

        MOBILITY_MODELS

        if args.model == "all"

        else [args.model]
    )

    algorithms = (

        ALGORITHMS

        if args.algorithm == "all"

        else [args.algorithm]
    )

    results = []

    for model in models:

        for algorithm_id in algorithms:

            results.append(

                run_experiment(

                    model,

                    algorithm_id
                )
            )

    print(

        "\n========================================"

        "\nMOBILITY INTEGRATION SUMMARY"

        "\n========================================"
    )

    for result in results:

        print(

            f"{result['model']:<18}"

            f"{result['algorithm']:<18}"

            f" Distance={result['distance']:.2f}"

            f" Topology={result['topology_changes']}"

            f" Neighbors={result['neighbor_changes']}"

            f" Expired={result['expired_routes']}"

            f" PDR={result['pdr']}"
        )

    expiration_passed = None

    if not args.skip_expiration:

        expiration_passed = test_route_expiration()

    if expiration_passed is False:

        print(

            "\nMOBILITY INTEGRATION PASSED; "

            "ROUTE EXPIRATION NOT YET VERIFIED"
        )

    elif expiration_passed is None:

        print(

            "\nMOBILITY INTEGRATION PASSED; "

            "ROUTE EXPIRATION TEST SKIPPED"
        )

    else:

        print(

            "\nALL MOBILITY "

            "INTEGRATION TESTS PASSED"
        )


if __name__ == "__main__":

    main()
