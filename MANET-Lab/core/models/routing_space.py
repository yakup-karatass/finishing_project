"""Build a destination-specific action mask from the actor's local observation."""

from dataclasses import dataclass

from core.models.action import AlgorithmAction, RoutingAction, RoutingDecision
from core.models.observation import NodeObservation


@dataclass(frozen=True)
class RoutingActionSpace:
    node_id: int
    destination_id: int
    next_hops: tuple[int | None, ...]
    no_route: RoutingDecision

    @classmethod
    def from_observation(
        cls, observation: NodeObservation, simulator_id: str, max_neighbors: int | None = None,
    ) -> "RoutingActionSpace":
        if simulator_id == "ns3":
            fallback = RoutingDecision.DROP
        elif simulator_id == "mock":
            fallback = RoutingDecision.HOLD
        else:
            raise ValueError(f"Unknown external routing backend: {simulator_id}")
        if observation.node_id == observation.destination_id:
            raise ValueError("No routing decision is needed at the destination")
        discovered = sorted(neighbor.node_id for neighbor in observation.neighbors)
        capacity = len(discovered) if max_neighbors is None else max_neighbors
        if capacity < len(discovered):
            raise ValueError("Neighbor capacity is smaller than the observed neighbor set")
        hops = tuple(discovered) + (None,) * (capacity - len(discovered))
        return cls(observation.node_id, observation.destination_id, hops, fallback)

    @property
    def mask(self) -> tuple[bool, ...]:
        """Neighbor slots followed by one backend-supported no-route action."""
        return (*[hop is not None for hop in self.next_hops], True)

    def action(self, index: int) -> AlgorithmAction:
        if not 0 <= index < len(self.mask) or not self.mask[index]:
            raise ValueError(f"Masked or out-of-range action index: {index}")
        fallback = index == len(self.next_hops)
        return AlgorithmAction(routing=RoutingAction(
            node_id=self.node_id, destination_id=self.destination_id,
            decision=self.no_route if fallback else RoutingDecision.FORWARD,
            next_hop_id=None if fallback else self.next_hops[index],
        ))
