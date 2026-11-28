from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    model_validator
)


class TransportProtocol(str, Enum):
    UDP = "udp"
    TCP = "tcp"


class TrafficPattern(str, Enum):
    CBR = "cbr"
    ON_OFF = "on_off"
    BURST = "burst"


class TrafficFlow(BaseModel):

    flow_id: int = Field(ge=0)

    source_id: int = Field(ge=0)

    destination_id: int = Field(ge=0)

    protocol: TransportProtocol = (
        TransportProtocol.UDP
    )

    pattern: TrafficPattern = (
        TrafficPattern.CBR
    )
    background_load: bool = False

    packet_size_bytes: int = Field(
        default=512,
        gt=0
    )

    data_rate_kbps: float = Field(
        default=100.0,
        gt=0
    )

    start_time_s: float = Field(
        default=1.0,
        ge=0
    )

    end_time_s: float | None = Field(
        default=None,
        ge=0
    )

    @model_validator(mode="after")
    def validate_flow(self):

        if self.background_load and (
            self.protocol != TransportProtocol.UDP
            or self.pattern != TrafficPattern.CBR
            or self.packet_size_bytes > 1400
        ):
            raise ValueError("Background load requires CBR UDP payloads of at most 1400 bytes")

        if self.source_id == self.destination_id:
            raise ValueError(
                "Source and destination cannot be the same"
            )

        if self.end_time_s is not None:
            if self.end_time_s <= self.start_time_s:
                raise ValueError(
                    "Invalid traffic time interval"
                )

        return self


class TrafficConfig(BaseModel):

    flows: list[TrafficFlow] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_flows(self):

        ids = [flow.flow_id for flow in self.flows]

        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate flow IDs")

        return self
