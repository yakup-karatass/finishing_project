from pydantic import (
    BaseModel,
    Field,
    model_validator
)

from core.models.node import NodeConfig, NodeRole
from core.models.attack import AttackConfig, AttackType
from core.models.mobility import MobilityConfig
from core.models.network import NetworkConfig
from core.models.traffic import TrafficConfig
from core.models.simulation import SimulationConfig


class ScenarioConfig(BaseModel):

    schema_version: str = "1.0"

    name: str = Field(min_length=1)

    description: str = ""

    nodes: list[NodeConfig] = Field(
        min_length=2
    )

    attack: AttackConfig = Field(
        default_factory=AttackConfig
    )

    mobility: MobilityConfig = Field(
        default_factory=MobilityConfig
    )

    network: NetworkConfig = Field(
        default_factory=NetworkConfig
    )

    traffic: TrafficConfig = Field(
        default_factory=TrafficConfig
    )

    simulation: SimulationConfig = Field(
        default_factory=SimulationConfig
    )

    @property
    def node_count(self):
        return len(self.nodes)

    @property
    def malicious_count(self):
        return len(self.attack.malicious_node_ids)

    @model_validator(mode="after")
    def validate_scenario(self):

        node_ids = [
            node.node_id for node in self.nodes
        ]

        if len(node_ids) != len(set(node_ids)):
            raise ValueError("Duplicate node IDs")

        valid_ids = set(node_ids)

        enabled_ids = {
            node.node_id
            for node in self.nodes
            if node.enabled
        }

        malicious_ids = set(
            self.attack.malicious_node_ids
        )

        # Validate malicious nodes
        if not malicious_ids.issubset(enabled_ids):
            raise ValueError(
                "Invalid or disabled malicious node IDs"
            )

        role_malicious_ids = {
            node.node_id
            for node in self.nodes
            if node.role == NodeRole.MALICIOUS
        }

        if malicious_ids != role_malicious_ids:
            raise ValueError(
                "Malicious roles and attack IDs must match"
            )

        if self.attack.attack_type == AttackType.NONE:
            if malicious_ids:
                raise ValueError(
                    "Attack type NONE cannot have attackers"
                )
        elif not malicious_ids:
            raise ValueError(
                "Attack requires at least one malicious node"
            )

        # Validate traffic flows
        for flow in self.traffic.flows:

            if flow.source_id not in enabled_ids:
                raise ValueError("Invalid traffic source")

            if flow.destination_id not in enabled_ids:
                raise ValueError(
                    "Invalid traffic destination"
                )

            if (
                flow.source_id in malicious_ids
                or flow.destination_id in malicious_ids
            ):
                raise ValueError(
                    "Initial scenarios require honest endpoints"
                )

            if flow.start_time_s >= self.simulation.duration_s:
                raise ValueError(
                    "Traffic starts after simulation ends"
                )

            if flow.end_time_s is not None:
                if flow.end_time_s > self.simulation.duration_s:
                    raise ValueError(
                        "Traffic ends after simulation ends"
                    )

        # Validate node positions
        for node in self.nodes:

            if not (
                0 <= node.position.x
                <= self.mobility.area_width_m
            ):
                raise ValueError(
                    f"Node {node.node_id}: invalid X position"
                )

            if not (
                0 <= node.position.y
                <= self.mobility.area_height_m
            ):
                raise ValueError(
                    f"Node {node.node_id}: invalid Y position"
                )

        # Validate attack interval
        if self.attack.attack_type != AttackType.NONE:

            if self.attack.start_time_s >= self.simulation.duration_s:
                raise ValueError(
                    "Attack starts after simulation ends"
                )

            if self.attack.end_time_s is not None:
                if self.attack.end_time_s > self.simulation.duration_s:
                    raise ValueError(
                        "Attack ends after simulation ends"
                    )

        return self