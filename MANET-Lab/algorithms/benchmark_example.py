"""Minimal MANET-Lab plug-in example for checking the integration path."""

from core.interfaces.algorithm import BaseAlgorithm
from core.models.action import AlgorithmAction, RoutingAction, RoutingDecision
from core.models.observation import NodeObservation


class ExampleDirectAlgorithm(BaseAlgorithm):
    algorithm_id = "example_direct"
    name = "Example Direct Delivery"

    def initialize(self, config):
        self.simulator_id = config["simulator_id"]

    def reset(self):
        pass

    def decide(self, observation: NodeObservation) -> AlgorithmAction:
        destination = observation.destination_id
        direct = any(neighbor.node_id == destination for neighbor in observation.neighbors)
        if direct:
            decision = RoutingDecision.FORWARD
        elif self.simulator_id == "mock":
            decision = RoutingDecision.HOLD
        else:
            decision = RoutingDecision.DROP
        return AlgorithmAction(routing=RoutingAction(
            node_id=observation.node_id,
            destination_id=destination,
            decision=decision,
            next_hop_id=destination if direct else None,
        ))
