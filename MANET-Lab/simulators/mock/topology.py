from math import dist

from core.models.node import NodeConfig


class TopologyEngine:

    def __init__(
        self,
        nodes: list[NodeConfig],
        communication_range_m: float = 200.0
    ):
        if communication_range_m <= 0:
            raise ValueError("Range must be positive")

        self.nodes = {
            node.node_id: node
            for node in nodes
            if node.enabled
        }

        self.communication_range_m = (
            communication_range_m
        )

    def get_distance(self, node_a, node_b):

        a = self.nodes[node_a].position
        b = self.nodes[node_b].position

        return dist(
            (a.x, a.y, a.z),
            (b.x, b.y, b.z)
        )

    def get_neighbors(self, node_id):

        return sorted([
            other_id
            for other_id in self.nodes
            if other_id != node_id
            and self.get_distance(node_id, other_id)
            <= self.communication_range_m
        ])

    def get_links(self):

        return [
            (node_id, neighbor_id)
            for node_id in self.nodes
            for neighbor_id in self.get_neighbors(node_id)
            if node_id < neighbor_id
        ]

    def get_prr(self, node_a, node_b):

        distance = self.get_distance(node_a, node_b)

        if distance > self.communication_range_m:
            return 0.0

        return 1.0 - (
            0.5 * distance
            / self.communication_range_m
        )