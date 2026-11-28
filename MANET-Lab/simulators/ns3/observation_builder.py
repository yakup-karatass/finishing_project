from core.models.observation import (
    NodeObservation,
    NeighborObservation
)
from math import isfinite
from simulators.ns3.forwarding_trust import ForwardingEvidence
from simulators.ns3.link_stability import estimate_link_stability


class NS3ObservationBuilder:

    SIGNAL_TIMEOUT_S = 3.5
    DESTINATION_ROUTE_TIMEOUT_S = 12.0
    MAX_DESTINATION_PATH_NODES = 16

    @classmethod
    def destination_view(cls, node_id, neighbors, advertisements, destination_id, now):
        routes = {}
        for neighbor in neighbors:
            for report in advertisements.get(neighbor.node_id, []):
                if report.get("destination_id") != destination_id:
                    continue
                path = report.get("path")
                origin = report.get("origin_time_s")
                if not isinstance(origin, (int, float)) or not isfinite(origin):
                    continue
                age = now - origin
                if not 0 <= age < cls.DESTINATION_ROUTE_TIMEOUT_S:
                    continue
                if not isinstance(path, list) or not 1 <= len(path) <= cls.MAX_DESTINATION_PATH_NODES:
                    continue
                if not all(isinstance(hop, int) and hop >= 0 for hop in path):
                    continue
                if (path[0] != neighbor.node_id or path[-1] != destination_id
                        or node_id in path or len(set(path)) != len(path)):
                    continue
                routes[neighbor.node_id] = (len(path) - 1, age)
                break
        if not routes:
            return None, neighbors
        distance = min(hops + 1 for hops, _ in routes.values())
        result = []
        for neighbor in neighbors:
            report = routes.get(neighbor.node_id)
            if report:
                hops, age = report
                neighbor = neighbor.model_copy(update={
                    "advertised_hops": hops, "route_progress": float(distance - hops),
                    "route_information_age_s": age,
                })
            result.append(neighbor)
        return distance, result


    @classmethod
    def build(
        cls,
        snapshot,
        destination_ids
    ):

        current_time = float(

            snapshot.get(
                "simulation_time_s",
                0.0
            )
        )

        nodes = {

            node["node_id"]: node

            for node in snapshot.get(
                "nodes",
                []
            )
        }

        tables = {

            table["node_id"]: table

            for table in snapshot.get(
                "neighbor_tables",
                []
            )
        }

        incoming_links = {}

        for link in snapshot.get(
            "link_quality",
            []
        ):

            key = (

                link["target"],

                link["source"]
            )

            incoming_links[key] = link


        evidence_by_link = {}
        for row in snapshot.get("forwarding_evidence", []):
            evidence = ForwardingEvidence.model_validate(row)
            evidence_by_link[evidence.observer_id, evidence.neighbor_id] = evidence

        observations = []


        for node_id, node in sorted(
            nodes.items()
        ):

            table = tables.get(

                node_id,

                node.get("discovery") or {}
            )

            neighbors = []
            advertisements = {}


            for entry in table.get(
                "neighbors",
                []
            ):

                if not entry.get(
                    "active",
                    True
                ):

                    continue

                neighbor_id = entry[
                    "node_id"
                ]

                if neighbor_id == node_id:

                    continue
                advertisements[neighbor_id] = entry.get("destination_routes", [])


                signal = incoming_links.get(

                    (
                        node_id,
                        neighbor_id
                    ),

                    {}
                )

                signal_age = signal.get(
                    "age_s"
                )

                signal_fresh = (

                    signal_age is not None

                    and

                    signal_age
                    <= cls.SIGNAL_TIMEOUT_S
                )

                incoming_prr = entry.get(
                    "incoming_prr"
                )

                outgoing_prr = entry.get(
                    "outgoing_prr"
                )

                stability = estimate_link_stability(entry, signal, current_time, cls.SIGNAL_TIMEOUT_S)
                evidence = evidence_by_link.get((node_id, neighbor_id))
                score, confidence = (
                    evidence.estimate(incoming_prr, entry.get("age_s"))
                    if evidence is not None else (None, None)
                )

                neighbor = NeighborObservation(

                    node_id=neighbor_id,

                    etx=entry.get("etx"),

                    prr=outgoing_prr,

                    incoming_prr=incoming_prr,

                    outgoing_prr=outgoing_prr,

                    rssi_dbm=(

                        signal.get("rssi_dbm")

                        if signal_fresh

                        else None
                    ),

                    noise_dbm=(

                        signal.get("noise_dbm")

                        if signal_fresh

                        else None
                    ),

                    sinr_db=(

                        signal.get("sinr_db")

                        if signal_fresh

                        else None
                    ),

                    ewma_rssi_dbm=(

                        signal.get("ewma_rssi_dbm")

                        if signal_fresh

                        else None
                    ),

                    ewma_sinr_db=(

                        signal.get("ewma_sinr_db")

                        if signal_fresh

                        else None
                    ),

                    signal_age_s=signal_age,

                    signal_samples=signal.get(
                        "samples",
                        0
                    ),

                    queue_length=entry.get(
                        "reported_queue_length"
                    ),

                    last_seen_s=entry.get(
                        "last_seen_s",
                        0.0
                    ),

                    age_s=entry.get(
                        "age_s"
                    ),

                    trust_score=score,
                    trust_confidence=confidence,
                    forwarding_observation_age_s=evidence.age_s if evidence else None,
                    forwarding_observation_count=(
                        evidence.overheard + evidence.unobserved if evidence else 0
                    ),
                    link_stability=stability.score if stability else None,
                    link_stability_confidence=stability.confidence if stability else None,
                    link_stability_age_s=stability.measurement_age_s if stability else None,

                    distance_m=None,

                    route_progress=None,

                    ett_ms=None,

                    rtt_ms=None
                )

                neighbors.append(neighbor)


            neighbors.sort(

                key=lambda neighbor:
                    neighbor.node_id
            )


            for destination_id in sorted(
                set(destination_ids)
            ):

                if node_id == destination_id:

                    continue

                queue = node.get(
                    "queue_length"
                )

                if queue is None:

                    raise ValueError(

                        f"MAC queue unavailable "
                        f"for node {node_id}"
                    )


                hops_to_destination, destination_neighbors = cls.destination_view(
                    node_id, neighbors, advertisements, destination_id, current_time
                )
                observation = NodeObservation(

                    simulation_time_s=current_time,

                    node_id=node_id,

                    destination_id=destination_id,

                    queue_length=queue,
                    queue_capacity_packets=(node.get("telemetry") or {}).get("queue_capacity_packets"),

                    speed_mps=node.get(
                        "speed_mps"
                    ),
                    remaining_energy_j=node.get("remaining_energy_j"),
                    tx_power_dbm=node.get("tx_power_dbm"),

                    estimated_hops_to_destination=hops_to_destination,
                    neighbors=destination_neighbors
                )

                observations.append(
                    observation
                )


        return observations
