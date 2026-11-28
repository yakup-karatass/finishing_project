"""Optional fixed-width local feature encoding for an external policy."""

from dataclasses import dataclass
from math import isfinite

from core.models.observation import NodeObservation
from core.models.routing_space import RoutingActionSpace


LOCAL_FEATURES = ("queue", "speed", "energy", "neighbor_count", "tx_power")
NEIGHBOR_FEATURES = (
    "etx", "sinr", "rssi", "incoming_prr", "outgoing_prr", "queue",
    "trust", "trust_confidence", "stability", "stability_confidence",
    "age", "is_destination", "is_previous_hop", "advertised_hops", "route_progress",
)


@dataclass(frozen=True)
class EncodedObservation:
    action_space: RoutingActionSpace
    local_values: tuple[float, ...]
    local_present: tuple[bool, ...]
    neighbor_values: tuple[tuple[float, ...], ...]
    neighbor_present: tuple[tuple[bool, ...], ...]


def _encode(fields):
    values, present = [], []
    for value, minimum, maximum in fields:
        valid = value is not None and isfinite(value)
        values.append(max(0.0, min(1.0, (value - minimum) / (maximum - minimum)))
                      if valid else 0.0)
        present.append(valid)
    return tuple(values), tuple(present)


def encode_observation(
    observation: NodeObservation,
    simulator_id: str,
    max_neighbors: int | None = None,
    *,
    queue_capacity: int | None = None,
    speed_scale_mps: float = 10,
    energy_scale_j: float = 100,
) -> EncodedObservation:
    """Normalize local measurements and align neighbor rows with action slots."""
    reference_capacity = 100 if queue_capacity is None else queue_capacity
    local_capacity = reference_capacity
    if queue_capacity is None and observation.queue_capacity_packets is not None:
        local_capacity = observation.queue_capacity_packets
    if any(not isfinite(scale) or scale <= 0
           for scale in (reference_capacity, speed_scale_mps, energy_scale_j)):
        raise ValueError("Feature scales must be finite and positive")
    actions = RoutingActionSpace.from_observation(observation, simulator_id, max_neighbors)
    local_values, local_present = _encode((
        (observation.queue_length, 0, local_capacity),
        (observation.speed_mps, 0, speed_scale_mps),
        (observation.remaining_energy_j, 0, energy_scale_j),
        (len(observation.neighbors), 0, max(1, max_neighbors or 32)),
        (observation.tx_power_dbm, -30, 30),
    ))
    by_id = {neighbor.node_id: neighbor for neighbor in observation.neighbors}
    rows, present_rows = [], []
    for node_id in actions.next_hops:
        if node_id is None:
            rows.append((0.0,) * len(NEIGHBOR_FEATURES))
            present_rows.append((False,) * len(NEIGHBOR_FEATURES))
            continue
        n = by_id[node_id]
        values, present = _encode((
            (n.etx, 1, 16), (n.sinr_db, -10, 40), (n.rssi_dbm, -110, -30),
            (n.incoming_prr, 0, 1), (n.outgoing_prr, 0, 1),
            (n.queue_length, 0, reference_capacity),
            (n.trust_score, 0, 1), (n.trust_confidence, 0, 1),
            (n.link_stability, 0, 1), (n.link_stability_confidence, 0, 1),
            (n.age_s, 0, 3.5), (float(node_id == observation.destination_id), 0, 1),
            (float(node_id == observation.previous_next_hop)
             if observation.previous_next_hop is not None else None, 0, 1),
            (n.advertised_hops, 0, 15), (n.route_progress, -15, 15),
        ))
        rows.append(values)
        present_rows.append(present)
    return EncodedObservation(actions, local_values, local_present, tuple(rows), tuple(present_rows))
