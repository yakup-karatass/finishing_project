from enum import Enum

from pydantic import BaseModel, Field


class SimulatorType(str, Enum):
    MOCK = "mock"
    NS3 = "ns3"
    OMNETPP = "omnetpp"
    CORE_EMANE = "core_emane"
    DOCKER = "docker"


class ExecutionMode(str, Enum):
    TRAINING = "training"
    EVALUATION = "evaluation"


class SimulationConfig(BaseModel):

    simulator: SimulatorType = (
        SimulatorType.MOCK
    )

    algorithm_id: str = "random_routing"

    mode: ExecutionMode = (
        ExecutionMode.EVALUATION
    )

    duration_s: float = Field(
        default=120.0,
        gt=0
    )

    decision_interval_s: float = Field(
        default=0.1,
        gt=0
    )

    metrics_interval_s: float = Field(
        default=1.0,
        gt=0
    )

    seed: int = Field(
        default=42,
        ge=0
    )

    repetitions: int = Field(
        default=1,
        ge=1
    )

    enable_visualization: bool = True

    enable_pcap: bool = False
