from pydantic import (
    BaseModel,
    Field,
    model_validator
)


class NeighborObservation(BaseModel):

    node_id: int = Field(ge=0)

    etx: float | None = Field(
        default=None,
        ge=1
    )

    ett_ms: float | None = Field(
        default=None,
        ge=0
    )

    sinr_db: float | None = None

    rssi_dbm: float | None = None

    noise_dbm: float | None = None

    ewma_rssi_dbm: float | None = None

    ewma_sinr_db: float | None = None

    prr: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    incoming_prr: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    outgoing_prr: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    rtt_ms: float | None = Field(
        default=None,
        ge=0
    )

    queue_length: int | None = Field(
        default=None,
        ge=0
    )

    trust_score: float | None = Field(
        default=None,
        ge=0,
        le=1
    )

    trust_confidence: float | None = Field(default=None, ge=0, le=1)
    forwarding_observation_age_s: float | None = Field(default=None, ge=0)
    forwarding_observation_count: int = Field(default=0, ge=0)

    link_stability: float | None = Field(default=None, ge=0, le=1)
    link_stability_confidence: float | None = Field(default=None, ge=0, le=1)
    link_stability_age_s: float | None = Field(default=None, ge=0)

    distance_m: float | None = Field(
        default=None,
        ge=0
    )

    route_progress: float | None = None
    advertised_hops: int | None = Field(default=None, ge=0)
    route_information_age_s: float | None = Field(default=None, ge=0)

    last_seen_s: float = Field(
        default=0.0,
        ge=0
    )

    age_s: float | None = Field(
        default=None,
        ge=0
    )

    signal_age_s: float | None = Field(
        default=None,
        ge=0
    )

    signal_samples: int = Field(
        default=0,
        ge=0
    )


class NodeObservation(BaseModel):

    simulation_time_s: float = Field(
        ge=0
    )

    node_id: int = Field(
        ge=0
    )

    destination_id: int = Field(
        ge=0
    )
    estimated_hops_to_destination: int | None = Field(default=None, ge=1)

    queue_length: int = Field(
        default=0,
        ge=0
    )
    queue_capacity_packets: int | None = Field(default=None, gt=0)

    speed_mps: float | None = Field(
        default=None,
        ge=0
    )

    remaining_energy_j: float | None = Field(
        default=None,
        ge=0
    )
    tx_power_dbm: float | None = Field(default=None, allow_inf_nan=False)

    previous_next_hop: int | None = Field(
        default=None,
        ge=0
    )

    neighbors: list[NeighborObservation] = Field(
        default_factory=list
    )


    @model_validator(mode="after")
    def validate_neighbors(self):

        ids = [

            neighbor.node_id

            for neighbor in self.neighbors
        ]

        if self.node_id in ids:

            raise ValueError(
                "Node cannot be its own neighbor"
            )

        if len(ids) != len(set(ids)):

            raise ValueError(
                "Duplicate neighbors"
            )

        return self


    @property
    def neighbor_count(self):

        return len(self.neighbors)
