from enum import Enum
from pydantic import BaseModel, Field


class NodeRole(str, Enum):
    NORMAL = "normal"
    SOURCE = "source"
    DESTINATION = "destination"
    MALICIOUS = "malicious"


class Position(BaseModel):
    x: float = 0.0
    y: float = 0.0
    z: float = 0.0


class NodeConfig(BaseModel):

    node_id: int = Field(ge=0)

    role: NodeRole = NodeRole.NORMAL

    position: Position = Field(
        default_factory=Position
    )

    speed_mps: float = Field(
        default=0.0,
        ge=0
    )

    tx_power_dbm: float = 20.0

    enabled: bool = True