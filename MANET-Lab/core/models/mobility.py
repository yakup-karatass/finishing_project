from enum import Enum
from pydantic import BaseModel, Field, model_validator


class MobilityType(str, Enum):

    STATIC = "static"
    RANDOM_WAYPOINT = "random_waypoint"
    RANDOM_WALK = "random_walk"
    GAUSS_MARKOV = "gauss_markov"


class MobilityConfig(BaseModel):

    model: MobilityType = MobilityType.STATIC

    area_width_m: float = Field(
        default=500.0,
        gt=0
    )

    area_height_m: float = Field(
        default=500.0,
        gt=0
    )

    min_speed_mps: float = Field(
        default=0.0,
        ge=0
    )

    max_speed_mps: float = Field(
        default=5.0,
        ge=0
    )

    pause_time_s: float = Field(
        default=1.0,
        ge=0
    )

    @model_validator(mode="after")
    def validate_speed(self):

        if self.min_speed_mps > self.max_speed_mps:
            raise ValueError(
                "Minimum speed cannot exceed maximum speed"
            )

        return self