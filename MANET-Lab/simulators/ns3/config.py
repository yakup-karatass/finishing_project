from enum import Enum

from pydantic import BaseModel, Field


class NS3RoutingProtocol(str, Enum):

    AODV = "aodv"

    OLSR = "olsr"


class NS3Config(BaseModel):

    protocol: NS3RoutingProtocol = (
        NS3RoutingProtocol.AODV
    )

    node_count: int = Field(
        default=6,
        ge=2,
        le=1000
    )

    duration_s: float = Field(
        default=30,
        gt=7
    )

    distance_m: float = Field(
        default=50,
        gt=0
    )

    communication_range_m: float = Field(
        default=75,
        gt=0
    )

    seed: int = Field(
        default=42,
        ge=1,
        le=2147483647
    )

    run: int = Field(
        default=1,
        ge=1
    )

    timeout_s: float = Field(
        default=120,
        gt=0
    )