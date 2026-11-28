from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    model_validator
)


class RoutingDecision(str, Enum):

    FORWARD = "forward"
    HOLD = "hold"
    DROP = "drop"
    DISCOVER = "discover"


class RoutingAction(BaseModel):

    node_id: int = Field(ge=0)

    destination_id: int = Field(ge=0)

    decision: RoutingDecision = (
        RoutingDecision.FORWARD
    )

    next_hop_id: int | None = Field(
        default=None,
        ge=0
    )

    @model_validator(mode="after")
    def validate_action(self):

        if self.decision == RoutingDecision.FORWARD:

            if self.next_hop_id is None:
                raise ValueError(
                    "Forward requires a next hop"
                )

            if self.next_hop_id == self.node_id:
                raise ValueError(
                    "Cannot forward to itself"
                )

        elif self.next_hop_id is not None:

            raise ValueError(
                "Only forward can have a next hop"
            )

        return self


class ResourceAction(BaseModel):

    node_id: int = Field(ge=0)

    tx_power_dbm: float | None = Field(default=None, allow_inf_nan=False)

    airtime_weight: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    queue_priority: int | None = Field(
        default=None,
        ge=0
    )


class AlgorithmAction(BaseModel):

    routing: RoutingAction

    resources: ResourceAction | None = None

    @model_validator(mode="after")
    def validate_resource_node(self):

        if self.resources is not None:

            if self.resources.node_id != self.routing.node_id:

                raise ValueError(
                    "Routing and resource node IDs must match"
                )

        return self
