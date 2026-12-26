"""Evaluation-only counters; these models are never actor observations."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class SecurityCounters(BaseModel):
    eligible_packets: int = Field(default=0, ge=0)
    dropped_packets: int = Field(default=0, ge=0)
    passed_packets: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.eligible_packets != self.dropped_packets + self.passed_packets:
            raise ValueError("Eligible receptions must equal dropped plus passed")
        return self


class NodeSecurityStatistics(SecurityCounters):
    node_id: int = Field(ge=0)
    active: bool


class SecurityStatistics(SecurityCounters):
    model_config = ConfigDict(allow_inf_nan=False)
    model: Literal["forwarding_only", "extended"] = "forwarding_only"
    attack_type: Literal["none", "blackhole", "grayhole", "sinkhole", "onoff", "tamper", "flood", "jam", "mixed"]
    active: bool
    start_time_s: float = Field(ge=0)
    end_time_s: float = Field(gt=0)
    effective_drop_probability: float = Field(ge=0, le=1)
    random_seed: int = Field(ge=1, le=2147483647)
    observed_drop_ratio: float | None = Field(default=None, ge=0, le=1)
    nodes: list[NodeSecurityStatistics] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_totals(self):
        if len({node.node_id for node in self.nodes}) != len(self.nodes):
            raise ValueError("Duplicate security telemetry node")
        for key in ("eligible_packets", "dropped_packets", "passed_packets"):
            if getattr(self, key) != sum(getattr(node, key) for node in self.nodes):
                raise ValueError(f"Security total does not match nodes: {key}")
        expected = self.dropped_packets / self.eligible_packets if self.eligible_packets else None
        if expected is None:
            if self.observed_drop_ratio is not None:
                raise ValueError("No eligible evidence: drop ratio must be unknown")
        elif self.observed_drop_ratio is None or abs(expected - self.observed_drop_ratio) > 1e-12:
            raise ValueError("Drop ratio must use eligible receptions as denominator")
        return self


class ApplicationStatistics(BaseModel):
    accounting_scope: Literal["custom_application_datagrams", "shared_udp_application_datagrams"]
    attempted_packets: int = Field(ge=0)
    accepted_packets: int = Field(ge=0)
    rejected_packets: int = Field(ge=0)
    delivered_packets: int = Field(ge=0)
    confirmed_dropped_packets: int = Field(ge=0)
    security_dropped_packets: int = Field(ge=0)
    ip_dropped_packets: int = Field(ge=0)
    pending_packets: int = Field(ge=0)

    @model_validator(mode="after")
    def validate_accounting(self):
        if self.attempted_packets != self.accepted_packets + self.rejected_packets:
            raise ValueError("Attempted must equal accepted plus rejected")
        if self.attempted_packets != self.delivered_packets + self.confirmed_dropped_packets + self.pending_packets:
            raise ValueError("Attempted must equal delivered plus confirmed dropped plus pending")
        if self.confirmed_dropped_packets != self.rejected_packets + self.security_dropped_packets + self.ip_dropped_packets:
            raise ValueError("Confirmed drop reasons must reconcile")
        return self
