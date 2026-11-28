from pydantic import BaseModel, Field


class SimulationMetrics(BaseModel):

    simulation_time_s: float = Field(ge=0)

    packets_sent: int = Field(
        default=0,
        ge=0
    )

    packets_received: int = Field(
        default=0,
        ge=0
    )

    packets_dropped: int = Field(
        default=0,
        ge=0
    )

    # None means this adapter does not provide verified packet accounting.
    packets_pending: int | None = Field(default=None, ge=0)
    route_trace_packets: int | None = Field(default=None, ge=0)
    route_loop_packets: int | None = Field(default=None, ge=0)
    ttl_drop_packets: int | None = Field(default=None, ge=0)
    energy_consumed_j: float | None = Field(default=None, ge=0)
    energy_per_delivered_bit_j: float | None = Field(default=None, ge=0)
    background_packets_sent: int | None = Field(default=None, ge=0)
    background_packets_received: int | None = Field(default=None, ge=0)
    background_packets_dropped: int | None = Field(default=None, ge=0)
    background_packets_pending: int | None = Field(default=None, ge=0)
    background_received_payload_bytes: int | None = Field(default=None, ge=0)
    mac_queue_failed_enqueue_reports: int | None = Field(default=None, ge=0)
    mac_queue_expired_reports: int | None = Field(default=None, ge=0)
    mac_queue_peak_packets: int | None = Field(default=None, ge=0)

    received_payload_bytes: int = Field(
        default=0,
        ge=0
    )

    average_delay_ms: float | None = Field(
        default=None,
        ge=0
    )

    jitter_ms: float | None = Field(
        default=None,
        ge=0
    )

    routing_packets: int = Field(
        default=0,
        ge=0
    )

    average_hop_count: float | None = Field(
        default=None,
        ge=0
    )

    cpu_usage_percent: float | None = Field(
        default=None,
        ge=0
    )

    memory_usage_mb: float | None = Field(
        default=None,
        ge=0
    )

    @property
    def pdr(self) -> float | None:

        if self.packets_sent == 0:
            return None

        return (
            self.packets_received
            / self.packets_sent
        )

    @property
    def pdr_percent(self) -> float | None:

        if self.pdr is None:
            return None

        return self.pdr * 100

    @property
    def goodput_kbps(self) -> float | None:

        if self.simulation_time_s == 0:
            return None

        return (
            self.received_payload_bytes * 8
            / self.simulation_time_s
            / 1000
        )

    @property
    def routing_overhead(self) -> float | None:

        if self.packets_received == 0:
            return None

        return (
            self.routing_packets
            / self.packets_received
        )
