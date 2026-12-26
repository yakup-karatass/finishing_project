from enum import Enum
from typing import Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator


class AttackType(str, Enum):

    NONE = "none"
    BLACKHOLE = "blackhole"
    GRAYHOLE = "grayhole"
    FLOODING = "flooding"
    WORMHOLE = "wormhole"
    SYBIL = "sybil"
    # Extended ns-3 attack model (experiments/yayin/manet-security.h, KURT_SALDIRI=1 build)
    SINKHOLE = "sinkhole"
    ONOFF = "onoff"
    TAMPER = "tamper"
    FLOOD = "flood"
    JAM = "jam"
    MIXED = "mixed"


class AttackConfig(BaseModel):

    model_config = ConfigDict(allow_inf_nan=False)

    attack_type: AttackType = AttackType.NONE

    malicious_node_ids: list[Annotated[int, Field(ge=0, le=4294967295)]] = Field(
        default_factory=list
    )

    start_time_s: float = Field(
        default=0.0,
        ge=0
    )

    end_time_s: float | None = Field(
        default=None,
        ge=0
    )

    packet_drop_probability: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0
    )

    # None uses the simulation seed; independent per-node security streams.
    random_seed: int | None = Field(default=None, ge=1, le=2147483647)

    @model_validator(mode="after")
    def validate_attack(self):

        if self.end_time_s is not None:
            if self.end_time_s <= self.start_time_s:
                raise ValueError(
                    "Attack end time must be after start time"
                )

        if len(set(self.malicious_node_ids)) != len(
            self.malicious_node_ids
        ):
            raise ValueError("Duplicate malicious node IDs")

        return self