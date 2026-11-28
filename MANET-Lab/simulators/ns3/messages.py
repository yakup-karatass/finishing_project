from enum import Enum

from pydantic import (
    BaseModel,
    Field,
    model_validator
)


class MessageType(str, Enum):

    INIT = "INIT"

    READY = "READY"

    STEP = "STEP"

    STATE = "STATE"

    ACTION = "ACTION"

    ACTION_ACK = "ACTION_ACK"

    STOP = "STOP"

    FINISHED = "FINISHED"

    ERROR = "ERROR"


# =================================================
# GENERIC IPC MESSAGE
# =================================================

class IPCMessage(BaseModel):

    type: MessageType

    payload: dict = Field(
        default_factory=dict
    )

    def encode(self) -> bytes:

        return (

            self.model_dump_json()

            + "\n"

        ).encode("utf-8")

    @classmethod
    def decode(cls, data):

        return cls.model_validate_json(
            data.strip()
        )


# =================================================
# INITIALIZATION
# =================================================

class InitPayload(BaseModel):

    duration_s: float = Field(

        gt=0,

        le=3600
    )

    scenario: dict | None = None


# =================================================
# SIMULATION STEP
# =================================================

class StepPayload(BaseModel):

    delta_time_s: float = Field(

        ge=1e-6,

        le=10
    )


# =================================================
# SIMULATION STATE
# =================================================

class StatePayload(BaseModel):

    simulation_time_s: float = Field(
        ge=0
    )

    events_processed: int = Field(

        default=0,

        ge=0
    )

    finished: bool = False

    metrics: dict = Field(
        default_factory=dict
    )

    snapshot: dict = Field(
        default_factory=dict
    )


# =================================================
# SINGLE ROUTING COMMAND
# =================================================

class RoutingCommand(BaseModel):

    node_id: int = Field(

        ge=0,

        le=4294967295
    )

    destination_id: int = Field(

        ge=0,

        le=4294967295
    )

    decision: str
    tx_power_dbm: float | None = Field(default=None, allow_inf_nan=False)

    next_hop_id: int | None = Field(

        default=None,

        ge=0,

        le=4294967295
    )

    @model_validator(mode="after")
    def validate_command(self):

        if self.node_id == self.destination_id:

            raise ValueError(

                "Destination cannot act "

                "as a forwarding node for itself"
            )

        if self.decision not in {

            "forward",

            "drop"
        }:

            raise ValueError(

                "Only FORWARD and DROP "

                "are currently supported"
            )

        if self.decision == "forward":

            if self.next_hop_id is None:

                raise ValueError(
                    "FORWARD requires next hop"
                )

            if self.next_hop_id == self.node_id:

                raise ValueError(
                    "Self next-hop is invalid"
                )

        elif self.next_hop_id is not None:

            raise ValueError(
                "DROP cannot contain next hop"
            )

        return self


# =================================================
# ACTION PAYLOAD
# =================================================

class ActionPayload(BaseModel):

    actions: list[RoutingCommand] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def validate_unique_actions(self):

        keys = [

            (

                action.node_id,

                action.destination_id
            )

            for action in self.actions
        ]

        if len(keys) != len(set(keys)):

            raise ValueError(
                "Duplicate routing actions"
            )

        return self


# =================================================
# ACTION ACKNOWLEDGEMENT
# =================================================

class ActionAckPayload(BaseModel):

    applied_count: int = Field(
        ge=0
    )

    total_applied_actions: int = Field(
        ge=0
    )

    action_batches: int = Field(
        ge=0
    )

    simulation_time_s: float = Field(
        ge=0
    )

    routing_tables: list[dict] = Field(
        default_factory=list
    )
    applied_tx_power: dict[int, float] = Field(default_factory=dict)
