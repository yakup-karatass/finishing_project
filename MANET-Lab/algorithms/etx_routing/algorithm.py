from core.interfaces.algorithm import BaseAlgorithm

from core.models.action import (
    RoutingDecision,
    RoutingAction,
    AlgorithmAction
)


class ETXRoutingAlgorithm(BaseAlgorithm):

    def __init__(self):

        self.simulator_id = "mock"

    @property
    def algorithm_id(self):

        return "etx_routing"

    @property
    def name(self):

        return "Greedy ETX Routing"

    def initialize(self, config):

        config = config or {}

        self.simulator_id = config.get(
            "simulator_id",
            "mock"
        )

    def reset(self):

        pass

    def no_route_action(self, observation):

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

    def forward_action(
        self,
        observation,
        next_hop_id
    ):

        return AlgorithmAction(

            routing=RoutingAction(

                node_id=observation.node_id,

                destination_id=observation.destination_id,

                decision=RoutingDecision.FORWARD,

                next_hop_id=next_hop_id
            )
        )

    def decide(self, observation):

        neighbors = observation.neighbors

        if not neighbors:

            return self.no_route_action(
                observation
            )

        # Prefer direct destination in ns-3.

        if self.simulator_id == "ns3":

            for neighbor in neighbors:

                if (
                    neighbor.node_id
                    == observation.destination_id
                ):

                    return self.forward_action(

                        observation,

                        neighbor.node_id
                    )

        # Keep only measured ETX values.

        candidates = [

            neighbor

            for neighbor in neighbors

            if neighbor.etx is not None
        ]

        if not candidates:

            return self.no_route_action(
                observation
            )

        # Lowest ETX.
        # Node ID provides deterministic tie-breaking.

        selected = min(

            candidates,

            key=lambda neighbor: (

                neighbor.etx,

                neighbor.node_id
            )
        )

        return self.forward_action(

            observation,

            selected.node_id
        )