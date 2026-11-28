"""Estimate neighbor trust from local forwarding observations."""

from math import isfinite

from pydantic import BaseModel, ConfigDict, Field


class ForwardingEvidence(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, frozen=True)

    observer_id: int = Field(ge=0)
    neighbor_id: int = Field(ge=0)
    overheard: int = Field(ge=0)
    unobserved: int = Field(ge=0)
    pending: int = Field(ge=0)
    age_s: float | None = Field(default=None, ge=0)

    def estimate(self, incoming_prr: float | None, hello_age_s: float | None):
        """Return the Beta posterior mean and evidence coverage in [0, 1]."""
        if self.age_s is None:
            return None, 0.0
        freshness = 2 ** (-self.age_s / 2.0)
        # HELLO PRR is an approximate reception proxy. Even a perfect proxy
        # never gives a missed observation the weight of a decoded forwarding.
        reliable_link = (
            incoming_prr is not None and isfinite(incoming_prr)
            and 0.9 <= incoming_prr <= 1
            and hello_age_s is not None and 0 <= hello_age_s <= 2.5
        )
        success = self.overheard * freshness
        uncertain = self.unobserved * freshness * 0.25 if reliable_link else 0.0
        effective = success + uncertain
        confidence = effective / (effective + 8.0)
        if effective < 3:
            return None, confidence
        return (1 + success) / (2 + effective), confidence
