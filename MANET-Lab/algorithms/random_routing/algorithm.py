import random

from core.interfaces.algorithm import BaseAlgorithm

from core.models.action import (
    RoutingDecision,
    RoutingAction,
    AlgorithmAction
)


class RandomRoutingAlgorithm(BaseAlgorithm):

    def __init__(self):

        self.seed = 42

        self.rng = random.Random(
            self.seed
        )

        self.simulator_id = "mock"

    @property
    def algorithm_id(self):

        return "random_routing"

    @property
    def name(self):

        return "Random Routing"

    def initialize(self, config):

        config = config or {}

        self.seed = int(
            config.get("seed", 42)
        )

        self.simulator_id = config.get(
            "simulator_id",
            "mock"
        )

        self.rng = random.Random(
            self.seed
        )

    def reset(self):

        self.rng.seed(
            self.seed
        )

    def decide(self, observation):

        neighbors = sorted(

            observation.neighbors,

            key=lambda neighbor: neighbor.node_id
        )

        # No available neighbors.

        if not neighbors:

            decision = (

                RoutingDecision.DROP

                if self.simulator_id == "ns3"

                else RoutingDecision.HOLD
            )

            return AlgorithmAction(

                routing=RoutingAction(

                    node_id=observation.node_id,

                    destination_id=observation.destination_id,

                    decision=decision
                )
            )

        # Direct destination delivery.

        if self.simulator_id == "ns3":

            for neighbor in neighbors:

                if (
                    neighbor.node_id
                    == observation.destination_id
                ):

                    return AlgorithmAction(

                        routing=RoutingAction(

                            node_id=observation.node_id,

                            destination_id=observation.destination_id,

                            decision=RoutingDecision.FORWARD,

                            next_hop_id=neighbor.node_id
                        )
                    )

        # Random next-hop selection.

        selected = self.rng.choice(
            neighbors
        )

        return AlgorithmAction(

            routing=RoutingAction(

                node_id=observation.node_id,

                destination_id=observation.destination_id,

                decision=RoutingDecision.FORWARD,

                next_hop_id=selected.node_id
            )
        )